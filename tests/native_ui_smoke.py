"""Exercise the real frontend in headless Edge with synthetic, intercepted HTTP.

No CSP library, application process or manager service is used. Run with
python -B -X utf8 tests/native_ui_smoke.py using the existing Playwright.
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import i18n
ORIGIN = "http://127.0.0.1:38081/"
FILES = {"": "index.html", "app.js": "app.js", "app.css": "app.css", "mark.svg": "mark.svg"}
MIME = {".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}


def run(page):
    errors, requests, held = [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(5000)
    expect.set_options(timeout=5000)
    nodes = [
        dict(id="root", kind="root", name="", parent=None),
        dict(id="pen", kind="tool", name="笔", parent="root"),
        dict(id="ink", kind="group", name="墨水", parent="pen", selected="brush"),
        dict(id="brush", kind="brush", name="画笔", parent="ink"),
        dict(id="second", kind="brush", name="画笔乙", parent="ink"),
        dict(id="alt", kind="group", name="铅笔", parent="pen", selected="other"),
        dict(id="other", kind="brush", name="铅笔甲", parent="alt"),
    ]
    state = dict(nodes=nodes, current="brush", root="root", running=True,
                 rev="rev-1", steps=[], redo=0, conflict=False, warnings=[],
                 test=False, restore="prior", source="synthetic", preview="abc")
    mode = "ok"

    def reply(route):
        request = route.request
        path = urlparse(request.url).path.lstrip("/")
        if not request.url.startswith(ORIGIN):
            return route.abort()
        if path in FILES:
            p = ROOT / "ui" / FILES[path]
            return route.fulfill(body=p.read_bytes(), content_type=MIME[p.suffix])
        if path == "i18n-boot.js":
            return route.fulfill(body=i18n.boot_script("zh-CN"), content_type="text/javascript; charset=utf-8")
        if path in i18n.ASSETS:
            asset = i18n.ROOT / path
            return route.fulfill(body=asset.read_bytes(), content_type=i18n.ASSETS[path]) if asset.is_file() else route.fulfill(status=404)
        if path != "api" or request.method != "POST":
            return route.abort()
        msg = request.post_data_json
        cmd = msg["cmd"]
        requests.append(msg)
        if cmd == "update_status":
            return route.fulfill(json=dict(phase="idle", current="1.5.0", version="", notes="",
                                           received=0, total=0, error="", auto=False,
                                           canInstall=True, installBlock=""))
        if cmd == "poll" and msg.get("rev") == state["rev"]:
            return route.fulfill(json=dict(rev=state["rev"],running=state["running"],
                                            writeBlock=state.get("writeBlock","")))
        if cmd in {"load", "refresh", "poll"}:
            return route.fulfill(json=state)
        if cmd == "export" and mode == "blockedExport":
            return route.fulfill(json=dict(state,result="mock/copy.todb"))
        if cmd in {"commit", "restore"}:
            if mode != "hold" or state["running"] or state["test"]:
                errors.append("unexpected write " + cmd)
                return route.abort()
            assert msg == dict(cmd=cmd, rev=state["rev"], confirm=cmd)
            held.append(route)
            return
        if cmd == "edit":
            assert msg["ops"][0] == dict(op="rename", id="brush", name="新画笔")
            state["steps"] = [dict(ops=msg["ops"], names={"brush": "画笔"}, label=msg["label"])]
            nodes[3]["name"] = "新画笔"
            state["rev"] = "rev-2"
            return route.fulfill(json=state)
        if cmd == "native_plan":
            assert set(msg) == {"cmd", "rev"} and msg["rev"] == state["rev"]
            if mode == "badPlan":
                return route.fulfill(json={"targets": [], "count": 1})
            if mode == "blocked":
                return route.fulfill(status=409, json={"error": "CSP 窗口不可用"})
            if mode == "cancelDuringPlan":
                page.keyboard.press("Escape")
            return route.fulfill(json=dict(token="session-token", count=2,
                instructions="先定位目标，再定位笔刷。", targets=[
                    dict(key="g", kind="group", label="目标 <b>分组</b>"),
                    dict(key="b", kind="row", label="画笔 / 甲 & 乙" * 5)]))
        if cmd == "native_apply":
            assert msg == dict(cmd="native_apply", token="session-token",
                               rev=state["rev"], confirm="native_apply")
            if mode == "refuse":
                return route.fulfill(status=409, json={"error": "操作计划已过期"})
            if mode == "incomplete":
                return route.fulfill(json=state)
            if mode == "interrupted":
                return route.fulfill(json=dict(state, nativeResult=dict(
                    complete=False, verified=1, total=2, backup="mock/before.todb",
                    message="焦点已改变，已停止")))
            state.update(steps=[], rev="rev-3")
            return route.fulfill(json=dict(state, notice="完成", nativeResult=dict(
                complete=True, verified=2, total=2, message="已核对", backup="mock/before.todb")))
        errors.append("unexpected command " + cmd)
        return route.fulfill(status=409, json={"error": "禁止调用"})

    page.route("**/*", reply)

    def count(cmd):
        return sum(req["cmd"] == cmd for req in requests)

    def act(name):
        return page.locator('#dialog [data-act="' + name + '"]')

    def dismiss():
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()

    def review():
        page.keyboard.press("Control+s")
        expect(page.locator("#title")).to_have_text("草稿与备份")
        expect(act("restore")).to_be_disabled()

    def check_buttons():
        assert page.locator("button").evaluate_all(
            """buttons=>buttons.every(b=>!b.textContent.trim()&&b.getAttribute("aria-label")
                  &&b.dataset.tip&&b.querySelector('svg,img'))""")

    def preview():
        review()
        act("native").click()
        expect(page.locator("#nativeAck")).to_be_visible()
        expect(act("ok")).to_be_disabled()
        expect(page.locator(".nativeTargets li")).to_have_count(2)
        expect(page.locator(".nativeTargets b")).to_have_count(0)
        expect(page.locator(".nativeTargets")).to_contain_text("<b>分组</b>")
        expect(page.locator("#content")).to_contain_text("Esc")
        expect(page.locator("#content")).to_contain_text("F8")
        expect(page.locator("#content")).to_contain_text("备份")
        assert page.locator("dialog").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        check_buttons()

    page.goto(ORIGIN)
    expect(page.locator("#rbrush")).to_be_visible()
    review()
    expect(act("native")).to_be_disabled()
    dismiss()
    page.locator("#rbrush").click()
    page.keyboard.press("F2")
    page.fill("#newName", "新画笔")
    act("ok").click()
    expect(page.locator("#pending")).to_have_text("1 步草稿已保存")
    assert count("edit") == 1 and count("native_apply") == count("native_plan") == 0

    preview()
    page.keyboard.press("Enter")
    assert count("native_apply") == 0
    dismiss()
    mode = "cancelDuringPlan"
    review()
    act("native").click()
    expect(page.locator("body.busy")).to_have_count(0)
    expect(page.locator("dialog")).not_to_be_visible()
    assert count("native_apply") == 0
    for mode in ("badPlan", "blocked"):
        review()
        act("native").click()
        expect(page.locator("#title")).to_have_text("暂时无法实时应用")
        expect(act("ok")).to_have_count(0)
        dismiss()
    assert not count("native_apply")
    mode = "ok"
    page.set_viewport_size(dict(width=400, height=670))
    preview()
    page.locator("#nativeAck").check()
    act("review").click()
    assert not count("native_apply")
    dismiss()
    page.set_viewport_size(dict(width=1220, height=730))
    for mode in ("refuse", "incomplete", "interrupted", "ok"):
        preview()
        before = count("native_apply")
        page.locator("#nativeAck").check()
        expect(act("ok")).to_be_enabled()
        act("ok").evaluate("el=>{el.click();el.click()}")
        expect(page.locator("body.busy")).to_have_count(0)
        assert count("native_apply") == before+1
        expect(act("ok")).to_have_count(0)
        if mode in {"refuse", "incomplete"}:
            expect(page.locator("#title")).to_have_text("执行结果待核对")
        else:
            expect(page.locator("#filename")).to_have_text("mock/before.todb")
            expect(page.locator("#title")).to_have_text(
                "已停止，请核对 CSP" if mode == "interrupted" else "CSP 已完成并核验")
        check_buttons()
        dismiss()
    expect(page.locator("#pending")).to_have_text("无待应用变更")
    assert count("native_apply") == 4
    for case in (dict(running=False), dict(running=True, conflict=True),
                 dict(running=True, test=True, conflict=False)):
        state.update(case)
        state["steps"] = [dict(label="改名", ops=[dict(op="rename", id="brush", name="测试")])]
        page.reload()
        expect(page.locator("#rbrush")).to_be_visible()
        review()
        if state["test"]:
            expect(act("native")).to_be_disabled()
        else:
            expect(act("native")).to_have_count(0)
        dismiss()
    assert not errors, errors
    assert all(not count(cmd) for cmd in ["commit", "restore", "native_status"])
    print("PASS draft-only edits, plan cancellation, unsafe/stale plans, escaped labels, "
          "explicit one-use confirmation, interruption, missing receipt, full receipt, "
          "replay prevention, narrow dialog, conflict/offline/test locks, icon-only buttons")

    # Only synthetic intercepted HTTP. Keep each write pending until the
    # progress UI and the duplicate/close guards have actually been exercised.
    mode = "hold"
    for cmd in ("commit", "restore"):
        for outcome in ("reject", "disconnect", "invalid", "success"):
            state.update(running=False, test=False, conflict=False, restore="before",
                         steps=[dict(label="改名", ops=[dict(op="rename",id="brush",name="测试")])]
                               if cmd == "commit" else [])
            page.reload()
            expect(page.locator("#rbrush")).to_be_visible()
            page.keyboard.press("Control+s")
            expect(act(cmd)).to_be_enabled()
            act(cmd).click()
            before = count(cmd)
            act("ok").evaluate("el=>{el.click();el.click()}")
            expect(page.locator(".writeProgress")).to_be_visible()
            expect(page.locator("#content")).to_contain_text("备份与核对")
            expect(page.locator("#content")).to_contain_text("请勿重复提交")
            expect(page.locator("#dialog button")).to_have_count(0)
            for key in ("Escape", "Enter", "Control+s"):
                page.keyboard.press(key)
            expect(page.locator("dialog")).to_be_visible()
            expect(page.locator("body.busy")).to_have_count(1)
            if outcome == "reject":
                expect(page.locator("#writeTime")).not_to_have_text("0 秒")
            assert len(held) == 1 and count(cmd) == before + 1
            req = held.pop()
            if outcome == "reject":
                req.fulfill(status=409, json={"error":"无法创建 <临时文件>，请核对权限"})
            elif outcome == "disconnect":
                req.abort()
            elif outcome == "invalid":
                req.fulfill(json=state)
            else:
                state.update(steps=[],rev=state["rev"]+"-done")
                req.fulfill(json=dict(state,result="mock/backup.todb"))
            expect(page.locator("body.busy")).to_have_count(0)
            expect(page.locator(".writeProgress")).to_have_count(0)
            expect(act("ok")).to_have_count(0)
            if outcome == "success":
                expect(page.locator("#title")).to_have_text(
                    "工具库已写入" if cmd == "commit" else "工具库已恢复")
                expect(page.locator("#filename")).to_have_text("mock/backup.todb")
            else:
                expect(page.locator("#title")).to_contain_text("结果待核对")
                expect(page.locator("#content")).to_contain_text("重复提交")
                expect(page.locator("#problem")).to_have_text({
                    "reject":"无法创建 <临时文件>，请核对权限",
                    "disconnect":"与本地服务的连接已中断",
                    "invalid":"未收到完整的操作结果"}[outcome])
            check_buttons()
            dismiss()
            assert count(cmd) == before + 1
    assert not errors and not held, (errors, held)
    print("PASS offline commit/restore pending states, elapsed time, Escape and duplicate guards, "
          "server error, disconnect, incomplete response, success and close")

    restriction="当前运行权限不足。请从资源管理器将便携包全部解压到「文档」下的新文件夹，再打开其中的管理器。"
    draft=[dict(label="改名",ops=[dict(op="rename",id="brush",name="测试")])]
    for cmd in ("commit", "restore", "native"):
        state.update(writeBlock=restriction, running=cmd=="native", test=False, conflict=False,
                     restore="before",steps=[] if cmd=="restore" else draft)
        mode="blockedExport"
        page.reload()
        expect(page.locator("#rbrush")).to_be_visible()
        expect(page.locator("#sync")).to_contain_text("写入受限")
        assert restriction in page.locator("#sync").get_attribute("data-tip")
        page.keyboard.press("Control+s")
        expect(page.locator(".writeLimit")).to_have_text(restriction)
        expect(act(cmd)).to_be_disabled()
        expect(act("export")).to_be_enabled()
        check_buttons()
        act("export").click()
        expect(page.locator("#filename")).to_have_text("mock/copy.todb")
        dismiss()
        state["writeBlock"]=""
        page.evaluate("poll()")
        expect(page.locator("#sync")).not_to_contain_text("写入受限")
        for trigger in ("submit","poll"):
            mode="ok"
            page.keyboard.press("Control+s")
            expect(act(cmd)).to_be_enabled()
            act(cmd).click()
            if cmd=="native":
                page.locator("#nativeAck").check()
            expect(act("ok")).to_be_enabled()
            before = [count(x) for x in ("commit","restore","native_apply")]
            state["writeBlock"]=restriction
            if trigger=="poll":
                page.evaluate("poll()")
            else:
                act("ok").click()
            expect(page.locator("#title")).to_have_text("草稿与备份")
            expect(page.locator(".writeLimit")).to_have_text(restriction)
            expect(act(cmd)).to_be_disabled()
            expect(act("ok")).to_have_count(0)
            expect(act("export")).to_be_enabled()
            assert before==[count(x) for x in ("commit","restore","native_apply")]
            state["writeBlock"]=""
            page.evaluate("poll()")
            expect(act(cmd)).to_be_enabled()
            dismiss()
    assert not errors and not held, (errors, held)
    print("PASS write restrictions at load, short poll and last-mile confirmation, export retained")


def main():
    qa = ROOT / ".qa"
    if qa.is_symlink() or qa.is_junction() or qa.resolve().parent != ROOT:
        raise RuntimeError("Refusing redirected test workspace")
    qa.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=qa, prefix="native-ui-") as temp:
        os.environ.update(TMP=temp, TEMP=temp, TMPDIR=temp)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True,
                                         args=["--disable-background-networking", "--no-first-run"])
            try:
                run(browser.new_page(viewport={"width": 1220, "height": 730}))
            finally:
                browser.close()


if __name__ == "__main__":
    main()
