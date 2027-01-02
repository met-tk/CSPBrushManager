"""Exercise the updater in headless Edge with all requests intercepted locally.

Run with python -B -X utf8 tests/update_ui_smoke.py. No real server, CSP library,
network download, installation or restart is involved.
"""
import os
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import i18n
ORIGIN = "http://127.0.0.1:38473/"
MIME = {"": "text/html", "app.js": "text/javascript", "app.css": "text/css", "mark.svg": "image/svg+xml"}


def run(page):
    errors, commands = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(7000)
    nodes = [dict(id="root", kind="root", name="", parent=None, selected="pen"),
             dict(id="pen", kind="tool", name="笔", parent="root", selected="ink"),
             dict(id="ink", kind="group", name="墨", parent="pen", selected="brush"),
             dict(id="brush", kind="brush", name="画笔", parent="ink", icon=101)]
    live = dict(nodes=nodes, current="brush", root="root", running=False, rev="rev",
                steps=[], redo=0, conflict=False, warnings=[], test=True, restore=None, preview="mock")
    missing = True
    state = dict(phase="idle", current="1.5.0", version="", notes="", received=0, total=0,
                 error="", auto=True, canInstall=True, installBlock="", channel="installed", mirrors=False)
    notes = '改进笔触预览 <b id="unsafe">测试</b> & <img src="wrong" onerror="window.unsafe=true">'
    release = dict(version="1.6.0", notes=notes, total=16 * 1024 * 1024)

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
        if path != "api" or request.method != "POST":
            errors.append("Unexpected request " + path)
            return route.abort()
        msg = request.post_data_json
        cmd = msg["cmd"]
        commands.append(cmd)
        if cmd in ("load", "poll", "refresh"):
            if missing:
                return route.fulfill(status=409, json={"error": "找不到工具库"})
            if cmd == "poll":
                return route.fulfill(json=dict(rev=live["rev"], running=False))
            return route.fulfill(json=live)
        if cmd == "settings":
            return route.fulfill(json=dict(current=state["current"], theme="graphite", follow=False,
                database="", program="", source="", token="draft", creatorUrl="#", warning="",
                detected=dict(database="", program=""), found=dict(database=False, program=False)))
        if cmd == "update_check":
            assert state["phase"] in ("idle", "error", "current", "available")
            state.update(phase="checking", version="", notes="", total=0, received=0, error="")
        elif cmd == "update_auto":
            assert type(msg.get("enabled")) is bool
            state["auto"] = msg["enabled"]
        elif cmd == "update_mirrors":
            assert type(msg.get("enabled")) is bool
            state.update(mirrors=msg["enabled"], phase="idle")
        elif cmd == "update_download":
            assert state["phase"] in ("available", "error") and state["canInstall"]
            assert msg.get("version") == release["version"]
            state.update(phase="downloading", received=state["total"] // 4, error="")
        elif cmd == "update_cancel":
            assert state["phase"] == "downloading"
            state.update(phase="available", received=0)
        elif cmd == "update_install":
            assert state["phase"] == "ready" and state["canInstall"]
            assert msg.get("version") == release["version"]
            state.update(phase="installing")
        elif cmd != "update_status":
            errors.append("Unexpected command " + cmd)
            return route.fulfill(status=409, json={"error": "不允许此操作"})
        return route.fulfill(json=state)

    def button(action):
        return page.locator(f'[data-act="{action}"]:visible')

    def response_for(cmd):
        return page.expect_response(lambda r: r.url == ORIGIN + "api" and r.request.method == "POST"
                                    and r.request.post_data_json["cmd"] == cmd)

    def invoke(cmd):
        with response_for(cmd):
            button(cmd).click()

    def check_controls():
        assert page.locator("#dialog button:visible").evaluate_all(
            """buttons => buttons.length > 0 && buttons.every(b => !b.textContent.trim()
            && b.getAttribute('aria-label') && b.dataset.tip && b.querySelector('svg,img'))""")
        for selector in ("#dialog", "#content", "#updatePanel", "#dialogbuttons"):
            assert page.locator(selector).evaluate("el => el.scrollWidth <= el.clientWidth + 1"), selector

    def open_panel():
        button("updates").focus()
        page.keyboard.press("Enter")
        expect(panel).to_be_visible()
        expect(panel).to_contain_text(state["current"])

    def dismiss():
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()

    # Keep simulated worker states stable until the matching UI has been rendered.
    # Status requests may also be issued in the background while no dialog is open.
    page.route("**/*", reply)
    page.goto(ORIGIN)
    panel = page.locator("#updatePanel")
    auto = page.locator("#autoUpdate")
    progress = panel.locator("progress")
    expect(page.locator("#rows")).to_contain_text("找不到工具库")
    # The settings shortcut must work even if the library is missing. Opening it is offline.
    page.keyboard.press("Control+,")
    expect(page.locator("#prefVersion")).to_have_text("v" + state["current"])
    shortcut = button("pref-updates")
    expect(shortcut).to_have_accessible_name("检查更新")
    assert "update_check" not in commands
    button("pref-theme-mist").click()
    page.locator("#prefFollow").check()
    page.locator("#pref-database").fill("unsaved.todb")
    with response_for("update_check"):
        shortcut.press("Enter")
    expect(panel).to_contain_text("正在检查更新")
    check_controls()
    page.keyboard.press("Escape")
    expect(shortcut).to_be_focused()
    expect(page.locator("#pref-database")).to_have_value("unsaved.todb")
    expect(page.locator("#prefFollow")).to_be_checked()
    expect(page.locator("html")).to_have_attribute("data-theme", "mist")
    with response_for("update_status"):
        shortcut.click()
    expect(panel).to_contain_text("正在检查更新")
    assert commands.count("update_check") == 1
    state.update(phase="current")
    expect(panel).to_contain_text("已是最新版本")
    button("update_back").click()
    expect(shortcut).to_be_focused()
    page.locator("#pref-database").fill("")
    expect(page.locator("#status-database")).to_have_text("未找到")
    dismiss()
    expect(page.locator("html")).to_have_attribute("data-theme", "graphite")
    assert "settings_save" not in commands and "update_download" not in commands
    commands.clear()

    open_panel()
    expect(auto).to_be_checked()
    expect(panel).to_contain_text("安装版")
    mirrors = page.locator("#mirrorUpdate")
    expect(mirrors).not_to_be_checked()
    with response_for("update_mirrors"):
        mirrors.check()
    expect(mirrors).to_be_checked()
    with response_for("update_auto"):
        auto.uncheck()
    expect(auto).not_to_be_checked()
    assert not state["auto"] and "update_check" not in commands
    invoke("update_check")
    expect(button("update_cancel")).to_be_enabled()
    state.update(phase="current")
    expect(panel).to_contain_text("已是最新版本")
    expect(button("update_check")).to_be_enabled()
    expect(auto).not_to_be_checked()
    dismiss()

    missing = False
    page.reload()
    expect(page.locator("#rbrush")).to_be_visible()
    open_panel()
    expect(auto).not_to_be_checked()
    assert commands.count("update_check") == 1
    invoke("update_check")
    expect(button("update_cancel")).to_be_enabled()
    state.update(phase="available", source="mirrors", **release)
    expect(button("update_download")).to_be_enabled()
    expect(panel).to_contain_text(release["version"])
    expect(panel).to_contain_text(notes)
    expect(panel).to_contain_text("第三方镜像交叉校验")
    expect(panel.locator("#unsafe, img[src=wrong]")).to_have_count(0)
    assert not page.evaluate("window.unsafe === true")
    for width in (1220, 400, 320):
        page.set_viewport_size(dict(width=width, height=675))
        check_controls()
    assert not commands.count("update_download") and not commands.count("update_install")
    invoke("update_download")
    expect(progress).to_be_visible()
    expect(progress).to_have_js_property("position", 0.25)
    state.update(received=state["total"] // 2)
    expect(progress).to_have_js_property("position", 0.5)
    expect(mirrors).to_be_disabled()
    invoke("update_cancel")
    expect(button("update_download")).to_be_enabled()
    expect(progress).not_to_be_visible()
    assert commands.count("update_cancel") == 1 and commands.count("update_download") == 1

    invoke("update_download")
    expect(progress).to_be_visible()
    state.update(phase="error", received=0, error="更新包校验失败 <b>请重试</b>")
    expect(page.locator("dialog")).to_contain_text(state["error"])
    expect(page.locator('[data-act="update_install"]:enabled')).to_have_count(0)
    assert "update_install" not in commands
    dismiss()

    # Source checkouts can see the release but must not offer an in-place upgrade.
    state.update(phase="available", error="", canInstall=False, installBlock="开发目录请通过 Git 更新")
    page.reload()
    open_panel()
    expect(page.locator("dialog")).to_contain_text(state["installBlock"])
    expect(page.locator('[data-act="update_download"]:enabled')).to_have_count(0)
    dismiss()

    state.update(canInstall=True, installBlock="")
    page.reload()
    open_panel()
    invoke("update_download")
    expect(progress).to_be_visible()
    state.update(phase="ready", received=state["total"])
    expect(button("update_install")).to_be_enabled()
    dismiss()
    page.keyboard.press("Control+,")
    with response_for("update_status"):
        shortcut.click()
    expect(button("update_install")).to_be_enabled()
    expect(page.locator("#prefVersion")).to_have_count(0)
    check_controls()
    assert "update_install" not in commands
    invoke("update_install")
    expect(panel).to_contain_text("正在重启")
    expect(page.locator('[data-act="update_install"]:enabled')).to_have_count(0)
    assert commands.count("update_install") == 1 and commands.count("update_download") == 3
    assert not errors, errors
    print("PASS settings draft and footer updates without a library, manual checks, persisted preference, escaped release notes, "
          "narrow layout, progress, cancellation, validation failure, source lock and explicit restart")


if __name__ == "__main__":
    qa = ROOT / ".qa"
    if qa.is_symlink() or qa.is_junction() or qa.resolve().parent != ROOT:
        raise RuntimeError("Refusing redirected test workspace")
    qa.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=qa, prefix="update-ui-") as profile:
        os.environ.update(TMP=profile, TEMP=profile, TMPDIR=profile)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True,
                                         args=["--disable-background-networking", "--no-first-run"])
            try:
                run(browser.new_page(viewport=dict(width=1220, height=720), service_workers="block"))
            finally:
                browser.close()
