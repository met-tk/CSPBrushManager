"""Opt-in input checks for the installed CSP 145 presets that need a prepared scene.

Called only by pad_library_smoke.py on its disposable database and private server.
Recipes are for this version's tool mix. Match operations and settings instead
of translated display names, row order, or personal preset identifiers.
"""
from playwright.sync_api import expect


def exercise_workflows(page, nodes, drawing_types):
    expected = {n["id"] for n in nodes if n["kind"] == "other"
                and n["toolType"] not in drawing_types | {"eraser"}}
    tested = set()
    canvas = page.locator("#paintCanvas")
    edges = page.locator("#paintEdges")
    red, blue = "#d93b3b", "#2663d8"

    def start():
        page.reload()
        page.locator('[data-act="paint"]').click()
        expect(canvas).to_be_visible()
        expect(canvas).not_to_have_attribute("aria-busy", "true")
        return snapshot()

    def choose(n):
        page.evaluate("uid => pick(uid)", n["id"])
        expect(page.locator("#paintName")).to_have_text(n["name"])
        expect(canvas).not_to_have_attribute("aria-busy", "true")
        assert page.locator("#paintKind").inner_text() not in ("基础圆笔", "仅供查看")
        canvas.focus()

    def tools(*kinds):
        for kind in kinds:
            for n in nodes:
                if n["id"] not in expected or n.get("toolType") != kind:
                    continue
                choose(n)
                settings = page.evaluate("async uid => (await api('paint_settings', {uid})).brush", n["id"])
                yield kind, settings, n
                tested.add(n["id"])

    def use(kind, condition=lambda b: True):
        for n in nodes:
            if n.get("toolType", "brush") != kind:
                continue
            if condition(page.evaluate("async uid => (await api('paint_settings', {uid})).brush", n["id"])):
                choose(n)
                return
        raise AssertionError(("Missing prerequisite", kind))

    def color(value):
        page.locator('[data-act="paintSwatch"]').click()
        page.locator(f'#paintPresets button[data-color="{value}"]').click()
        canvas.focus()

    def key(combo):
        canvas.focus()
        page.keyboard.press(combo)

    def stroke(*points):
        r = page.locator("#paintPaper").bounding_box()
        for i, (x, y) in enumerate(points):
            page.mouse.move(r["x"] + x*r["width"], r["y"] + y*r["height"], steps=6 if i else 1)
            if not i:
                page.mouse.down()
        page.mouse.up()

    def box(x, y, u, v):
        stroke((x, y), (u, y), (u, v), (x, v))

    def snapshot(selector="#paintCanvas"):
        # Compare composited output on two opaque backgrounds. Edge can
        # unpremultiply the same translucent channel differently on readback.
        return page.locator(selector).evaluate("""c => {
            if (c.hidden) return null
            return ['black','white'].map(color => {
                const p = document.createElement('canvas')
                p.width = c.width; p.height = c.height
                const g = p.getContext('2d', {willReadFrequently:true})
                g.fillStyle = color; g.fillRect(0,0,c.width,c.height)
                g.drawImage(c,0,0)
                return p.toDataURL()
            })
        }""")

    def undo(previous=None):
        key("Control+z")
        if previous is not None:
            assert snapshot() == previous, "Undo did not restore the active layer"

    def pixel(x, y):
        return canvas.evaluate("""(c,[x,y]) => Array.from(c.getContext('2d').getImageData(
            Math.floor(c.width*x),Math.floor(c.height*y),1,1).data)""", [x, y])

    def solid():
        use("lassoFill")
        color(blue)
        box(.29, .18, .68, .76)
        assert pixel(.4, .3) == [38, 99, 216, 255]
        return snapshot()

    def cut(x, y, u, v):
        key("c")
        box(x, y, u, v)
        key("c")
        return snapshot()

    def size(value):
        field = page.locator("#paintSize")
        field.fill(str(value))
        field.dispatch_event("input")
        canvas.focus()

    empty = start()
    base = solid()
    hole = cut(.43, .38, .53, .54)
    color(red)
    for kind, cfg, _ in tools("fill", "encloseFill", "autoSelect", "contourFill"):
        if kind == "encloseFill":
            box(.17, .09, .8, .89)
        else:
            stroke((.48, .45))
        if kind == "autoSelect":
            expect(edges).to_be_visible()
            assert snapshot() == hole
            key("Alt+Delete")
        assert snapshot() != hole and not pixel(.87, .4)[3], kind
        if cfg["eraser"]:
            assert not pixel(.36, .32)[3], kind
        else:
            assert pixel(.48, .45)[3], kind
        undo(hole)
        if kind == "autoSelect":
            undo(hole)
        expect(edges).not_to_be_visible()
    undo(base)
    use("lassoFill")
    pinhole = cut(.485, .49, .49, .5)
    assert not pixel(.487, .495)[3]
    for kind, _cfg, _node in tools("fillPen", "dustPen"):
        stroke((.43, .495), (.55, .495))
        assert pixel(.487, .495)[3] and not pixel(.79, .49)[3], kind
        undo(pinhole)
    undo(base)
    undo(empty)
    use("lassoFill")
    box(.47, .47, .473, .475)
    dot = snapshot()
    assert dot != empty
    for kind, _cfg, _node in tools("dustSelect", "removeDust"):
        if kind == "dustSelect":
            box(.25, .25, .7, .7)
            expect(edges).to_be_visible()
        else:
            stroke((.22, .22), (.7, .7))
            assert snapshot() == empty
        undo(dot)
    print("PASS fills, auto selection, dust and contour presets", flush=True)

    start()
    base = solid()
    color(red)
    for kind, _cfg, _node in tools("selection", "lassoSelect", "polySelect", "magneticSelect",
                         "shrinkSelect", "selectionPen", "selectionEraser"):
        if kind == "selection":
            stroke((.23, .13), (.75, .84))
        elif kind in ("polySelect", "magneticSelect"):
            for pt in ((.29, .18), (.68, .18), (.68, .76), (.29, .76)):
                stroke(pt)
            key("Enter")
        elif kind in ("selectionPen", "selectionEraser"):
            if kind == "selectionEraser":
                key("Control+a")
            stroke((.21, .45), (.74, .45))
        else:
            box(.20, .10, .77, .89)
        expect(edges).to_be_visible()
        assert snapshot() == base
        key("Alt+Delete")
        assert snapshot() != base
        if kind == "selectionEraser":
            assert pixel(.45, .45)[2] == 216 and pixel(.91, .91)[0] == 217
        elif kind != "selectionPen":
            assert pixel(.36, .35)[0] == 217 and not pixel(.91, .91)[3]
        undo(base)
        undo(base)
        if kind == "selectionEraser":
            undo(base)
        expect(edges).not_to_be_visible()
    print("PASS selections, clipped foreground fill and undo", flush=True)

    start()
    base = solid()
    for kind, _cfg, _node in tools("clone", "eyedropper", "zoom", "rotate", "hand", "moveLayer", "liquify"):
        if kind == "clone":
            page.keyboard.down("Alt")
            stroke((.44, .43))
            page.keyboard.up("Alt")
            stroke((.8, .46), (.83, .54))
            assert pixel(.81, .49)[3]
        elif kind == "eyedropper":
            color(red)
            stroke((.45, .45))
            expect(page.locator("#paintColor")).to_have_value(blue)
        elif kind == "liquify":
            stroke((.31, .48), (.23, .5))
        elif kind == "rotate":
            stroke((.76, .47), (.56, .84))
        elif kind == "zoom":
            stroke((.58, .46))
        else:
            stroke((.45, .45), (.62, .56))
        if kind in ("zoom", "rotate", "hand"):
            assert page.locator("#paintStage").evaluate("e => !!e.style.transform")
            key("Control+0")
        elif kind != "eyedropper":
            assert snapshot() != base
            undo()
        assert snapshot() == base, kind
    for _ in tools("selectLayer"):
        key("Control+Shift+n")
        assert snapshot() == empty
        stroke((.4, .4))
        assert snapshot() == base
    print("PASS clone, eyedroppers, view, layer movement and liquify", flush=True)

    start()
    for _, cfg, _ in tools("ruler"):
        ruler = cfg["ruler"]
        if cfg.get("input") == "path":
            for pt in ((.23, .29), (.39, .58), (.72, .34)):
                stroke(pt)
            key("Enter")
        else:
            stroke((.2, .24), (.72, .66))
            if ruler["rotate"] or cfg.get("geometry", {}).get("rotateAfter"):
                stroke((.66, .36))
            if ruler["kind"] == "perspective":
                stroke((.21, .73), (.68, .18))
        assert snapshot("#paintRulers") not in (None, empty) and snapshot() == empty
        undo()
        expect(page.locator("#paintRulers")).not_to_be_visible()
    for _ in tools("moveGrid"):
        net = snapshot("#paintRulers")
        stroke((.35, .62), (.6, .3))
        assert snapshot("#paintRulers") != net and snapshot() == empty
        undo()
        assert snapshot("#paintRulers") == net
    print("PASS rulers, perspective vanishing points and grid", flush=True)

    start()
    for _ in tools("text"):
        stroke((.5, .44))
        page.locator("#padTypeInput").fill("试画")
        page.keyboard.press("Control+Enter")
        assert snapshot() != empty
        undo(empty)
    use("balloon", lambda b: b["input"] == "figure" and not b["geometry"]["rotateAfter"])
    stroke((.21, .17), (.58, .64))
    original = snapshot()
    assert original != empty
    for kind, _cfg, _node in tools("balloonTail", "object"):
        if kind == "object":
            stroke((.38, .36), (.54, .48))
        else:
            stroke((.39, .4), (.7, .85))
        assert snapshot() != original
        undo(original)
    undo(empty)
    use("frame", lambda b: b["input"] == "figure" and not b["geometry"]["rotateAfter"])
    stroke((.22, .2), (.60, .68))

    def frame():
        return snapshot("#paintAbove"), snapshot("#paintBelow")

    previous = frame()
    for _ in tools("divideFrame"):
        stroke((.42, .09), (.42, .83))
        assert frame() != previous
        undo()
        assert frame() == previous
    print("PASS text, balloon tails, object manipulation and frame division", flush=True)

    start()
    page.locator('[data-act="paintLayers"]').click()
    page.locator('#padLayers [data-act="paintVectorLayer"]').click()
    page.keyboard.press("Escape")
    for _, cfg, vector in tools("vector"):
        mode = cfg["vector"]["mode"]
        if mode == "simplify":
            use("brush", lambda b: not b["eraser"] and b["opacity"] > .5)
            size(5)
            stroke((.14, .45), (.26, .45), (.28, .454), (.29, .447), (.3, .456), (.34, .45), (.7, .45))
        else:
            use("line")
            size(5)
            if mode == "connect":
                stroke((.12, .4), (.49, .4))
                stroke((.51, .4), (.83, .4))
            else:
                stroke((.12, .4), (.88, .4))
        original = snapshot()
        assert original != empty
        choose(vector)
        if mode == "connect":
            size(32)
            stroke((.44, .4), (.56, .4))
        elif mode == "simplify":
            size(90)
            stroke((.285, .452))
        elif mode == "redraw":
            stroke((.29, .4), (.42, .22), (.59, .26), (.73, .4))
        elif mode == "redrawWidth":
            size(24)
            stroke((.26, .4), (.67, .4))
        elif mode == "width":
            stroke((.50, .4))
        else:
            stroke((.46, .4), (.46, .57))
        assert snapshot() != original, mode
        undo(original)
        if mode == "connect":
            undo()
        undo(empty)
    print("PASS vector corrections on editable centerlines", flush=True)

    start()
    use("selection", lambda b: b.get("selectShape") == "rectangle")
    stroke((.17, .21), (.58, .66))

    def option(action):
        page.locator('[data-act="paintOptions"]').click()
        page.locator(f'#toolOptions [data-act="{action}"]').click()
        if page.locator("#toolOptions").is_visible():
            page.keyboard.press("Escape")
        canvas.focus()

    for _ in tools("moveTone"):
        option("paintToneLayer")
        key("Control+d")
        tone = snapshot()
        assert tone != empty
        stroke((.25, .35), (.43, .4))
        assert snapshot() != tone and not pixel(.82, .39)[3]
        undo(tone)
    for _ in tools("timeline"):
        option("paintAddCel")
        assert snapshot() == empty
        stroke((.58, .2), (.36, .2))
        assert snapshot() == tone
        stroke((.33, .27))
        assert snapshot() == empty
    for _ in tools("lightTable"):
        option("paintPrevLight")
        original = snapshot("#paintLight")
        assert original not in (None, empty)
        stroke((.22, .22), (.39, .39))
        assert snapshot("#paintLight") != original and snapshot() == empty
        undo(empty)
        assert snapshot("#paintLight") == original
    print("PASS masked tone, timeline and reference-only light table", flush=True)

    assert tested == expected, ("Untested workflow presets", expected - tested)
    print("PASS scene-dependent actions for", len(tested), "presets", flush=True)
