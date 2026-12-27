"""Opt-in integration check against a private copy of the installed CSP tool database.

Use system Python with Playwright for this file. The settings check runs under
the project's portable Python and never opens the installed database for writes.
Pass --strokes to also exercise every brush and eraser against a two-color sample.
Pass --drawings for real mouse gestures on gradients, figures and comic tools.
Pass --workflows to exercise the remaining tools on prepared layers and selections.
"""
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def decode_all(sample):
    sys.path.insert(0, str(ROOT))
    import layout
    import library
    import stroke

    assert sample.name == "sample.todb" and sample.parent.parent == (ROOT / ".qa").resolve()
    raw = sample.read_bytes()
    tree = layout.parse(raw)
    ids = {n["variant"]: n for n in tree["nodes"] if n.get("variant")}
    with library.memory(raw) as db:
        params = stroke.assemble(db, ids, library.MATERIAL, {})
    counts = collections.Counter()
    for n in tree["nodes"]:
        if n["kind"] not in {"brush", "other"}:
            continue
        expected = n.get("toolType", "brush")
        b = stroke.paint_settings(params, n["id"])
        assert n.get("paintable") and b, (expected, "missing canvas action")
        assert b["toolType"] == expected or (expected, b["toolType"]) == ("brush", "eraser")
        json.dumps(b, allow_nan=False)
        if expected == "gradient":
            assert len(b["gradient"]["stops"]) >= 2
        counts[expected] += 1
    print(json.dumps(counts, sort_keys=True))


def exercise_brushes(page, nodes, errors):
    """Draw across two pigments and transparency. Pure blenders need both colors."""
    seed = next((n for n in nodes if n.get("selectShape") == "rectangle"
                 and n.get("toolType") == "selection"), None)
    assert seed, "The optional stroke sweep requires a rectangle selection preset"
    brushes = [n["id"] for n in nodes if n["kind"] == "brush" or n.get("toolType") == "eraser"]
    page.evaluate("""async id => {
        const c = document.getElementById('paintCanvas'), g = c.getContext('2d')
        const bytes = () => new Uint32Array(g.getImageData(0, 0, c.width, c.height).data.buffer)
        const choose = async id => {
            pick(id)
            const limit = performance.now() + 12000
            while(c.hasAttribute('aria-busy')){
                if(performance.now() > limit) throw Error('Tool loading timed out ' + id)
                await new Promise(resolve => setTimeout(resolve, 5))
            }
            const kind = document.getElementById('paintKind').textContent
            if(['基础圆笔','仅供查看'].includes(kind)) throw Error('Unexpected fallback ' + id)
        }
        const stroke = (x, y, ex, ey, type = 'pen') => {
            const box = document.getElementById('paintPaper').getBoundingClientRect()
            const fire = (event, k) => c.dispatchEvent(new PointerEvent('pointer' + event, {
                bubbles:true, cancelable:true, pointerType:type, pointerId:42,
                button:event === 'move' ? -1 : 0, buttons:event === 'up' ? 0 : 1,
                pressure:event === 'up' ? 0 : .82,
                clientX:box.left + (x + (ex - x) * k) * box.width,
                clientY:box.top + (y + (ey - y) * k) * box.height
            }))
            fire('down', 0)
            for(let j = 1; j <= 8; j++) fire('move', j / 8)
            fire('up', 1)
        }
        await choose(id)
        for(const [start, end] of [[.1, .46], [.46, .65]]){
            stroke(start, .1, end, .9)
            paintPad.action('paintFlood')
            paintPad.action('paintDeselect')
            paintPad.action('paintSwap')
        }
        const original = bytes()
        const sample = x => original[Math.floor(c.height / 2) * c.width + Math.floor(c.width * x)]
        if(!sample(.3) || !sample(.56) || sample(.3) === sample(.56) || sample(.8))
            throw Error('Expected two solid colors and a transparent area')
        const changed = () => bytes().some((value, i) => value !== original[i])
        window.testBrush = async id => {
            await choose(id)
            if(changed()) throw Error('Selecting a tool changed the canvas ' + id)
            // At native scale a sparse 2000 px spray can legitimately miss a
            // 701 x 378 pad. Keep its actual size, density and scatter radius.
            // Only for sprays larger than the paper, probe a reproducible
            // sequence of positions. Still require visible ink and exact undo.
            const paper=document.getElementById('paintPaper')
            const oversized=Number(document.getElementById('paintSize').value)>
                Math.min(paper.clientWidth,paper.clientHeight)
            const spread=oversized&&(await api('paint_settings',{uid:id})).brush?.spray
            const random=Math.random
            let seed=0x42727573
            try{
                if(spread)Math.random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
                for(let j=0;j<(spread?16:1);j++){
                    stroke(.32, .47, .78, .53)
                    if(changed())break
                    stroke(.82, .32, .28, .67, 'mouse')
                    if(changed())break
                }
            }finally{Math.random=random}
            if(!changed()) return false
            paintPad.action('paintUndo')
            if(changed()) throw Error('Stroke did not undo cleanly ' + id)
            return true
        }
    }""", seed["id"])
    unchanged = []
    for start in range(0, len(brushes), 40):
        group = brushes[start:start + 40]
        unchanged.extend(page.evaluate("""async ids => {
            const missing = []
            for(const id of ids) if(!await window.testBrush(id)) missing.push(id)
            return missing
        }""", group))
        assert not errors, errors[:2]
        if start % 200 == 0 or start + len(group) == len(brushes):
            print("Checked", start + len(group), "strokes,", len(unchanged), "unchanged", flush=True)
    assert not unchanged, ("Inspect zero-output presets, including intentional zero opacity", unchanged)
    print("PASS drawing and pixel-exact undo for", len(brushes), "brush and eraser presets", flush=True)


