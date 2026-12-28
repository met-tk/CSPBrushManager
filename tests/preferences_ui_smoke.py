"""Run with system Python and Playwright. The HTTP service uses only synthetic brushes."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from pad_color_smoke import sandbox


def check(page, url):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script("""(() => {
        window.frameMessages = [];
        window.chrome.webview = {
            postMessage(msg) { window.frameMessages.push(msg) },
            addEventListener() {}
        };
    })()""")
    page.set_default_timeout(8000)
    creator_clicks = []

    def capture_profile(route):
        if route.request.post_data_json.get('cmd') == 'settings_creator':
            creator_clicks.append(route.request.post_data_json)
            route.fulfill(json={})
        else:
            route.continue_()

    page.route(url+'api', capture_profile)
    page.goto(url, wait_until='networkidle')
    page.locator('.brand b').click()
    panel = page.locator('#preferencesPanel')
    expect(panel).to_be_visible()
    version = (Path(__file__).resolve().parents[1] / 'VERSION').read_text().strip()
    expect(page.locator('#prefVersion')).to_have_text('v' + version)
    expect(page.locator('#updates small')).to_have_text('v' + version)
    expect(page.locator('#close button[data-act=pref-updates]')).to_have_attribute('data-tip', '检查更新')
    assert page.locator('#dialog button').evaluate_all(
        'els=>els.every(b=>!b.innerText.trim() && b.hasAttribute("aria-label") && b.hasAttribute("data-tip"))')
    root = page.locator('html')
    dialog = page.locator('#dialog')

    credit = dialog.get_by_role('link', name='AI-driven by Taketo', exact=True)
    expect(credit).to_have_attribute('href', 'https://space.bilibili.com/24340298')
    assert not creator_clicks
    for key in ('click', 'Enter'):
        with page.expect_response(lambda res: res.url == url+'api' and
                                  res.request.post_data_json.get('cmd') == 'settings_creator'):
            if key == 'click':
                credit.click()
            else:
                credit.focus()
                credit.press(key)
        expect(dialog).to_be_visible()
        assert page.url == url
    assert len(creator_clicks) == 2 and all('url' not in body for body in creator_clicks)

    def check_frame(scheme, panel):
        msg, bg, line = page.evaluate("""() => {
            const style = getComputedStyle(document.documentElement);
            const token = name => style.getPropertyValue('--' + name).trim();
            return [window.frameMessages.filter(m=>m.startsWith('win:theme:')).at(-1),
                    token('base'), token(style.colorScheme === 'light' ? 'line' : 'subtle')];
        }""")
        assert msg == f'win:theme:{scheme}:{panel}:{bg}:{line}', msg

    check_frame('dark', '#2b2c30')
    expect(page.locator('.prefPalette button')).to_have_count(8)
    for choice, background in [('paper', '#f8f7f3'), ('mist', '#f1f5f7'),
                               ('sage', '#f1f5f0'), ('rose', '#f8f3f2')]:
        page.locator(f'[data-choice={choice}]').click()
        check_frame('light', background)
        palette = page.evaluate("""() => {
            const css = getComputedStyle(document.documentElement);
            return Object.fromEntries(['ink','dim','blue','panel','base','select'].map(k =>
                [k, css.getPropertyValue('--'+k).trim()]));
        }""")

        def luminance(key):
            value = palette[key].lstrip('#')
            rgb = [int(value[i:i+2], 16)/255 for i in (0, 2, 4)]
            linear = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
            return sum(a*b for a, b in zip(linear, (.2126, .7152, .0722)))

        for fg in ('ink', 'dim', 'blue'):
            for bg in ('panel', 'base', 'select'):
                assert (luminance(bg)+.05)/(luminance(fg)+.05) >= 4.5, (choice, fg, bg)

    page.locator('[data-choice=forest]').click()
    expect(root).to_have_attribute('data-theme', 'forest')
    check_frame('dark', '#22332c')
    page.keyboard.press('Escape')
    expect(root).to_have_attribute('data-theme', 'graphite')
    check_frame('dark', '#2b2c30')
    page.keyboard.press('Control+,')
    page.locator('[data-choice=paper]').click()
    page.locator('#prefFollow').check()
    page.locator('#pref-database').fill('invalid')
    page.locator('[data-act=pref-save]').click()
    check_frame('light', '#f8f7f3')
    expect(page.locator('#problem')).to_contain_text('完整路径')
    expect(dialog).to_be_visible()
    page.locator('[data-act=pref-auto-database]').click()
    page.locator('[data-act=pref-save]').click()
    expect(dialog).not_to_be_visible()
    page.reload(wait_until='networkidle')
    expect(root).to_have_attribute('data-theme', 'paper')
    check_frame('light', '#f8f7f3')
    expect(page.locator('#folders [data-act=locate]')).to_have_class('on')
    page.set_viewport_size(dict(width=520, height=360))
    page.locator('.brand button').focus()
    page.keyboard.press('Enter')
    expect(page.locator('#prefFollow')).to_be_checked()
    assert panel.evaluate('p=>p.scrollWidth<=p.clientWidth')
    assert dialog.evaluate('d=>d.offsetHeight<=innerHeight && d.offsetWidth<=innerWidth')
    expect(credit).to_be_in_viewport()
    assert credit.bounding_box()['x'] + credit.bounding_box()['width'] < page.locator('[data-act=pref-save]').bounding_box()['x']
    page.locator('[data-choice=system]').click()
    page.emulate_media(color_scheme='dark')
    expect(root).to_have_attribute('data-theme', 'graphite')
    check_frame('dark', '#2b2c30')
    page.emulate_media(color_scheme='light')
    expect(root).to_have_attribute('data-theme', 'paper')
    check_frame('light', '#f8f7f3')
    page.locator('[data-act=pref-save]').click()
    expect(dialog).not_to_be_visible()
    assert not errors, errors
    print('PASS frame colors, light-theme contrast, title, keyboard, cancel, paths, reload, small window and system theme')


if __name__ == '__main__':
    with sandbox() as url, sync_playwright() as driver:
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            check(browser.new_page(viewport=dict(width=1300, height=780)), url)
        finally:
            browser.close()
