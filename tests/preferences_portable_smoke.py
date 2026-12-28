"""Exercise saved paths and startup recovery using the built ZIP and two synthetic profiles."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / '.qa'


def check(page, url, step, default, custom):
    page.set_default_timeout(12000)
    page.goto(url, wait_until='networkidle')
    if step == 0:
        expect(page.locator('.waiting').first).to_contain_text('找不到工具库')
        page.locator('.brand b').click()
        page.locator('[data-choice=forest]').click()
        page.locator('#pref-database').fill(str(custom.parents[2]))
    else:
        expect(page.locator('html')).to_have_attribute('data-theme', 'forest')
        expect(page.locator('#rows .row').first).to_be_visible()
        page.keyboard.press('Control+,')
        expect(page.locator('#pref-database')).to_have_value(str(custom) if step == 1 else '')
        expect(page.locator('#pref-database')).to_have_attribute('placeholder', str(default))
        page.locator('[data-act=pref-auto-database]').click()
    expect(page.locator('#prefVersion')).to_have_text('v' + (ROOT / 'VERSION').read_text().strip())
    expect(page.locator('#updates small')).to_have_text(page.locator('#prefVersion').inner_text())
    expect(page.locator('[data-act=pref-updates]')).to_be_enabled()
    expect(page.get_by_role('link', name='AI-driven by Taketo', exact=True)).to_have_attribute(
        'href', 'https://space.bilibili.com/24340298')
    page.locator('[data-act=pref-save]').click()
    expect(page.locator('#dialog')).not_to_be_visible()
    expect(page.locator('#rows .row').first).to_be_visible()
    page.keyboard.press('Control+s')
    expect(page.locator('#dialog .file')).to_have_text(str(custom if step == 0 else default))
    page.keyboard.press('Escape')


def exercise(folder, browser):
    app = folder / 'CSPBrushManager'
    env = dict(os.environ, APPDATA=str(folder/'Roaming'), LOCALAPPDATA=str(folder/'Local'),
               TEMP=str(folder), TMP=str(folder))
    data = app / 'data'
    data.mkdir()
    relative = 'CLIPStudioPaintVer1_5_0/Tool/EditImageTool.todb'
    default = folder/'Roaming/CELSYSUserData/CELSYS'/relative
    custom = folder/'另一套笔刷/CELSYS'/relative
    blob = subprocess.check_output([ROOT/'.runtime/python.exe', '-B', '-X', 'utf8', '-c',
        "import sys;sys.path.insert(0,'tests');from pad_color_smoke import sample;sys.stdout.buffer.write(sample())"],
        cwd=ROOT)
    for path in (custom, default):
        path.parent.mkdir(parents=True)
        path.write_bytes(blob)
    config = dict(theme='graphite', follow=False, database=str(folder/'missing'/relative), program='')
    (data/'preferences.json').write_text(json.dumps(config), encoding='utf-8')
    errors = []
    for step in range(3):
        with subprocess.Popen([app/'.runtime/python.exe', '-B', '-X', 'utf8', app/'server.py'],
                              env=env, cwd=app, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              encoding='utf8') as proc:
            try:
                url = proc.stdout.readline().strip()
                assert url.startswith('http://127.0.0.1:'), url
                page = browser.new_page(viewport=dict(width=1280, height=770))
                page.on('pageerror', lambda error: errors.append(str(error)))
                check(page, url, step, default, custom)
                page.close()
            finally:
                proc.communicate('\n', timeout=20)
            assert proc.returncode == 0
    assert not errors, errors
    assert all(x.read_bytes() == blob for x in (default, custom))
    print('PASS packaged missing path, recovery, three starts and two unchanged databases')


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    from tools import package_portable as package
    import updater
    QA.mkdir(exist_ok=True)
    package.checked(QA, True)
    archive = package.DIST / package.ZIP_NAME
    feed = json.loads((package.DIST / package.FEED_NAME).read_bytes())
    updater.verify_package(archive, updater.select_release(feed, '0.0.0', 'portable'))
    with tempfile.TemporaryDirectory(dir=QA) as tmp, sync_playwright() as driver:
        with zipfile.ZipFile(archive) as source:
            source.extractall(tmp)
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            exercise(Path(tmp), browser)
        finally:
            browser.close()
