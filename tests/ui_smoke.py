"""Run from the project with python -B -X utf8 tests/ui_smoke.py.

Uses an existing Playwright installation and headless Edge. The backend runs
under the portable runtime, on a disposable database copy and private draft.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / ".qa"


def serve_copy(work: Path):
    import library
    import safeio
    import server

    if work.resolve().parent != QA.resolve() or not work.name.startswith("smoke-"):
        raise ValueError("Invalid test directory")
    dest = work / "sample.todb"
    with dest.open("xb") as stream:
        stream.write(safeio.read_stable(library.DB))
    if dest.samefile(library.DB):
        raise ValueError("Test database aliases the original")

    def refuse_install(*args, **kwargs):
        raise AssertionError("UI smoke tests must never install a library")

    safeio.install = refuse_install
    lib = library.Library(path=dest, home=work / "data")
    app = server.start(lib)
    try:
        print(app.url, flush=True)
        sys.stdin.readline()
    finally:
        app.shutdown()
        app.server_close()


@contextmanager
def sandbox():
    if QA.is_symlink() or QA.is_junction():
        raise RuntimeError("Refusing redirected .qa directory")
    QA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=QA, prefix="smoke-") as temp:
        work = Path(temp)
        saved = {k: os.getenv(k) for k in ("TMP", "TEMP", "TMPDIR")}
        os.environ.update({k: temp for k in saved})
        try:
            cmd = [ROOT / ".runtime/python.exe", "-B", "-X", "utf8", Path(__file__).resolve(),
                   "--serve-copy", work]
            with subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  encoding="utf-8") as proc:
                try:
                    url = proc.stdout.readline().strip()
                    if not url.startswith("http://127.0.0.1:"):
                        raise RuntimeError("Private test server did not start")
                    yield work, url
                finally:
                    proc.communicate("stop\n", timeout=25)
                    if proc.returncode:
                        raise RuntimeError("Private test server exited unexpectedly")
        finally:
            for key, prior in saved.items():
                if prior is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = prior


def exercise(page, work: Path, url: str):
    from playwright.sync_api import expect
    from uuid import uuid4

    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.set_default_timeout(15000)
    expect.set_options(timeout=15000)

    def load():
        page.goto(url, wait_until="networkidle")
        expect(page.locator("#rail [data-tool]").first).to_be_visible()
        expect(page.locator("#shelf .current")).to_be_visible()
        expect(page.locator("#left")).to_be_hidden()
        expect(page.locator("body")).to_have_class(re.compile(r"\btiles\b"))
        page.locator('#crumb [data-act="left"]').click()
        expect(page.locator("#tree .tool").first).to_be_visible()

    def step(count):
        expect(page.locator("#pending")).to_have_text(f"{count} 步草稿已保存")
        expect(page.locator("body.busy")).to_have_count(0)

    def tree(group_id):
        return page.locator(f'#tree [data-nav="{group_id}"]')

    def ids(locator):
        return locator.evaluate_all("(els) => els.map(e => e.dataset.id || e.dataset.nav)")

    # Use the actual load response, not JS internals, for the expected order.
    # The update status can arrive before a large library finishes loading.
    with page.expect_response(lambda res: res.url == url + "api" and
                              res.request.post_data_json.get("cmd") == "load") as initial:
        load()
    data = initial.value.json()
    assert data["test"] and Path(data["source"]).samefile(work / "sample.todb")
    nodes = data["nodes"]
    brushes = {}
    groups = {}
    for n in nodes:
        if n["hidden"]:
            continue
        if n["kind"] == "group":
            groups[n["id"]] = n
        elif n["kind"] == "brush":
            brushes.setdefault(n["parent"], []).append(n["id"])
    eligible = [g for g in groups if len(brushes.get(g, [])) >= 3]
    eligible.sort(key=lambda g: (groups[g]["name"] != "鉛筆", len(brushes[g])))
    source, target = next((s, t) for s in eligible for t in groups
                          if s != t and t in brushes and groups[s]["parent"] == groups[t]["parent"])
    tool = groups[source]["parent"]
    if tree(tool).get_attribute("aria-expanded") != "true":
        tree(tool).locator(".arrow").click()
    tree(source).click()
    rows = page.locator("#rows .row[draggable=true]")
    a, b, c = brushes[source][:3]
    assert ids(rows) == brushes[source]
    expect(rows.first.locator(".sample img")).to_be_visible()
    page.wait_for_function("document.querySelector('#rows [draggable=true] img')?.naturalWidth === 191")
    page.locator('#actions [data-act="move"]').hover()
    tip = page.locator("#tooltip")
    expect(tip).to_contain_text("先选择")
    expect(tip.locator("kbd")).to_have_text("Ctrl M")
    page.keyboard.press("Escape")
    expect(tip).to_be_hidden()
    page.locator('#actions [data-act="filter"]').focus()
    expect(tip).to_contain_text("筛选")
    expect(page.locator('#actions [data-act="filter"]')).to_have_attribute("aria-describedby", "tooltip")
    page.locator('#viewbar [data-act="light"]').click()
    expect(page.locator('#viewbar [data-act="light"]')).to_have_attribute("aria-pressed", "true")
    page.locator('#viewbar [data-act="light"]').click()
    assert page.locator("button").evaluate_all("bs=>bs.every(b=>!b.innerText.trim()&&b.ariaLabel&&b.dataset.tip)")

    # Select two brushes and drag them as a block onto a different group.
    rows.first.click()
    rows.nth(1).click(modifiers=["Control"])
    expect(page.locator(".row.picked")).to_have_count(2)
    rows.first.drag_to(page.locator(f'#shelf [data-nav="{target}"]'))
    step(1)
    assert ids(rows) == brushes[target] + [a, b]
    tree(source).click()
    assert ids(rows) == brushes[source][2:]
    tree(target).click()

    # Drop on the top half of the preceding row, then undo and redo.
    page.locator("#r" + b).drag_to(page.locator("#r" + a), target_position={"x": 6, "y": 30})
    step(2)
    assert ids(rows) == brushes[target] + [b, a]
    page.keyboard.press("Control+z")
    step(1)
    assert ids(rows)[-2:] == [a, b]
    page.keyboard.press("Control+y")
    step(2)
    assert ids(rows)[-2:] == [b, a]

    # Drag one group across its sibling within the same tool.
    page.locator('[data-act="list"]').click()
    order = [g for g in groups if groups[g]["parent"] == tool and g in brushes]
    after = order.index(source) < order.index(target)
    order.remove(source)
    order.insert(order.index(target) + int(after), source)
    tree(source).drag_to(tree(target), target_position={"x": 70, "y": 27 if after else 4})
    step(3)
    assert [g for g in ids(page.locator("#tree .group")) if g in order] == order
    assert ids(rows)[0] == c

    # Check the preview names, durable draft and keyboard review.
    prefix = "smoke-" + uuid4().hex[:10] + "-"
    tree(target).click()
    page.locator("#r" + b).click()
    page.locator("#r" + a).click(modifiers=["Shift"])
    page.keyboard.press("F2")
    page.fill("#prefix", prefix + "{nn}-")
    expect(page.locator("#renames b")).to_have_count(2)
    renamed = page.locator("#renames b").all_text_contents()
    assert renamed[0].startswith(prefix + "01-") and renamed[1].startswith(prefix + "02-")
    page.locator('#dialogbuttons [data-act="ok"]').click()
    step(4)
    assert len(json.loads((work / "data/draft.json").read_bytes())["steps"]) == 4
    load()
    step(4)
    page.keyboard.press("Control+s")
    expect(page.locator("dialog[open]")).to_be_visible()
    expect(page.locator("#content")).to_contain_text(str(work / "sample.todb"))
    page.keyboard.press("Escape")
    page.keyboard.press("Control+f")
    expect(page.locator("#query")).to_be_focused()
    page.fill("#query", prefix)
    expect(rows).to_have_count(2)
    assert ids(rows) == [b, a]
    assert rows.locator(".names span").all_text_contents() == renamed
    rows.first.dblclick()
    expect(tree(target)).to_have_attribute("aria-selected", "true")

    for width in (1220, 925, 610, 400):
        page.set_viewport_size({"width": width, "height": 700})
        if width==610:
            page.locator('#folders [data-act="left"]').click()
        expect(page.locator("#query")).to_be_visible()
        expect(page.locator("#left")).to_have_count(1)
        assert page.locator("#left").is_visible() == (width >= 840)
        assert page.locator("#right").is_visible() == (width >= 1080)
        for selector in ("header", "#toolbar", "#rows", "footer"):
            assert page.locator(selector).evaluate("e=>e.scrollWidth<=e.clientWidth+1"), (width, selector)
    page.locator('#crumb [data-act="left"]').click()
    expect(tree(source)).to_be_visible()
    tree(source).click()
    expect(page.locator("#left")).to_be_hidden()
    page.wait_for_load_state("networkidle")
    assert not errors, [e.replace(url, "[local]") for e in errors]
    print("PASS  multi-drag, row and group order, undo/redo, batch rename, draft reload, "
          "review, search, four window widths, zero console errors")


def main():
    from playwright.sync_api import sync_playwright
    with sandbox() as (work, url), sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        try:
            exercise(browser.new_page(viewport={"width": 1220, "height": 770}), work, url)
        finally:
            browser.close()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve-copy":
        serve_copy(Path(sys.argv[2]))
    else:
        main()
