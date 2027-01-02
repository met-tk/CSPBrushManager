"""Exercise CSP sub-tool behavior with an isolated local mock and rendered-pixel checks.

Run with python -B -X utf8 tests/tool_paint_ui_smoke.py.
"""
import os
import sys
import tempfile

from playwright.sync_api import expect, sync_playwright

from paint_ui_smoke import MIME, ORIGIN, ROOT

sys.path.insert(0, str(ROOT))
import i18n


def check_liquify(page):
    """Measure displacement, AA and donor clipping against independent synthetic pixels."""
    page.evaluate("""() => {
        const check=(ok,message)=>{if(!ok)throw Error(message)}
        function swatch(cx,cy,r=0){
            const image=new ImageData(65,65)
            for(let y=cy-r;y<=cy+r;y++)for(let x=cx-r;x<=cx+r;x++)
                image.data.set([31,137,243,255],4*(y*65+x))
            return image
        }
        function center(image){
            let mass=0,x=0,y=0
            for(let i=0;i<65*65;i++){
                const a=image.data[i*4+3]
                mass+=a;x+=a*(i%65);y+=a*Math.floor(i/65)
            }
            return [x/mass,y/mass]
        }
        const axes=[[1,0],[1,0],[-1,0],[0,-1],[0,1],[0,1],[0,-1]]
        for(const [mode,[ux,uy]] of axes.entries())for(const inverse of [false,true]){
            const input=swatch(42,32,2),saved=input.data.slice()
            const warp=createLiquifyWarp(input,{mode,hardness:.6,antiAlias:true})
            const shift=[0,3,4].includes(mode)
            if(shift)check(!warp.dab(32.5,32.5,0,0,25,.8,inverse),'stationary push')
            const dirty=warp.dab(32.5,32.5,shift?4:0,0,25,.8,inverse)
            check(dirty,'unchanged mode '+mode)
            const [x,y]=center(warp.image),sign=inverse?-1:1
            check(((x-42)*ux+(y-32)*uy)*sign>.25,'wrong direction '+[mode,inverse,x,y])
            check(input.data.every((value,i)=>value===saved[i]),'mutated source')
            const [l,t,r,b]=dirty
            check(l>=0&&t>=0&&r<=65&&b<=65,'unclipped bounds')
            for(let i=0;i<65*65;i++){
                const x=i%65,y=Math.floor(i/65),a=warp.image.data[4*i+3]
                if(a!==saved[4*i+3])check(x>=l&&x<r&&y>=t&&y<b,'missed a changed pixel')
                if(a)check(warp.image.data[4*i]===31&&warp.image.data[4*i+2]===243,'alpha fringe')
            }
        }
        const ink=swatch(32,32),at=4*(32*65+32)
        const aa=createLiquifyWarp(ink,{mode:0,hardness:1})
        check(!aa.dab(32.5,32.5,1,0,20,0),'zero strength')
        check(!aa.dab(-50,-50,1,0,20,1),'outside canvas')
        aa.dab(32.5,32.5,.5,0,20,1)
        check(Math.abs(aa.image.data[at+3]-128)<=1,'subpixel interpolation')
        aa.dab(32.5,32.5,.5,0,20,1)
        check(aa.image.data[at+3]===0&&aa.image.data[at+7]===255,'accumulated blur')
        const hard=createLiquifyWarp(ink,{mode:0,antiAlias:false})
        hard.dab(32.5,32.5,.6,0,20,1)
        check(hard.image.data[at+3]===0&&hard.image.data[at+7]===255,'nearest sampling')
        for(const referDragged of [false,true]){
            const warp=createLiquifyWarp(swatch(14,32),{mode:0,hardness:1,referDragged})
            const changed=warp.dab(32.5,32.5,7,0,16,1)
            check(Boolean(changed)!==referDragged,'only refer to editing area')
        }
        const blank=createLiquifyWarp(new ImageData(65,65),{mode:5})
        check(!blank.dab(2,3,0,0,30,1),'blank stroke created a history step')
    }""")