DRAWING_TYPES = {
    "gradient", "line", "ellipse", "curve", "rectangle", "polygon",
    "polyline", "spline", "quadratic", "bezier", "lassoFill",
    "frame", "balloon", "speedLines", "focusLines",
}


def exercise_drawing(page, node, canvas):
    """Test the preset's input gesture and a single undo, including frame overlays."""
    kind = node["toolType"]
    brush = page.evaluate("async uid => (await api('paint_settings', {uid})).brush", node["id"])
    history = page.locator("[data-act=paintUndo]")
    assert history.is_disabled(), (kind, "uncleared history")
    box = page.locator("#paintPaper").bounding_box()

    def move(x, y, steps=1):
        page.mouse.move(box["x"] + x * box["width"], box["y"] + y * box["height"], steps=steps)

    def stroke(*points):
        move(*points[0])
        page.mouse.down()
        for pt in points[1:]:
            move(*pt, steps=5)
        page.mouse.up()

    def has_output(eraser=False):
        return page.evaluate("""erase => ['paintCanvas','paintBelow','paintAbove'].some(id => {
            const c = document.getElementById(id)
            if (c.hidden || !c.width || !c.height) return false
            const p = c.getContext('2d').getImageData(0, 0, c.width, c.height).data
            for (let i = 3; i < p.length; i += 4) if (erase ? p[i] < 255 : p[i]) return true
            return false
        })""", eraser)

    canvas.focus()
    erase = brush.get("eraser", False)
    if erase:
        page.keyboard.press("Alt+Delete")
        assert not has_output(True), "Eraser needs an opaque test surface"
    if brush.get("input") == "path" or kind in {"polyline", "spline", "quadratic", "bezier"}:
        for pt in ((.19, .27), (.40, .64), (.68, .38), (.70, .74)):
            stroke(pt)
        page.keyboard.press("Enter")
    elif brush.get("input") == "pen" or kind == "lassoFill":
        stroke((.25, .22), (.67, .22), (.70, .71), (.23, .69), (.24, .24))
    elif kind == "focusLines":
        stroke((.48, .44), (.73, .74))
    else:
        stroke((.25, .26), (.72, .69))
    if kind == "curve" or brush.get("geometry", {}).get("rotateAfter") or brush.get("gradient", {}).get("shape") == 2:
        stroke((.65, .35))
    assert history.is_enabled() and has_output(erase), (kind, node["id"], "no output")
    page.keyboard.press("Control+z")
    if erase:
        assert not has_output(True), (kind, "eraser undo")
        page.keyboard.press("Control+z")
    assert not has_output() and history.is_disabled(), (kind, node["id"], "undo")


