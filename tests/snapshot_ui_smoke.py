"""Run with python -B -X utf8 tests/snapshot_ui_smoke.py. All API traffic is mocked."""
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import i18n
ORIGIN = "http://127.0.0.1:38472/"
MIME = {"": "text/html", "app.js": "text/javascript", "app.css": "text/css", "mark.svg": "image/svg+xml"}


def run(page):
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)
    nodes = [dict(id="root", kind="root", name="", parent=None),
             dict(id="p", kind="tool", name="笔", parent="root"),
             dict(id="ink", kind="group", name="墨", parent="p", selected="brush"),
             dict(id="brush", kind="brush", name="画笔", parent="ink")]
    # The live editor is deliberately blocked. Independent backups must still work.
    live = dict(nodes=nodes, current="brush", root="root", running=True, rev="rev",
                steps=[{"label": "草稿"}], redo=0, conflict=True, warnings=[], test=True,
                restore="prior", source="fake", preview="abc", writeBlock="无工具库写权限")
    state = dict(folder="X:\\测试\\" + "长目录" * 22, running=True, job=None, latest=None, history=[])
    old = dict(name="CSP-Brushes-20260123-132456-062832-01020304.zip", size=2086945271)
    restore = dict(name=old["name"], path=state["folder"] + "\\" + old["name"], size=old["size"],
                   brushes=2154, materials=5312, files=62108, missing=0,
                   change=4, add=23, unchanged=62081, warning="将保留无关素材", token="one-use")
    missing = False

    def reply(route):
        request = route.request
        if not request.url.startswith(ORIGIN):
            return route.abort()
        path = request.url[len(ORIGIN):]
        if path in MIME:
            asset = ROOT / "ui" / (path or "index.html")
            return route.fulfill(body=asset.read_bytes(), content_type=MIME[path])
        if path == "i18n-boot.js":
            return route.fulfill(body=i18n.boot_script("zh-CN"), content_type="text/javascript; charset=utf-8")
        if path in i18n.ASSETS:
            asset = i18n.ROOT / path
            return route.fulfill(body=asset.read_bytes(), content_type=i18n.ASSETS[path]) if asset.is_file() else route.fulfill(status=404)
        if path != "api" or request.method != "POST":
            return route.abort()
        message = request.post_data_json
        cmd = message["cmd"]
        requests.append(cmd)
        if cmd == "update_status":
            return route.fulfill(json=dict(phase="idle", current="1.5.0", version="", notes="",
                                           received=0, total=0, error="", auto=False,
                                           canInstall=True, installBlock=""))
        if cmd in ("load", "poll", "refresh"):
            if missing:
                return route.fulfill(status=409, json={"error": "找不到工具库"})
            return route.fulfill(json=live)
        if cmd == "snapshot_start":
            assert message["confirm"] == cmd and not state["running"]
            state["job"] = dict(id="creation", action="create", state="busy", phase="打包素材", percent=23)
            if requests.count(cmd) == 2:  # The server accepted the job, but its reply was lost.
                return route.abort()
        elif cmd == "snapshot_verify":
            assert message["name"] in [item["name"] for item in state["history"]]
            state["job"] = dict(id="verification", action="verify", state="busy", phase="校验", percent=50)
        elif cmd == "snapshot_plan":
            assert message["name"] == old["name"] and "token" not in message and "confirm" not in message
            state["job"] = dict(id="plan" + str(requests.count(cmd)), action="plan", state="busy",
                                phase="检查笔刷配置", percent=52, cancellable=True)
        elif cmd == "snapshot_restore":
            assert message["name"] == old["name"] and message["token"] == restore["token"]
            assert message["confirm"] == cmd
            state["job"] = dict(id="restore", action="restore", state="busy",
                                phase="写入工具库", percent=79, cancellable=False)
            return route.abort()  # A lost reply must not resubmit the restore.
        elif cmd == "snapshot_cancel":
            assert message["job"] == state["job"]["id"]
            state["job"]["state"] = "cancelled"
        elif cmd not in ("snapshot_status", "snapshot_folder"):
            raise AssertionError(message)
        return route.fulfill(json=state)

    def button(action):
        return page.locator(f'[data-act="{action}"]:visible')

    def dismiss():
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()

    def check_layout():
        assert page.locator("button").evaluate_all(
            """buttons=>buttons.every(b=>!b.textContent.trim()&&b.dataset.tip
                &&b.getAttribute("aria-label")&&b.querySelector("svg,img"))""")
        for selector in ("header", "dialog", "#content", "#dialogbuttons"):
            assert page.locator(selector).evaluate("el=>el.scrollWidth<=el.clientWidth+1"), selector

    page.route("**/*", reply)
    page.goto(ORIGIN)
    panel = page.locator("#snapshotPanel")
    progress = page.locator("#snapshotProgress")
    button("snapshot").focus()
    page.keyboard.press("Enter")
    expect(button("snapshot_start")).to_be_disabled()
    expect(button("snapshot_verify")).to_be_disabled()
    expect(panel).to_contain_text("请完全退出 CSP")
    for width in (1220, 925, 610, 400, 320):
        page.set_viewport_size(dict(width=width, height=675))
        check_layout()

    state["running"] = False
    expect(button("snapshot_start")).to_be_enabled()
    button("snapshot_start").evaluate("b=>{b.click();b.click()}")
    expect(progress).to_have_js_property("value", 23)
    check_layout()
    dismiss()
    expect(page.locator('#bar .on[data-act="snapshot"]')).to_be_visible()
    button("snapshot").click()
    expect(progress).to_be_visible()
    button("snapshot_cancel").click()
    expect(panel).to_contain_text("备份已取消")
    assert requests.count("snapshot_start") == 1

    button("snapshot_start").click()
    expect(page.locator("#title")).to_have_text("核对备份状态")
    button("snapshot_reload").click()
    expect(progress).to_be_visible()
    assert requests.count("snapshot_start") == 2
    state["latest"] = dict(name="模拟.zip", size=3458767821)
    state["history"] = [state["latest"], old]
    result = dict(**state["latest"], path=state["folder"] + "\\模拟.zip", brushes=101, materials=120, files=567)
    state["job"].update(state="done", result=dict(result, missing=4))
    expect(panel).to_contain_text("备份内容不完整")
    expect(panel).to_contain_text("缺少 4 项")
    expect(button("snapshot_plan")).to_be_disabled()
    check_layout()

    button("snapshot_verify").click()
    expect(progress).to_have_js_property("value", 50)
    state["job"].update(state="error", error="文件损坏 <b>模拟</b>")
    expect(page.locator("#problem")).to_have_text("文件损坏 <b>模拟</b>")
    with page.expect_response(lambda response: response.request.post_data_json["cmd"] == "snapshot_folder"):
        button("snapshot_folder").click()
    button("snapshot_verify").click()
    expect(progress).to_be_visible()
    state["job"].update(state="done", result=dict(result, missing=0))
    expect(panel).to_contain_text("备份校验通过")
    check_layout()
    dismiss()
    button("snapshot").click()
    expect(button("snapshot_start")).to_be_enabled()
    expect(button("snapshot_plan")).to_be_disabled()
    expect(panel).to_contain_text("草稿与重做记录")
    dismiss()
    live.update(steps=[], redo=1, conflict=False, writeBlock="", rev="redo", running=False)
    page.reload()
    button("snapshot").click()
    expect(button("snapshot_plan")).to_be_disabled()
    expect(panel).to_contain_text("草稿与重做记录")
    dismiss()
    live.update(redo=0, writeBlock="无工具库写权限", rev="no-access")
    page.reload()
    button("snapshot").click()
    expect(button("snapshot_plan")).to_be_disabled()
    expect(panel).to_contain_text("无工具库写权限")
    dismiss()
    live.update(steps=[], redo=0, conflict=False, writeBlock="", rev="clean", running=False)
    page.reload()
    button("snapshot").click()
    history = page.locator("#snapshotHistory")
    expect(history.locator("option")).to_have_count(2)
    history.select_option(index=1)
    expect(history).to_have_attribute("title", old["name"])
    expect(history.locator("option").last).to_contain_text("2026-01-23")
    expect(button("snapshot_plan")).to_be_enabled()
    button("snapshot_plan").click()
    expect(progress).to_have_js_property("value", 52)
    state["job"].update(state="done", result=restore)
    expect(panel).to_contain_text("62,081 个文件")
    expect(panel).to_contain_text(restore["warning"])
    expect(button("snapshot_restore")).to_be_disabled()
    check_layout()
    state["running"] = True
    expect(panel).to_contain_text("请完全退出 CSP")
    expect(button("snapshot_restore")).to_have_count(0)
    state["running"] = False
    expect(button("snapshot_restore")).to_be_disabled()
    button("snapshot_back").click()
    expect(history).to_have_value("1")
    assert "snapshot_restore" not in requests
    button("snapshot_plan").click()
    expect(progress).to_be_visible()
    state["job"].update(state="done", result=restore)
    page.locator("#snapshotAck").check()
    expect(button("snapshot_restore")).to_be_enabled()
    button("snapshot_restore").evaluate("b=>{b.click();b.click()}")
    expect(page.locator("#title")).to_have_text("核对备份状态")
    button("snapshot_reload").click()
    expect(button("snapshot_cancel")).to_be_disabled()
    expect(panel).to_contain_text("无法取消")
    expect(progress).to_have_js_property("value", 79)
    assert requests.count("snapshot_restore") == 1
    state["job"].update(state="done", result=dict(name=old["name"], change=4, add=23,
                                                     rollback=state["folder"] + "\\回退包.zip"))
    expect(panel).to_contain_text("笔刷配置已恢复")
    expect(panel).to_contain_text("回退包.zip")
    check_layout()
    dismiss()
    assert requests.count("snapshot_restore") == 1 and requests.count("refresh") == 1
    # With no readable tool library, the independent recovery entry must remain available.
    missing = True
    state["job"] = None
    page.reload()
    expect(page.locator("#rows")).to_contain_text("找不到工具库")
    button("snapshot").click()
    history.select_option(index=1)
    button("snapshot_plan").click()
    expect(progress).to_be_visible()
    state["job"].update(state="error", error="素材索引有冲突")
    expect(page.locator("#problem")).to_have_text("素材索引有冲突")
    expect(button("snapshot_restore")).to_have_count(0)
    button("snapshot_plan").click()
    expect(progress).to_be_visible()
    state["job"].update(state="done", result=dict(restore, change=0, add=0))
    expect(panel).to_contain_text("无需恢复")
    expect(button("snapshot_restore")).to_have_count(0)
    dismiss()
    assert not errors, errors
    print("PASS snapshot controls, five widths, cancellation, verification, history, restore review, "
          "lost reply, non-cancellable writes, missing library and error handling")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT, prefix=".snapshot-ui-") as profile:
        os.environ.update(TMP=profile, TEMP=profile, TMPDIR=profile)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True,
                                         args=["--disable-background-networking", "--no-first-run"])
            try:
                run(browser.new_page(viewport=dict(width=1220, height=720)))
            finally:
                browser.close()
