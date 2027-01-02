"""Exercise the drawing pad in Edge without CSP, tablet hardware or network access.

Run with python -B -X utf8 tests/paint_ui_smoke.py. Chromium's input dispatcher
supplies pen samples. Pixel assertions read the rendered canvas and account for
the backing-store scale, independently of the application's rendering code.
"""
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import i18n
ORIGIN = "http://127.0.0.1:38474/"
MIME = {"": "text/html", "app.js": "text/javascript", "app.css": "text/css", "mark.svg": "image/svg+xml"}


def run(page):
    errors, requested = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(7000)
    nodes = [dict(id="root", kind="root", name="", parent=None, selected="pen"),
             dict(id="pen", kind="tool", name="笔", parent="root", selected="ink"),
             dict(id="ink", kind="group", name="墨", parent="pen", selected="brush")]
    for key, name, size in (("brush", "钢笔", 40), ("other", "铅笔 <细线> & 草稿", 12)):
        nodes.append(dict(id=key, kind="brush", name=name, size=size, parent="ink", style="basic",
                          unit="px", opacity=100, flow=100, icon=101, refs=[[], [], [], []]))
    # Keep both draft actions available to catch shortcuts escaping the pad.
    live = dict(nodes=nodes, current="brush", root="root", running=False, rev="rev",
                steps=[dict(label="草稿", ops=[])], redo=1, conflict=False, warnings=[],
                test=True, restore=None, preview="mock")
    settings = dict(points=[[0, 0], [.5, .2], [1, 1]], source="csp", status="synced")
    brush = dict(opacity=1, flow=1, hardness=1, thickness=1, vertical=False, rotation=0,
                 spacing=.1, tips=0, texture=False, rotationRandom=0, followDirection=False,
                 minPixel=False, patternOrder=0, pixel=False, spray=False, ribbon=False, dual=False)

    def reply(route):
        req = route.request
        if not req.url.startswith(ORIGIN):
            errors.append("Unexpected external request")
            return route.abort()
        path = req.url[len(ORIGIN):]
        if path in MIME:
            return route.fulfill(body=(ROOT / "ui" / (path or "index.html")).read_bytes(),
                                 content_type=MIME[path])
        if path == "i18n-boot.js":
            return route.fulfill(body=i18n.boot_script("zh-CN"), content_type="text/javascript; charset=utf-8")
        if path in i18n.ASSETS:
            asset = i18n.ROOT / path
            return route.fulfill(body=asset.read_bytes(), content_type=i18n.ASSETS[path]) if asset.is_file() else route.fulfill(status=404)
        if path.startswith("img/mock/"):
            return route.fulfill(body=(ROOT / "ui/mark.svg").read_bytes(), content_type=MIME["mark.svg"])
        if path != "api" or req.method != "POST":
            errors.append("Unexpected request " + path)
            return route.abort()
        msg = req.post_data_json
        cmd = msg["cmd"]
        if cmd == "paint_settings":
            uid = msg.get("uid")
            requested.append(uid)
            match = next((n for n in nodes if n["id"] == uid and n["kind"] == "brush"), None)
            if not match:
                errors.append("Invalid preview brush")
                return route.fulfill(status=409, json=dict(error="笔刷不存在"))
            # A decreasing second curve distinguishes global calibration from
            # the brush's own size dynamics. The pressure meter shows only the former.
            curve = [[0, 0], [1, 1]] if uid == "brush" else [[0, 1], [1, 0]]
            params = dict(brush, size=match["size"], pressure={"size": curve})
            return route.fulfill(json=dict(settings, brush=params))
        if cmd in ("load", "refresh"):
            return route.fulfill(json=live)
        if cmd == "poll":
            return route.fulfill(json=dict(rev=live["rev"], running=False))
        if cmd == "update_status":
            return route.fulfill(json=dict(phase="idle", current="1.6.0", auto=False))
        errors.append("Unexpected command " + cmd)
        return route.fulfill(status=409, json=dict(error="不可写入"))

    def button(name):
        return page.locator(f'[data-act="paint{name}"]:visible').first

    page.route("**/*", reply)
    page.goto(ORIGIN)
    panel = page.locator("#paintPanel")
    canvas = page.locator("#paintCanvas")
    curve = page.locator("#paintCurve")
    size = page.locator("#paintSize")
    pressure = page.locator("#paintPressure")
    cdp = page.context.new_cdp_session(page)

    def ink_width(fraction=.5):
        # For a horizontal stroke, count pixels with visible ink through its midpoint.
        return canvas.evaluate("""(c, fraction) => {
            const column = c.getContext("2d").getImageData(Math.floor(c.width * fraction), 0, 1, c.height).data
            let pixels = 0
            for (let i = 3; i < column.length; i += 4) if (column[i] > 12) pixels++
            return pixels * c.getBoundingClientRect().height / c.height
        }""", fraction)

    def ink_bounds():
        # The paper grows from the top left, so its center moves on resize.
        return canvas.evaluate("""c => {
            const pixels = c.getContext("2d").getImageData(0, 0, c.width, c.height).data
            let left = c.width, top = c.height, right = -1, bottom = -1
            for (let i = 3; i < pixels.length; i += 4) {
                if (pixels[i] <= 12) continue
                const at = i >> 2, x = at % c.width, y = Math.floor(at / c.width)
                left = Math.min(left, x); right = Math.max(right, x)
                top = Math.min(top, y); bottom = Math.max(bottom, y)
            }
            return right < 0 ? [] : [left, top, right, bottom]
        }""")

    def frame():
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

    def draw_pen(force, mapped, start=None):
        box = canvas.bounding_box()
        y = box["y"] + box["height"] / 2

        def send(kind, fraction, pressure):
            up = kind == "mouseReleased"
            cdp.send("Input.dispatchMouseEvent", dict(
                type=kind, pointerType="pen", force=pressure, buttons=0 if up else 1,
                button="none" if kind == "mouseMoved" else "left", clickCount=1,
                x=box["x"] + box["width"] * fraction, y=y))

        if start is None:
            start = force
        send("mousePressed", .25, start)
        try:
            for i in range(1, 13):
                send("mouseMoved", .25 + .5 * i / 12, start + (force - start) * i / 12)
            frame()
            observed = pressure.evaluate("e => Number(e.value)")
            assert abs(observed - mapped) < .025, ("mapped pressure", force, mapped, observed)
        finally:
            send("mouseReleased", .75, 0)
        frame()
        return ink_width()

    def clear():
        button("Clear").click()
        frame()
        assert ink_width() == 0

    def drag(selector, dx, dy):
        box = page.locator(selector).bounding_box()
        x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + dx, y + dy, steps=6)
        page.mouse.up()
        frame()

    expect(panel).not_to_be_visible()
    button("").focus()
    page.keyboard.press("Enter")
    expect(canvas).to_be_visible()
    expect(curve).to_have_attribute("data-source", "csp")
    expect(page.locator("#paintName")).to_contain_text("钢笔")
    expect(size).to_have_value("40")
    expect(canvas).to_have_css("touch-action", "none")
    assert requested and requested[-1] == "brush"
    assert panel.locator("button").evaluate_all("""buttons => buttons.length && buttons.every(b =>
        !b.textContent.trim() && b.ariaLabel && b.dataset.tip && b.querySelector("svg,img"))""")
    assert ink_width() == 0
    expect(button("Undo")).to_be_disabled()

    # A palm contact must not leave ink or consume a history entry.
    box = canvas.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    cdp.send("Input.dispatchTouchEvent", dict(type="touchStart", touchPoints=[dict(x=x, y=y)]))
    cdp.send("Input.dispatchTouchEvent", dict(type="touchEnd", touchPoints=[]))
    frame()
    assert ink_width() == 0
    expect(button("Undo")).to_be_disabled()

    calibrated = draw_pen(.5, .2)
    assert calibrated > 0
    # Drawing shortcuts must not send the library's undo/redo commands.
    canvas.focus()
    page.keyboard.press("Control+z")
    frame()
    assert ink_width() == 0
    page.keyboard.press("Control+y")
    frame()
    assert abs(ink_width() - calibrated) <= 1
    clear()
    button("Undo").click()
    frame()
    assert abs(ink_width() - calibrated) <= 1
    button("Redo").click()
    frame()
    assert ink_width() == 0

    # Equal physical pressure should lay down more ink with calibration bypassed.
    button("Pressure").click()
    expect(curve).to_have_attribute("data-source", "raw")
    raw = draw_pen(.5, .5)
    assert raw > calibrated * 1.4, ("pressure did not affect diameter", calibrated, raw)
    clear()
    button("Pressure").click()
    expect(curve).to_have_attribute("data-source", "csp")
    heavy = draw_pen(.9, .84)
    assert heavy > raw * 1.2, (heavy, raw)
    clear()
    draw_pen(.9, .84, start=.25)
    assert ink_width(.65) > ink_width(.35) * 1.6 > 0
    clear()

    # Mouse drawing and erasing work independently of hardware pressure.
    box = canvas.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x - 40, y)
    page.mouse.down()
    page.mouse.move(x + 40, y, steps=8)
    page.mouse.up()
    frame()
    mouse_ink = ink_width()
    assert mouse_ink > 0
    button("Eraser").click()
    page.mouse.move(x, y - 45)
    page.mouse.down()
    page.mouse.move(x, y + 45, steps=12)
    page.mouse.up()
    frame()
    assert ink_width() < mouse_ink
    button("Undo").click()
    button("Eraser").click()
    frame()
    assert ink_width() > 0

    # Focus changes replace the brush parameters, not the sketch.
    page.locator("#rother").click()
    expect(page.locator("#paintName")).to_contain_text(nodes[-1]["name"])
    expect(size).to_have_value("12")
    assert requested[-1] == "other"
    assert ink_width() > 0
    bounds = ink_bounds()
    assert bounds
    button("Expand").click()
    frame()
    assert ink_bounds() == bounds
    button("Expand").click()
    frame()
    window = panel.bounding_box()
    drag("#paintGrip", -90, -50)
    assert panel.bounding_box()["x"] < window["x"] - 50
    drag("#paintResize", 45, 25)
    assert panel.bounding_box()["width"] > window["width"] + 20
    assert ink_bounds() == bounds
    button("Close").click()
    expect(panel).not_to_be_visible()
    page.keyboard.press("Control+p")
    expect(canvas).to_be_visible()
    frame()
    assert ink_bounds() == bounds

    # Simulate a settings file becoming unavailable and then being saved by CSP.
    clear()
    before = draw_pen(.5, .2)
    settings.update(source="linear", status="missing", points=[[0, 0], [1, 1]])
    expect(curve).to_have_attribute("data-source", "linear", timeout=8000)
    settings.update(source="csp", status="synced", points=[[0, 0], [.5, .75], [1, 1]])
    expect(curve).to_have_attribute("data-source", "csp", timeout=8000)
    clear()
    after = draw_pen(.5, .75)
    assert before > after * 1.5 > 0, ("per-brush curve was not applied after calibration", before, after)
    for width in (940, 510, 400, 320):
        page.set_viewport_size(dict(width=width, height=700))
        frame()
        expect(canvas).to_be_visible()
        for selector in ("header", "#paintPanel", "#paintHead", "#paintBar", "#paintFoot"):
            assert page.locator(selector).evaluate("e => e.scrollWidth <= e.clientWidth + 1"), (width, selector)
        box = canvas.bounding_box()
        assert box["x"] >= -1 and box["x"] + box["width"] <= width + 1, (width, box)
    assert not errors, errors
    # Reset viewport and exercise new CSP shortcuts, color picker, eyedropper, and perceptual mixing.
    page.set_viewport_size(dict(width=1320, height=820))
    frame()
    clear()
    page.locator("#rbrush").click()
    expect(size).to_have_value("40")

    # 1. Ctrl+Alt + drag dynamically resizes brush without leaving ink.
    box = canvas.bounding_box()
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(cx, cy)
    page.keyboard.down("Control")
    page.keyboard.down("Alt")
    page.mouse.down()
    page.mouse.move(cx + 60, cy, steps=5)
    page.mouse.up()
    page.keyboard.up("Alt")
    page.keyboard.up("Control")
    frame()
    resized = float(size.input_value())
    assert resized > 55, ("Ctrl+Alt drag did not increase size", resized)
    assert ink_width() == 0, "Ctrl+Alt resize should not leave ink"

    # 2. Color popover, preset swatch, perceptual Blue+Yellow -> Green mixing, and Alt eyedropper.
    def pixel_at(fx, fy):
        return canvas.evaluate("""(c, [fx, fy]) => {
            const x = Math.min(c.width - 1, Math.max(0, Math.floor(c.width * fx)))
            const y = Math.min(c.height - 1, Math.max(0, Math.floor(c.height * fy)))
            return Array.from(c.getContext("2d").getImageData(x, y, 1, 1).data)
        }""", [fx, fy])

    sizes_target = 36
    size.fill(str(sizes_target))
    size.dispatch_event("input")
    button("Swatch").click()
    expect(page.locator("#paintColorPop")).to_be_visible()
    page.locator('#paintPresets button[data-color="#2663d8"]').click()
    expect(page.locator("#paintColor")).to_have_value("#2663d8")
    # Paint a blue stroke across the center.
    page.mouse.move(box["x"] + box["width"] * .3, cy)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * .7, cy, steps=10)
    page.mouse.up()
    frame()
    blue_px = pixel_at(.5, .5)
    assert blue_px[2] > 170 and blue_px[3] > 200, ("Expected blue stroke", blue_px)

    # Moving the pointer outside the pad must keep pixels intact and transparent outside strokes (no blackout).
    page.mouse.move(10, 10)
    frame()
    assert pixel_at(.5, .5) == blue_px, "Leaving pad altered painted pixels"
    assert pixel_at(.05, .05)[3] == 0, "Leaving pad darkened transparent area"

    # Enable color mixing (M) and paint yellow over the blue center -> perceptual green!
    canvas.focus()
    page.keyboard.press("m")
    expect(button("Mix")).to_have_attribute("aria-pressed", "true")
    button("Swatch").click()
    page.locator('#paintPresets button[data-color="#f2cc2e"]').click()
    page.mouse.move(cx, box["y"] + box["height"] * .25)
    page.mouse.down()
    page.mouse.move(cx, box["y"] + box["height"] * .75, steps=10)
    page.mouse.up()
    frame()
    mixed_px = pixel_at(.5, .5)
    assert mixed_px[1] > mixed_px[0] + 15 and mixed_px[1] > mixed_px[2] + 15 and mixed_px[3] > 200, (
        "Expected perceptual green from blue + yellow mixing", mixed_px)

    # Alt + click picks the mixed green color directly from the canvas.
    page.keyboard.down("Alt")
    page.mouse.click(cx, cy)
    page.keyboard.up("Alt")
    frame()
    picked_hex = page.locator("#paintColor").input_value()
    pr, pg, pb = int(picked_hex[1:3], 16), int(picked_hex[3:5], 16), int(picked_hex[5:7], 16)
    assert pg > pr + 10 and pg > pb + 10, ("Alt eyedropper did not pick mixed green", picked_hex)

    # X swaps foreground/background; C toggles transparent brush erase; Delete clears (undoable).
    canvas.focus()
    page.keyboard.press("x")
    assert page.locator("#paintColor").input_value() != picked_hex
    page.keyboard.press("x")
    assert page.locator("#paintColor").input_value() == picked_hex
    page.keyboard.press("c")
    page.mouse.move(box["x"] + box["width"] * .3, cy)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * .7, cy, steps=10)
    page.mouse.up()
    frame()
    assert pixel_at(.5, .5)[3] < 30, "C transparent ink did not erase with brush tip"
    page.keyboard.press("Control+z")
    frame()
    assert pixel_at(.5, .5)[3] > 200

    # Space+drag pans, Ctrl+wheel zooms, and Ctrl+0 resets view transform.
    page.keyboard.down(" ")
    page.mouse.move(cx, cy)
    page.mouse.down()
    page.mouse.move(cx + 40, cy + 20, steps=4)
    page.mouse.up()
    page.keyboard.up(" ")
    frame()
    assert page.locator("#paintStage").evaluate("e => e.style.transform.includes('translate')")
    page.keyboard.press("Control+0")
    frame()
    assert page.locator("#paintStage").evaluate("e => e.style.transform === ''")

    # Delete clears canvas and Ctrl+Z restores it.
    page.keyboard.press("Delete")
    frame()
    assert ink_width() == 0
    page.keyboard.press("Control+z")
    frame()
    assert ink_width() > 0

    # Every button on the whole page (including color popover) must remain icon-only with aria-label and data-tip.
    assert page.locator("button").evaluate_all("""bs => bs.every(b =>
        !b.textContent.trim() && b.ariaLabel && b.dataset.tip && b.querySelector("svg,img"))""")
    assert not errors, errors
    print("PASS isolated pen pressure, CSP mapping and live changes, rendered width, palm rejection, "
          "mouse, eraser, keyboard history, brush switching, pad retention, responsive layout, "
          "Ctrl+Alt resize, color popover, perceptual mixing, Alt eyedropper, transparent ink, pan/zoom and no blackout")


if __name__ == "__main__":
    qa = ROOT / ".qa"
    if qa.is_symlink() or qa.is_junction() or qa.resolve().parent != ROOT:
        raise RuntimeError("Refusing redirected test workspace")
    qa.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=qa, prefix="paint-ui-") as profile:
        os.environ.update(TMP=profile, TEMP=profile, TMPDIR=profile)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True,
                                         args=["--disable-background-networking", "--no-first-run"])
            try:
                run(browser.new_page(viewport=dict(width=1320, height=820), has_touch=True,
                                     device_scale_factor=1.25, service_workers="block"))
            finally:
                browser.close()