def run(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(6000)
    nodes = [dict(id="root", kind="root", name="", parent=None, selected="tool"),
             dict(id="tool", kind="tool", name="笔", parent="root", selected="ink"),
             dict(id="ink", kind="group", name="墨", parent="tool", selected="pen")]
    brushes = {}

    def add(key, name, size, tool_type, readonly=False, **settings):
        brush = dict(size=size, toolType=tool_type, flow=1, opacity=1, hardness=1,
                     spacing=.1, pressure={}, patternOrder=0, tips=0)
        brush.update(settings)
        brushes[key] = brush
        node = dict(id=key, name=name, parent="ink", kind="other" if readonly else "brush",
                    paintable=True, toolType=tool_type, icon=101)
        if tool_type == "gradient":
            node["gradientStops"] = brush["gradient"]["stops"]
        elif tool_type == "liquify":
            node.update(size=size, unit="px")
        elif tool_type not in ("hand", "zoom", "rotate", "eyedropper"):
            node.update(style="multi" if brush["tips"] else "basic", size=size, unit="px",
                        opacity=100, flow=100, refs=[[str(i) for i in range(brush["tips"])], [], [], []])
        nodes.append(node)

    add("pen", "钢笔", 36, "brush")
    add("clone", "复制图章", 24, "clone", readonly=True, cloneAligned=True)
    stops = [dict(pos=0, rgb=[0, 0, 0], alpha=1, ref=1, curve=[]),
             dict(pos=1, rgb=[255, 255, 255], alpha=1, ref=2, curve=[])]
    add("gradient", "渐层", 16, "gradient", readonly=True,
        gradient=dict(stops=stops, shape=0, repeat=0, center=True, dither=False,
                      snap=False, angleStep=45, makeLayer=False))
    add("liquify", "液化推移", 110, "liquify", readonly=True, liquifyMode=0,
        liquifyStrength=.7, liquifyDensity=.5, liquifyReferDragged=False, liquifyAntiAlias=True)
    add("hand", "手掌", 16, "hand", readonly=True)
    add("rotate", "旋转", 16, "rotate", readonly=True, rotateLock=False,
        rotateStep=45, rotateDoubleClick=True)
    add("zoom", "放大镜", 16, "zoom", readonly=True, zoomExpand=True, zoomDragType=1)
    add("eyedropper", "吸管", 16, "eyedropper", readonly=True, pickSource=2)
    add("rubber", "硬橡皮", 14, "eraser", readonly=True, eraser=True)
    add("transparent", "擦除模式笔刷", 18, "eraser", eraser=True)
    add("blend", "色彩混合", 19, "blend", mix=True, mixAmount=0, mixDensity=0,
        mixMode=0, mixBlur=5, mixStretch=.1, thickness=.55)
    add("blur", "模糊", 22, "blur", mix=True, mixAmount=0, mixDensity=0,
        mixMode=1, mixBlur=5, mixStretch=0)
    for key, adjust in (("thin", False), ("thinAuto", True)):
        add(key, "淡水彩" + ("自动" if adjust else ""), 44, "watercolor", mix=True,
            mixAmount=.52, mixDensity=.5, mixMode=0, mixStretch=.1, flow=.01, adjustFlow=adjust)
    add("noPigment", "零浓度水彩", 44, "watercolor", mix=True,
        mixAmount=.52, mixDensity=0, mixMode=0, mixStretch=.1, adjustFlow=False)
    add("once", "单次图案", 16, "brush", tips=2, patternOrder=4, spacing=2)
    add("shuffle", "单次随机图案", 16, "brush", tips=2, patternOrder=5, spacing=2)
    for key, name in (("line", "直线"), ("rectangle", "矩形"), ("ellipse", "椭圆"), ("curve", "曲线")):
        add(key, name, 8, key, readonly=True, geometry=dict(paintMode=1, center=False))
    nodes.append(dict(id="viewOnly", name="选择笔", kind="other", parent="ink", toolType="selectionPen"))
    live = dict(nodes=nodes, current="pen", root="root", running=False, rev="test",
                steps=[], redo=0, conflict=False, warnings=[], test=True, restore=None, preview="mock")

    def reply(route):
        request = route.request
        if not request.url.startswith(ORIGIN):
            errors.append("Unexpected external request")
            return route.abort()
        path = request.url[len(ORIGIN):]
        if path in MIME:
            return route.fulfill(body=(ROOT / "ui" / (path or "index.html")).read_bytes(),
                                 content_type=MIME[path])
        if path == "i18n-boot.js":
            return route.fulfill(body=i18n.boot_script("zh-CN"), content_type="text/javascript; charset=utf-8")
        if path in i18n.ASSETS:
            asset = i18n.ROOT / path
            return route.fulfill(body=asset.read_bytes(), content_type=i18n.ASSETS[path]) if asset.is_file() else route.fulfill(status=404)
        if path.startswith("img/mock/"):
            # Two equal-size tips whose horizontal opaque spans can be distinguished on the canvas.
            width = 6 if path.endswith("/0/1") else 16
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16">'
                   f'<rect x="{(16-width)//2}" width="{width}" height="16"/></svg>')
            return route.fulfill(body=svg, content_type=MIME["mark.svg"])
        if path == "api" and request.method == "POST":
            msg = request.post_data_json
            cmd = msg["cmd"]
            if cmd in ("load", "refresh"):
                return route.fulfill(json=live)
            if cmd == "poll":
                return route.fulfill(json=dict(rev=live["rev"], running=False))
            if cmd == "update_status":
                return route.fulfill(json=dict(phase="idle", current=(ROOT / "VERSION").read_text().strip(), auto=False))
            if cmd == "paint_settings" and (msg.get("uid") in brushes or msg.get("uid") is None):
                return route.fulfill(json=dict(source="csp", status="default", points=[[0, 0], [1, 1]],
                                               brush=brushes.get(msg["uid"])))
            errors.append((cmd, msg.get("uid")))
        else:
            errors.append(path)
        return route.fulfill(status=409, json=dict(error="未预期的操作"))

    page.route("**/*", reply)
    page.goto(ORIGIN)
    check_liquify(page)
    canvas = page.locator("#paintCanvas")

    def button(name):
        return page.locator(f'[data-act="paint{name}"]:visible').first

    def frame():
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

    def option(name):
        popup = page.locator("#toolOptions")
        button("Options").click()
        expect(popup).to_be_visible()
        expect(button(name)).to_be_visible()
        assert popup.locator("button").evaluate_all("""buttons => buttons.length && buttons.every(
            b=>!b.textContent.trim() && b.ariaLabel && b.dataset.tip && b.querySelector('svg'))""")
        button(name).click()
        if popup.is_visible():
            button("Options").click()
        expect(popup).not_to_be_visible()

    def select(key):
        name = next(n["name"] for n in nodes if n["id"] == key)
        page.fill("#query", "" if key == "viewOnly" else name)
        row = page.locator("#r" + key)
        if key == "viewOnly":
            # The floating pad can cover the last row. Exercise keyboard selection too.
            page.locator("#query").hover()
            page.locator("#rows").press("End")
        else:
            row.click(position=dict(x=45, y=15))
        expect(page.locator("#paintName")).to_have_text(name)
        expect(canvas).not_to_have_attribute("aria-busy", "true")
        if key in brushes and key not in ("gradient", "hand", "rotate", "zoom", "eyedropper"):
            expect(page.locator("#paintSize")).to_have_value(str(brushes[key]["size"]))
        if next(n["kind"] for n in nodes if n["id"] == key) == "other":
            expect(row).to_have_attribute("draggable", "false")
            expect(row.locator('input[type="checkbox"]')).to_have_count(0)
            expect(page.locator('#actions [data-act="rename"]')).to_be_disabled()

    def move(x, y):
        box = page.locator("#paintPaper").bounding_box()
        page.mouse.move(box["x"] + x * box["width"], box["y"] + y * box["height"], steps=5)

    def stroke(x0, y0, x1, y1):
        move(x0, y0)
        page.mouse.down()
        move(x1, y1)
        page.mouse.up()
        frame()

    def pixel(x, y):
        return canvas.evaluate("""(c, [x,y]) => Array.from(c.getContext('2d').getImageData(
            Math.floor(c.width*x), Math.floor(c.height*y), 1, 1).data)""", [x, y])

    def alpha(x, y):
        return pixel(x, y)[3]

    def snapshot():
        return canvas.evaluate("c => c.toDataURL()")

    def color(value):
        button("Swatch").click()
        page.locator(f'#paintPresets button[data-color="{value}"]').click()
        expect(page.locator("#paintColor")).to_have_value(value)

    def center_y():
        return canvas.evaluate("""c => {
            const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
            let total=0, weighted=0
            for(let i=3;i<d.length;i+=4) {
                total += d[i]
                weighted += Math.floor((i>>2)/c.width)*d[i]
            }
            return weighted/total
        }""")

    def empty():
        return canvas.evaluate("""c => {
            const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
            for(let i=3;i<d.length;i+=4) if(d[i]) return false
            return true
        }""")

    def undo():
        button("Undo").click()
        frame()

    page.fill("#query", "复制贴图")
    expect(page.locator("#rclone")).to_be_visible()
    page.fill("#query", "")
    expect(page.locator("#rgradient .ramp")).to_be_visible()
    button("").click()
    expect(canvas).to_be_visible()
    expect(page.locator("#paintSize")).to_have_value("36")
    # The clone source has a deliberately different color from the selected ink.
    color("#2663d8")
    stroke(.23, .5, .39, .5)
    original = snapshot()
    source = pixel(.28, .5)
    assert source[2] > 200 and source[3] > 235, source
    color("#d93b3b")
    select("clone")
    stroke(.6, .5, .68, .5)
    assert snapshot() == original, "Unsourced clone left a painted line"
    move(.28, .5)
    page.keyboard.down("Alt")
    page.mouse.down()
    page.mouse.up()
    page.keyboard.up("Alt")
    frame()
    assert snapshot() == original, "Choosing a source changed the sheet"
    expect(page.locator("#paintColor")).to_have_value("#d93b3b")
    stroke(.6, .5, .68, .5)
    target = pixel(.64, .5)
    assert target[:3] == source[:3] and target[3] > 225, ("clone", source, target)
    undo()
    assert snapshot() == original, "Clone undo"
    stroke(.6, .7, .68, .7)
    assert snapshot() == original, "Aligned clone did not preserve its offset over blank paper"
    expect(button("Redo")).to_be_enabled()
    option("Align")
    stroke(.6, .7, .68, .7)
    assert pixel(.64, .7) == source, "Unaligned clone did not restart at the source"
    undo()
    assert snapshot() == original, "Unaligned clone undo"

    # Every view tool must change the view, leave drawing pixels alone, and accept Ctrl+0.
    stage = page.locator("#paintStage")
    for key in ("hand", "rotate", "zoom"):
        select(key)
        stroke(.68, .43, .78, .72)
        matrix = stage.evaluate("""e => {
            const m = new DOMMatrixReadOnly(e.style.transform || undefined)
            return [m.a, m.b, m.c, m.d, m.e, m.f]
        }""")
        a, b, c, d, tx, ty = matrix
        if key == "hand":
            assert abs(tx) + abs(ty) > 10 and a == d == 1 and b == c == 0, (key, matrix)
        elif key == "rotate":
            assert abs(b) > .05 and abs(c) > .05, (key, matrix)
            # The same physical point, transformed into the current display, must still sample blue.
            select("eyedropper")
            box = page.locator("#paintPaper").bounding_box()
            sx, sy = box["width"] * .28, box["height"] * .5
            page.mouse.click(box["x"] + a*sx + c*sy + tx, box["y"] + b*sx + d*sy + ty)
            expect(page.locator("#paintColor")).to_have_value("#2663d8")
        else:
            assert a > 1 and d > 1, (key, matrix)
        assert snapshot() == original, key
        canvas.focus()
        page.keyboard.press("Control+0")
        frame()
        assert stage.evaluate("e => e.style.transform === ''"), key
        assert snapshot() == original, key

    select("eyedropper")
    color("#d93b3b")
    move(.28, .5)
    page.mouse.down()
    page.mouse.up()
    frame()
    expect(page.locator("#paintColor")).to_have_value("#2663d8")
    assert snapshot() == original, "Eyedropper modified the sheet"

    select("liquify")
    initial_y = center_y()
    stroke(.31, .5, .31, .68)
    assert center_y() > initial_y + 1, "Push did not move existing paint"
    undo()
    assert snapshot() == original, "Liquify undo"
    page.keyboard.down("Alt")
    try:
        stroke(.31, .5, .31, .68)
    finally:
        page.keyboard.up("Alt")
    assert center_y() < initial_y - 1, "Alt did not invert push"
    undo()
    assert snapshot() == original, "Inverted liquify undo"
    option("Warp1")
    expect(page.locator("#paintKind")).to_have_text("扩张")
    assert alpha(.31, .55) == 0
    move(.31, .5)
    page.mouse.down()
    try:
        page.wait_for_function("""() => {
            const c = document.querySelector('#paintCanvas')
            return c.getContext('2d').getImageData(Math.floor(c.width*.31),Math.floor(c.height*.55),1,1).data[3]>64
        }""", timeout=2500)
    finally:
        page.mouse.up()
    undo()
    assert snapshot() == original, "Stationary expand undo"
    undo()
    assert empty(), "Navigation, sampling or source selection entered the paint history"
    select("rubber")
    stroke(.25, .5, .75, .5)
    expect(button("Undo")).to_be_disabled()
    expect(button("Redo")).to_be_enabled()

    select("gradient")
    canvas.focus()
    page.keyboard.press("h")
    expect(page.locator("#paintKind")).to_have_text("手掌")
    select("gradient")
    stroke(.2, .5, .8, .5)
    left, middle, right = (pixel(x, .5) for x in (.25, .5, .75))
    assert len({tuple(left), tuple(middle), tuple(right)}) == 3, ("gradient", left, middle, right)
    assert pixel(.5, .15) == middle, "A linear gradient must also reach outside the drag path"
    undo()
    assert empty(), "Gradient undo"
    option("GradReverse")
    stroke(.2, .5, .8, .5)
    assert all(abs(a-b)<4 for a, b in zip(pixel(.25, .5), right)), "Reverse gradient"
    undo()
    assert empty()
    option("Shape1")
    option("Edge3")
    stroke(.5, .5, .6, .5)
    assert alpha(.5, .5) == 255 and alpha(.8, .5) == 0 and alpha(.5, .1) == 0, "Clipped circle"
    undo()
    assert empty()
    option("Shape2")
    stroke(.5, .5, .78, .60)
    assert alpha(.5, .5) == 255
    page.keyboard.press("Escape")
    frame()
    assert empty(), "Cancelling the angle preview left a gradient"
    stroke(.5, .5, .78, .60)
    move(.5, .75)
    page.mouse.down()
    page.mouse.up()
    frame()
    assert alpha(.5, .5) == 255
    undo()
    assert empty(), "The two steps of an elliptical gradient must undo together"
    for key in ("rubber", "transparent"):
        select("pen")
        stroke(.2, .5, .8, .5)
        assert alpha(.5, .5) > 235, key
        select(key)
        stroke(.5, .2, .5, .8)
        assert alpha(.5, .5) < 10 and alpha(.5, .25) == 0 and alpha(.4, .5) > 235, key
        undo()
        assert alpha(.5, .5) > 235, key
        undo()
        assert empty(), key

    for key in ("blend", "blur", "noPigment"):
        select(key)
        stroke(.2, .5, .8, .5)
        assert empty(), key
    # At 1% brush density with gap compensation a single dab contributes
    # less than half of one 8-bit alpha step. Overlapping dabs still add up.
    thin_alpha = []
    for key in ("thin", "thinAuto"):
        select(key)
        stroke(.2, .5, .8, .5)
        thin_alpha.append(alpha(.5, .5))
        undo()
        assert empty(), key
    assert 0 < thin_alpha[1] < thin_alpha[0] < 20, thin_alpha
    select("pen")
    color("#2663d8")
    stroke(.2, .5, .8, .5)
    base = pixel(.5, .5)
    select("thin")
    color("#d93b3b")
    stroke(.2, .5, .8, .5)
    washed = pixel(.5, .5)
    # A 44px wash picks up the transparent edges of the narrower 36px
    # stroke. A slight alpha reduction is expected at half paint density.
    assert base[0] < washed[0] < base[0] + 15 and 253 <= washed[3] <= 255, (base, washed)
    undo()
    assert pixel(.5, .5) == base
    undo()
    assert empty()

    for key in ("once", "shuffle"):
        select(key)
        stroke(.2, .5, .8, .5)
        widths = canvas.evaluate("""c => {
            const d = c.getContext('2d').getImageData(0, Math.floor(c.height/2), c.width, 1).data
            const spans = []
            let w = 0
            for(let i=3;i<d.length;i+=4) {
                if(d[i]>64) w++
                else if(w) { spans.push(w); w=0 }
            }
            return spans
        }""")
        assert len(widths) == 2 and min(widths) < max(widths) * .65, (key, widths)
        if key == "once":
            assert widths[0] > widths[1], widths
        undo()
        assert empty(), key

    for key in ("line", "rectangle", "ellipse"):
        select(key)
        move(.2, .2)
        page.mouse.down()
        move(.45, .55)
        frame()
        old = (.325, .55) if key == "ellipse" else (.45, .55)
        assert alpha(*old) > 100, ("missing preview", key)
        move(.8, .8)
        frame()
        assert alpha(*old) == 0, ("stale preview", key)
        page.mouse.up()
        frame()
        assert alpha(*old) == 0, ("stale commit", key)
        assert (alpha(.5, .5) > 100) == (key == "line"), key
        if key != "line":
            assert alpha(.5, .2) > 100 and alpha(.8, .5) > 100, key
            assert (alpha(.2, .2) > 100) == (key == "rectangle"), key
        undo()
        assert empty(), ("shape requires multiple undos", key)

    select("curve")
    stroke(.2, .7, .8, .7)
    move(.5, .25)
    frame()
    assert alpha(.5, .25) > 100 and alpha(.5, .7) == 0, "Curve preview"
    page.mouse.down()
    page.mouse.up()
    frame()
    assert alpha(.5, .25) > 100 and alpha(.5, .7) == 0, "Curve confirmation"
    undo()
    assert empty(), "Curve confirmation entered history twice"

    select("viewOnly")
    stroke(.2, .5, .8, .5)
    assert empty(), "Unsupported sub-tool silently painted with a default brush"
    assert not errors, errors
    print("PASS read-only sub-tools, clone source and stamp, view gestures, eyedropper, liquify, "
          "linear gradient, erasers, pure blends, faint watercolors, one-cycle stamps, drag shapes and undo")


if __name__ == "__main__":
    qa = ROOT / ".qa"
    if qa.is_symlink() or qa.is_junction() or qa.resolve().parent != ROOT:
        raise RuntimeError("Refusing redirected test workspace")
    qa.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=qa, prefix="tool-paint-") as profile:
        os.environ.update(TMP=profile, TEMP=profile, TMPDIR=profile)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True,
                                         args=["--disable-background-networking", "--no-first-run"])
            try:
                run(browser.new_page(viewport=dict(width=1556, height=1024), device_scale_factor=1.25,
                                     service_workers="block"))
            finally:
                browser.close()
