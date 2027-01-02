"""Headless interaction tests for the raster pad. No installed CSP profile is touched."""
import os
import sys
import tempfile
from types import SimpleNamespace

from playwright.sync_api import expect, sync_playwright

from paint_ui_smoke import ROOT, MIME, ORIGIN

sys.path.insert(0, str(ROOT))
import i18n


def run(page, *, diagnostics=None, configure=None, exercise=None):
    errors, writes = [], []
    page.set_default_timeout(5000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    nodes = [dict(id="root", name="", parent=None, kind="root", selected="tool"),
             dict(id="tool", name="测试", parent="root", kind="tool", selected="group"),
             dict(id="group", name="测试复合工具", parent="tool", kind="group", selected="pen")]
    params = {}

    def add(uid, kind, **extra):
        n = dict(id=uid, name=f"QA_{uid}_", parent="group", kind="brush" if uid == "pen" else "other",
                 toolType=kind, icon=9999, paintable=True)
        if "selectShape" in extra:
            n["selectShape"] = extra["selectShape"]
        nodes.append(n)
        b = dict(toolType=kind, tips=0, size=14, flow=1, opacity=1, hardness=1,
                 spacing=.08, antiAlias=0, pressure={})
        b.update(extra)
        params[uid] = b

    add("pen", "brush", size=24)
    add("line", "line", size=7, geometry=dict(paintMode=1))
    add("box", "rectangle", size=8, geometry=dict(paintMode=1))
    add("rect", "selection", selection=dict(mode=0), selectShape="rectangle")
    add("ellipse", "selection", selection=dict(mode=0), selectShape="ellipse", antiAlias=2)
    add("square", "selection", selection=dict(mode=0), selectShape="rectangle", geometry=dict(lockAspect=True, aspect=1))
    add("lasso", "lassoSelect", selection=dict(mode=0))
    add("poly", "polySelect", selection=dict(mode=0), poly=dict(kind=0, close=True))
    add("brushSelect", "selectionPen", size=32, selection=dict(mode=1))
    add("rubSelect", "selectionEraser", size=18, selection=dict(mode=2))
    add("auto", "autoSelect", selection=dict(mode=0), fill=dict(connected=True, margin=0, antiAlias=False))
    add("shrink", "shrinkSelect", selection=dict(mode=0), fill=dict(target=8, margin=0, antiAlias=False))
    add("snap", "magneticSelect", lasso=dict(magnet=True, multiple=True, radius=12))
    add("paint", "lassoFill")
    add("bucket", "fill", fill=dict(connected=True, margin=0, antiAlias=False))
    add("overfill", "fill", fill=dict(connected=True, margin=0, close=True, gap=5,
        expand=True, scaling=2, amount=8, antiAlias=True, narrow=True))
    add("all", "fill", fill=dict(connected=False, margin=0, antiAlias=False))
    add("ref", "fill", fill=dict(connected=True, margin=1, antiAlias=False),
        reference=dict(multiple=True, layers=1, excludePaper=True))
    add("erase", "fill", eraser=True, fill=dict(connected=True, margin=0))
    add("enclose", "encloseFill", fill=dict(target=7, margin=0, antiAlias=False, frame=True))
    add("leftover", "fillPen", size=80, fill=dict(target=7, margin=0, antiAlias=False, frame=True))
    add("removeDust", "removeDust", dust=dict(mode=0, size=14))
    add("dustSelect", "dustSelect", dust=dict(mode=0, size=14))
    add("dustPen", "dustPen", dust=dict(mode=2, size=14), size=35)
    add("tiny", "brush", size=6)
    add("contour", "contourFill", contour=dict(black=0, clear=0, curve=[[0, 0], [1, 1]]))
    add("gradient", "gradient", gradient=dict(shape=0, repeat=0, stops=[
        dict(pos=0, rgb=[7, 80, 161], ref=0, alpha=1), dict(pos=1, rgb=[213, 50, 36], ref=0, alpha=1)]))
    add("gradLayer", "gradient", gradient=dict(params["gradient"]["gradient"], makeLayer=True))
    add("liquid", "liquify", size=100, liquifyMode=0, liquifyStrength=1, liquifyDensity=.7)
    add("move", "moveLayer", move=dict(copy=False))
    add("layer", "selectLayer")
    add("pipette", "eyedropper", pickSource=2)
    add("clone", "clone", size=28)
    add("blur", "blur", size=48, mix=True, mixMode=1, mixAmount=0, mixDensity=0, mixBlur=7, mixStretch=0)
    for key, curve in [("polyline", 0), ("spline", 1), ("quadratic", 2), ("bezier", 3)]:
        add(key, key, poly=dict(kind=curve, close=False), geometry=dict(paintMode=1), size=6)
    if configure:
        configure(add)
    state = dict(nodes=nodes, current="pen", root="root", rev="mock", running=False, test=True,
                 steps=[dict(label="保留草稿", ops=[])], redo=1, conflict=False, warnings=[], restore=None, preview="mock")

    def route(req):
        request = req.request
        if not request.url.startswith(ORIGIN):
            errors.append("Unexpected off-origin request")
            return req.abort()
        path = request.url[len(ORIGIN):]
        if path in MIME:
            return req.fulfill(body=(ROOT / "ui" / (path or "index.html")).read_bytes(), content_type=MIME[path])
        if path == "i18n-boot.js":
            return req.fulfill(body=i18n.boot_script("zh-CN"), content_type="text/javascript; charset=utf-8")
        if path in i18n.ASSETS:
            asset = i18n.ROOT / path
            return req.fulfill(body=asset.read_bytes(), content_type=i18n.ASSETS[path]) if asset.is_file() else req.fulfill(status=404)
        if path == "api":
            data = request.post_data_json
            cmd = data["cmd"]
            if cmd in ("load", "refresh"):
                return req.fulfill(json=state)
            if cmd == "poll":
                return req.fulfill(json=dict(rev="mock", running=False))
            if cmd == "update_status":
                return req.fulfill(json=dict(phase="idle", current=(ROOT / "VERSION").read_text().strip(), auto=False))
            if cmd == "paint_settings":
                return req.fulfill(json=dict(source="csp", status="default", points=[[0, 0], [1, 1]],
                                             brush=params.get(data.get("uid"))))
            writes.append(cmd)
        errors.append(path)
        return req.fulfill(status=400, json=dict(error="意外操作"))

    page.route("**/*", route)
    page.goto(ORIGIN)
    paper = page.locator("#paintPaper")
    canvas = page.locator("#paintCanvas")
    edges = page.locator("#paintEdges")
    bar = page.locator("#areaLauncher")
    options = page.locator("#toolOptions")

    def button(name):
        return page.locator(f'[data-act="paint{name}"]:visible').first

    def ready():
        page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
        assert not errors and not writes, (errors, writes)

    def tool(uid):
        page.fill("#query", f"QA_{uid}_")
        expect(page.locator("#r" + uid)).to_be_visible()
        expect(page.locator("#paintName")).to_have_text(f"QA_{uid}_")
        expect(canvas).not_to_have_attribute("aria-busy", "true")
        expect(page.locator("#paintKind")).not_to_have_text("仅供查看")
        if uid != "pen":
            expect(page.locator("#r" + uid)).to_have_attribute("draggable", "false")
            expect(page.locator("#r" + uid + " input")).to_have_count(0)
        canvas.focus()
        assert not errors, errors

    def press(key):
        canvas.focus()
        page.keyboard.press(key)
        ready()

    def xy(x, y):
        rect = paper.bounding_box()
        return rect["x"] + x*rect["width"], rect["y"] + y*rect["height"]

    def stroke(*pts, keys=()):
        for key in keys:
            page.keyboard.down(key)
        try:
            page.mouse.move(*xy(*pts[0]))
            page.mouse.down()
            for p in pts[1:]:
                page.mouse.move(*xy(*p), steps=4)
            page.mouse.up()
        finally:
            for key in reversed(keys):
                page.keyboard.up(key)
        ready()

    def pick_color(value):
        button("Swatch").click()
        page.locator(f'#paintPresets button[data-color="{value}"]').click()
        expect(page.locator("#paintColor")).to_have_value(value)
        canvas.focus()

    def snap():
        return canvas.evaluate("c=>c.toDataURL()")

    def pixel(x, y, layer=canvas):
        return layer.evaluate("""(c, [x,y])=>Array.from(c.getContext('2d').getImageData(
            Math.floor(x*c.width),Math.floor(y*c.height),1,1).data)""", [x, y])

    def undo():
        press("Control+z")

    def blank():
        return canvas.evaluate("""c=>!new Uint32Array(c.getContext('2d').getImageData(0,0,c.width,c.height).data.buffer).some(x=>x)""")

    def clear():
        if edges.is_visible():
            press("Control+d")
        press("Delete")
        assert blank(), "Active layer was not cleared"

    def options_open():
        button("Options").click()
        expect(options).to_be_visible()
        ready()
        assert options.locator("button").evaluate_all("""list=>list.length>0&&list.every(
            b=>b.ariaLabel&&b.dataset.tip&&!b.textContent.trim()&&b.querySelector('svg')&&!b.innerHTML.includes('undefined'))""")

    def layers_open():
        button("Layers").click()
        expect(page.locator("#padLayers")).to_be_visible()
        ready()

    def count_layer():
        layers_open()
        n = page.locator("#padLayers .layerLine").count()
        page.keyboard.press("Escape")
        return n

    def choose_layer(index):
        layers_open()
        button("Layer"+str(index)).click()
        expect(page.locator("#padLayers")).not_to_be_visible()

    def new_layer(below=False):
        layers_open()
        button("UnderLayer" if below else "AddLayer").click()
        page.keyboard.press("Escape")
        ready()

    def audit(name):
        if diagnostics:
            page.locator("#paintPanel").screenshot(path=str(diagnostics / (name+".png")))

    button("").click()
    expect(canvas).to_be_visible()
    red, blue = "#d93b3b", "#2663d8"
    r, b = [217, 59, 59, 255], [38, 99, 216, 255]
    if exercise:
        exercise(SimpleNamespace(page=page, canvas=canvas, button=button, options=options, ready=ready,
            tool=tool, press=press, xy=xy, stroke=stroke, color=pick_color, snap=snap, pixel=pixel,
            undo=undo, blank=blank, clear=clear, settings=options_open, layers=layers_open,
            count=count_layer, choose=choose_layer, add=new_layer, audit=audit,
            red=red, blue=blue, r=r, b=b, edges=edges))
        ready()
        print("PASS no library writes and no page errors",flush=True)
        return
    tool("rect")
    pick_color(red)
    stroke((.16,.18),(.55,.58))
    expect(edges).to_be_visible()
    expect(bar).to_be_visible()
    assert blank(), "Selecting modified artwork"
    audit("pad-selection")
    tool("pen")
    stroke((.03,.35),(.91,.35))
    assert pixel(.3,.35)==r and pixel(.11,.35)[3]==pixel(.72,.35)[3]==0
    undo()
    assert blank() and edges.is_visible()
    press("Alt+Delete")
    assert pixel(.25,.46)==r and pixel(.65,.46)[3]==0
    undo()
    press("Control+d")
    assert not edges.is_visible()
    press("Control+Shift+d")
    assert edges.is_visible()
    press("Control+Shift+i")
    button("Flood").click()
    assert pixel(.4,.45)[3]==0 and pixel(.8,.42)==r
    undo()
    undo()
    press("Control+d")
    assert blank()
    print("PASS selection mask, paint clipping, launcher, invert, deselect and reselect", flush=True)

    tool("rect")
    stroke((.10,.20),(.45,.60))
    stroke((.39,.22),(.75,.55),keys=["Shift"])
    stroke((.25,.31),(.38,.45),keys=["Alt"])
    press("Alt+Delete")
    assert pixel(.15,.34)==pixel(.65,.34)==r and pixel(.3,.35)[3]==0
    undo()
    stroke((.5,.23),(.86,.46),keys=["Shift","Alt"])
    press("Alt+Delete")
    assert pixel(.6,.34)==r and pixel(.36,.35)[3]==pixel(.8,.34)[3]==0
    undo()
    options_open()
    button("OptMode2").click()
    expect(page.locator("#paintKind")).to_have_text("从选区减去")
    clear()
    tool("ellipse")
    stroke((.12,.2),(.62,.64))
    press("Alt+Delete")
    assert pixel(.33,.44)==r and pixel(.13,.22)[3]==0
    clear()
    tool("lasso")
    stroke((.22,.2),(.78,.2),(.48,.62))
    press("Alt+Delete")
    assert pixel(.46,.33)==r and pixel(.70,.5)[3]==0
    clear()
    tool("brushSelect")
    stroke((.14,.4),(.82,.4))
    tool("rubSelect")
    stroke((.4,.1),(.4,.67))
    press("Alt+Delete")
    assert pixel(.22,.4)==r and pixel(.4,.4)[3]==pixel(.22,.2)[3]==0
    clear()
    tool("poly")
    for p in [(.1,.15),(.65,.15),(.81,.55)]:
        stroke(p)
    press("Delete")
    stroke((.37,.62))
    stroke((.1,.15))
    expect(edges).to_be_visible()
    press("Alt+Delete")
    assert pixel(.32,.25)==r and pixel(.65,.50)[3]==0
    clear()
    stroke((.1,.1))
    stroke((.7,.1))
    press("Escape")
    assert blank() and not edges.is_visible()
    print("PASS selection modifiers, lasso, ellipse, selection pen, subtract pen, polygon rollback and close",flush=True)


    tool("paint")
    pick_color(blue)
    stroke((.16,.21),(.5,.21),(.50,.55),(.16,.55))
    assert pixel(.3,.44)==b and pixel(.58,.44)[3]==0
    undo()
    assert blank()
    tool("box")
    stroke((.12,.15),(.4,.68))
    stroke((.50,.15),(.78,.68))
    boxes=snap()
    # Compare the rendered line to its actual pre-fill color. At fractional
    # offsets, tinted stamp resampling may round the swatch by one channel.
    lines={(x,y):pixel(x,y) for x,y in ((.12,.31),(.4,.31),(.4,.35),(.5,.4))}
    assert all(max(abs(a-c) for a,c in zip(rgba,b))<=2 for rgba in lines.values())
    tool("bucket")
    pick_color(red)
    stroke((.25,.31))
    assert pixel(.25,.31)==r and pixel(.6,.31)[3]==pixel(.83,.31)[3]==0
    assert pixel(.12,.31)==lines[.12,.31]
    undo()
    assert snap()==boxes
    stroke((.26,.33),(.62,.33))
    assert pixel(.26,.31)==r and pixel(.62,.31)==r and pixel(.4,.31)==lines[.4,.31]
    undo()
    tool("all")
    stroke((.26,.33))
    assert pixel(.26,.31)==pixel(.62,.31)==pixel(.83,.31)==r and pixel(.4,.31)==lines[.4,.31]
    undo()
    tool("enclose")
    stroke((.05,.09),(.6,.09),(.60,.8),(.05,.8))
    assert pixel(.22,.4)==r and pixel(.63,.4)[3]==pixel(.08,.3)[3]==0
    undo()
    assert snap()==boxes
    tool("auto")
    stroke((.26,.3))
    assert snap()==boxes
    expect(edges).to_be_visible()
    tool("gradient")
    stroke((.05,.3),(.77,.3))
    assert pixel(.24,.35)[3]==255 and pixel(.62,.35)[3]==0 and pixel(.4,.35)==lines[.4,.35]
    undo()
    assert snap()==boxes
    tool("paint")
    stroke((.02,.26),(.86,.26),(.86,.5),(.02,.5))
    assert pixel(.27,.4)==r and pixel(.61,.4)[3]==0
    undo()
    press("Control+d")
    tool("shrink")
    stroke((.05,.09),(.6,.09),(.60,.8),(.05,.8))
    press("Alt+Delete")
    assert pixel(.12,.41)==r and pixel(.25,.4)[3]==0 and pixel(.5,.4)==lines[.5,.4]
    undo()
    press("Control+d")
    tool("bucket")
    options_open()
    button("OptClose").click()
    button("OptExpand").click()
    expect(options.locator('[data-tune="gap"]')).to_be_visible()
    expect(options.locator('[data-tune="amount"]')).to_be_visible()
    audit("pad-fill-options")
    page.keyboard.press("Escape")
    assert not options.is_visible()
    clear()
    tool("box")
    pick_color(blue)
    stroke((.28,.28),(.33,.36))
    line_pixel=pixel(.28,.32)
    assert line_pixel[2]>210 and line_pixel[3]>245
    tool("leftover")
    pick_color(red)
    stroke((.305,.32))
    assert pixel(.305,.32)==r and pixel(.305,.21)[3]==0 and pixel(.28,.32)==line_pixel
    undo()
    assert pixel(.305,.32)[3]==0
    clear()
    print("PASS bucket tap, continuous drag, non-contiguous, enclose, leftover pen, auto select, shrink, masked gradient and lasso fill",flush=True)

    tool("box")
    pick_color(blue)
    stroke((.21,.22),(.58,.66))
    lineart=snap()
    contour={y:pixel(.21,y) for y in (.34,.4,.5)}
    tool("overfill")
    pick_color(red)
    stroke((.3,.5),(.35,.5))
    assert pixel(.3,.5)==r and pixel(.21,.5)==contour[.5] and pixel(.16,.5)[3]==0
    undo()
    assert snap()==lineart
    tool("rect")
    stroke((.33,.28),(.69,.5))
    tool("gradLayer")
    stroke((.32,.4),(.68,.4))
    assert count_layer()==2 and pixel(.38,.4)[3]==255 and not pixel(.72,.4)[3]
    assert pixel(.21,.4,page.locator("#paintBelow"))==contour[.4]
    gradient=snap()
    undo()
    assert count_layer()==1 and snap()==lineart
    press("Control+y")
    assert count_layer()==2 and snap()==gradient
    undo()
    press("Control+d")
    assert count_layer()==1 and snap()==lineart
    print("PASS darkest-pixel fill, clipped gradient layer and one-step structural undo",flush=True)
    layers_open()
    button("Reference0").click()
    button("UnderLayer").click()
    audit("pad-layers")
    page.keyboard.press("Escape")
    assert blank() and count_layer()==2
    tool("ref")
    pick_color(red)
    stroke((.36,.34))
    assert pixel(.36,.34)==r and pixel(.75,.34)[3]==0
    assert pixel(.21,.34,page.locator("#paintAbove"))==contour[.34], "Line art was altered"
    undo()
    assert blank()
    stroke((.36,.34),keys=["Shift"])
    assert pixel(.36,.34)==pixel(.75,.34)==r
    undo()
    assert blank()
    tool("bucket")
    stroke((.36,.34))
    assert pixel(.75,.34)==r
    choose_layer(1)
    assert snap()==lineart
    tool("layer")
    stroke((.4,.4))
    assert pixel(.4,.4)==r
    stroke((.21,.4))
    assert snap()==lineart
    tool("pipette")
    stroke((.4,.4))
    expect(page.locator("#paintColor")).to_have_value(red)
    choose_layer(0)
    undo()
    assert blank()
    undo()
    assert count_layer()==1 and snap()==lineart
    press("Control+y")
    assert count_layer()==2 and blank()
    undo()
    clear()
    print("PASS independent layer, reference flag, Shift toggle, pick displayed, layer navigation, structural undo/redo",flush=True)

    tool("paint")
    pick_color(blue)
    stroke((.14,.25),(.38,.25),(.38,.49),(.14,.49))
    start=snap()
    tool("rect")
    stroke((.10,.2),(.42,.56))
    stroke((.25,.35),(.64,.35),keys=["Control"])
    assert pixel(.26,.35)[3]==0 and pixel(.62,.35)==b
    undo()
    assert snap()==start and edges.is_visible()
    stroke((.25,.35),(.64,.35))
    assert snap()==start
    pick_color(red)
    press("Alt+Delete")
    assert pixel(.25,.35)==b and pixel(.64,.35)==r
    undo()
    undo()
    assert snap()==start
    button("CutLayer").click()
    assert count_layer()==2 and pixel(.25,.35)==b
    choose_layer(0)
    assert blank()
    undo()
    assert count_layer()==1 and snap()==start
    press("Control+d")
    tool("move")
    stroke((.25,.35),(.64,.35),keys=["Alt"])
    assert pixel(.26,.35)==pixel(.62,.35)==b
    undo()
    assert snap()==start
    clear()
    print("PASS move boundary only, Ctrl drag image with selection, cut to new layer, copy drag and undo",flush=True)


    # Distinct non-linear tools and continuous paths.
    tool("tiny")
    pick_color(blue)
    stroke((.25,.32))
    tool("pen")
    stroke((.51,.33),(.74,.33))
    source=snap()
    tool("dustSelect")
    stroke((.10,.16),(.87,.16),(.87,.60),(.10,.60))
    assert snap()==source
    press("Delete")
    assert pixel(.25,.32)[3]==0 and pixel(.6,.33)==b
    undo()
    press("Control+d")
    tool("removeDust")
    stroke((.10,.16),(.87,.60))
    assert pixel(.25,.32)[3]==0 and pixel(.6,.33)==b
    undo()
    assert snap()==source
    clear()
    tool("paint")
    stroke((.14,.2),(.65,.2),(.65,.7),(.14,.7))
    tool("tiny")
    press("c")
    stroke((.35,.41))
    assert pixel(.35,.41)[3]==0
    press("c")
    tool("dustPen")
    pick_color(red)
    stroke((.35,.41))
    assert pixel(.35,.41)==b, "Fill leftover must use the surrounding color"
    undo()
    clear()
    tool("line")
    stroke((.25,0),(.25,1))
    pick_color(blue)
    stroke((.75,0),(.75,1))
    before=snap()
    tool("contour")
    stroke((.50,.44))
    left,mid,right=[pixel(x,.44) for x in (.31,.5,.69)]
    assert left[0]>right[0] and right[2]>left[2] and mid[3]>200, (left,mid,right)
    undo()
    assert snap()==before
    clear()
    for key in ("polyline","spline","quadratic","bezier"):
        tool(key)
        stroke((.15,.5))
        stroke((.46,.15),(.60,.23)) if key=="bezier" else stroke((.46,.15))
        stroke((.79,.54))
        assert blank()
        press("Enter")
        assert not blank(), key
        undo()
        assert blank()
    tool("box")
    stroke((.22,.21),(.51,.63))
    tool("snap")
    for pt in [(.22,.21),(.51,.21),(.51,.63),(.22,.63),(.22,.21)]:
        stroke(pt)
    expect(edges).to_be_visible()
    pick_color(red)
    press("Alt+Delete")
    assert pixel(.4,.44)==r and pixel(.75,.42)[3]==0
    clear()
    print("PASS dust selection, dust remover, surrounding color, contour, multipoint paths and magnetic lasso",flush=True)

    # Edits are clipped at a common compositing point even for tools whose
    # internal working buffer covers the entire sheet.
    tool("paint")
    pick_color(blue)
    stroke((.12,.22),(.42,.22),(.42,.78),(.12,.78))
    tool("rect")
    stroke((.35,.12),(.80,.8))
    def left_hash():
        return canvas.evaluate("""c=>{
           const a=c.getContext('2d').getImageData(0,0,Math.floor(c.width*.34),c.height).data
           let h=0;for(const v of a)h=(Math.imul(h,31)+v)|0;return h
        }""")
    fixed=left_hash()
    for name in ("liquid","blur","clone"):
        tool(name)
        prev=snap()
        if name=="clone":
            stroke((.18,.5),keys=["Alt"])
            stroke((.21,.5),(.61,.5))
        else:
            stroke((.40,.5),(.51,.5))
        assert left_hash()==fixed and snap()!=prev, name
        undo()
        assert snap()==prev
    tool("bucket")
    pick_color(red)
    stroke((.04,.43))
    assert left_hash()==fixed and pixel(.59,.35)[3]==0
    stroke((.62,.43))
    assert pixel(.62,.43)==r and pixel(.9,.43)[3]==0
    undo()
    assert left_hash()==fixed
    # Mid-gesture cancellation, selection persistence across resizing and hiding.
    tool("lasso")
    prev=snap()
    page.mouse.move(*xy(.15,.14))
    page.mouse.down()
    page.mouse.move(*xy(.72,.14))
    page.mouse.move(*xy(.72,.65))
    page.keyboard.press("Escape")
    page.mouse.up()
    assert snap()==prev and edges.is_visible()
    button("Expand").click()
    ready()
    expect(edges).to_be_visible()
    button("Expand").click()
    ready()
    expect(edges).to_be_visible()
    assert snap()==prev
    press("Control+p")
    expect(canvas).not_to_be_visible()
    page.keyboard.press("Control+p")
    expect(edges).to_be_visible()
    assert snap()==prev
    clear()
    print("PASS selection limits for mixing, liquify, clone and bucket, cancel and panel retention",flush=True)

    tool("pen")
    for key,uid in (("m","rect"),("m","lasso"),("w","auto"),("g","bucket"),("g","gradient"),("k","move"),("b","pen")):
        press(key)
        expect(page.locator("#paintName")).to_have_text(f"QA_{uid}_")
        expect(canvas).not_to_have_attribute("aria-busy", "true")
    print("PASS pad-local selection, wand, fill, gradient and layer shortcuts",flush=True)

    assert not errors and not writes, (errors, writes)
    print("PASS no library writes and no page errors",flush=True)


def main(configure=None, exercise=None):
    qa=ROOT/".qa"
    if qa.is_symlink() or qa.is_junction() or qa.resolve().parent!=ROOT:
        raise RuntimeError("Unsafe QA directory")
    qa.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=qa, prefix="area-ui-") as tmp:
        os.environ.update(TMP=tmp,TEMP=tmp,TMPDIR=tmp)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="msedge",headless=True,
                args=["--disable-background-networking","--no-first-run"])
            try:
                page=browser.new_page(viewport=dict(width=1440,height=920),
                    device_scale_factor=float(os.environ.get("CSP_PAD_SCALE","1.25")), service_workers="block")
                run(page, diagnostics=qa if os.environ.get("CSP_PAD_SCREENSHOTS") else None,
                    configure=configure, exercise=exercise)
            finally:
                browser.close()


if __name__=="__main__":
    main()
