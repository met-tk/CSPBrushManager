"""Opt-in integration check against a private copy of the installed CSP tool database.

Use system Python with Playwright for this file. The settings check runs under
the project's portable Python and never opens the installed database for writes.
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
        assert not errors, (kind, errors[:2])
        checked[kind] += 1
        if sum(checked.values()) % 50 == 0:
            print("Checked", sum(checked.values()), "read-only tools", flush=True)
    assert sum(checked.values()) == sum(n["kind"] == "other" for n in nodes)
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