def ui_check(work, url, page):
    from playwright.sync_api import expect

    sample = work / "sample.todb"
    before = hashlib.sha256(sample.read_bytes()).digest()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(12000)
    with page.expect_response(lambda r: r.url == url + "api" and r.request.post_data_json["cmd"] == "load") as load:
        page.goto(url)
    data = load.value.json()
    assert data["test"]
    nodes = [n for n in data["nodes"] if n["kind"] in {"brush", "other"}]
    totals = collections.Counter(n.get("toolType", "brush") for n in nodes)
    result = subprocess.check_output([ROOT / ".runtime/python.exe", "-B", "-X", "utf8",
                                      Path(__file__).resolve(), "--decode", sample.resolve()], cwd=ROOT)
    assert json.loads(result) == totals
    print("PASS settings for", len(nodes), "sub-tools across", len(totals), "types", flush=True)

    canvas = page.locator("#paintCanvas")
    page.locator('[data-act="paint"]').click()
    expect(canvas).to_be_visible()
    drawn = 0
    panel = page.locator("#toolOptions")
    checked = collections.Counter()
    for n in nodes:
        if n["kind"] != "other":
            continue
        kind = n["toolType"]
        page.fill("#query", n["name"])
        row = page.locator("#r" + n["id"])
        expect(row).to_be_visible()
        row.click(position=dict(x=44,y=18))
        expect(page.locator("#paintName")).to_have_text(n["name"])
        expect(canvas).not_to_have_attribute("aria-busy", "true")
        assert page.locator("#paintKind").inner_text() not in ("基础圆笔", "仅供查看")
        assert row.get_attribute("draggable") == "false"
        assert row.locator("input").count() == 0
        options = page.locator('[data-act="paintOptions"]')
        if options.is_visible():
            options.click()
            expect(panel).to_be_visible()
            assert panel.evaluate("""el => {
                const r = el.getBoundingClientRect()
                return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight &&
                    el.scrollWidth <= el.clientWidth + 4 && el.children.length > 0 &&
                    !el.innerHTML.includes('undefined') &&
                    [...el.querySelectorAll('button')].every(b=>!b.textContent.trim() && b.ariaLabel &&
                        b.dataset.tip && b.querySelector('svg path[d]'))
            }"""), (kind, "invalid controls")
            page.keyboard.press("Escape")
        if "--drawings" in sys.argv and kind in DRAWING_TYPES:
            exercise_drawing(page, n, canvas)
            drawn += 1
        assert not errors, (kind, errors[:2])
        checked[kind] += 1
        if sum(checked.values()) % 50 == 0:
            print("Checked", sum(checked.values()), "read-only tools", flush=True)
    assert sum(checked.values()) == sum(n["kind"] == "other" for n in nodes)
    if "--drawings" in sys.argv:
        assert drawn == sum(totals[kind] for kind in DRAWING_TYPES)
        print("PASS mouse gestures and undo for", drawn, "drawing presets", flush=True)
    if "--strokes" in sys.argv:
        exercise_brushes(page, nodes, errors)
    if "--workflows" in sys.argv:
        from pad_workflows import exercise_workflows
        exercise_workflows(page, nodes, DRAWING_TYPES)
    assert before == hashlib.sha256(sample.read_bytes()).digest()
    assert not (work / "data/draft.json").exists()
    assert not errors
    print("PASS", sum(checked.values()), "read-only presets, no layout errors, drafts or database changes", flush=True)


def main():
    from playwright.sync_api import sync_playwright
    from ui_smoke import sandbox

    with sandbox() as (work, url), sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True, args=["--disable-background-networking"])
        try:
            page = browser.new_page(viewport=dict(width=1460, height=900), device_scale_factor=1.25)
            ui_check(work, url, page)
        finally:
            browser.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--decode":
        decode_all(Path(sys.argv[2]))
    else:
        main()
