"""End-to-end multilingual Playwright smoke test for zh-CN / ja / en / ko localization."""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from pad_color_smoke import sandbox

TITLES = {
    'zh-CN': 'CSP 笔刷管理器',
    'ja': 'CSP ブラシマネージャー',
    'en': 'CSP Brush Manager',
    'ko': 'CSP 브러시 관리자',
}
NATIVE_NAMES = {
    'zh-CN': '简体中文',
    'ja': '日本語',
    'en': 'English',
    'ko': '한국어',
}


def check(page, url):
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.add_init_script("""(() => {
        window.frameMessages = [];
        window.chrome.webview = {
            postMessage(msg) { window.frameMessages.push(msg) },
            addEventListener() {}
        };
    })()""")
    page.set_default_timeout(10000)
    page.goto(url, wait_until='networkidle')

    root = page.locator('html')
    dialog = page.locator('#dialog')
    panel = page.locator('#preferencesPanel')

    expect(root).to_have_attribute('lang', 'zh-CN')
    expect(root).to_have_attribute('data-lang', 'zh-CN')
    expect(page).to_have_title(TITLES['zh-CN'])

    # Open Settings and validate 4 pure-icon language buttons + 8 theme swatches.
    page.keyboard.press('Control+,')
    expect(panel).to_be_visible()
    expect(page.locator('.prefPalette button')).to_have_count(8)
    expect(page.locator('.prefLangs button')).to_have_count(4)
    assert page.locator('#dialog button').evaluate_all(
        'els => els.every(b => !b.innerText.trim() && b.hasAttribute("aria-label") && b.hasAttribute("data-tip"))'
    )
    assert page.locator('.prefLangs button svg text').count() == 0
    for code, native in NATIVE_NAMES.items():
        expect(page.locator(f'.prefLangs button[data-lang-choice="{code}"]')).to_be_visible()
        expect(page.locator('.prefLangs')).to_contain_text(native)

    # Live preview across ja / en / ko preserving unsaved form inputs, then Esc revert.
    page.locator('#pref-database').fill('draft-keep-value')
    for code in ('ja', 'en', 'ko'):
        page.locator(f'.prefLangs button[data-lang-choice="{code}"]').click()
        expect(root).to_have_attribute('lang', code)
        expect(root).to_have_attribute('data-lang', code)
        expect(page).to_have_title(TITLES[code])
        expect(page.locator('.brand b')).to_have_text(TITLES[code])
        expect(page.locator(f'.prefLangs button[data-lang-choice="{code}"]')).to_have_attribute('aria-pressed', 'true')
        expect(page.locator('#pref-database')).to_have_value('draft-keep-value')
        last_title_msg = page.evaluate(
            "() => window.frameMessages.filter(m => m.startsWith('win:title:')).at(-1)"
        )
        assert last_title_msg == f'win:title:{TITLES[code]}', (code, last_title_msg)

    page.keyboard.press('Escape')
    expect(dialog).not_to_be_visible()
    expect(root).to_have_attribute('lang', 'zh-CN')
    expect(page).to_have_title(TITLES['zh-CN'])

    # Preserving unsaved language across Check Updates round-trip.
    page.keyboard.press('Control+,')
    expect(panel).to_be_visible()
    page.locator('.prefLangs button[data-lang-choice="ja"]').click()
    expect(root).to_have_attribute('lang', 'ja')
    page.locator('[data-act=pref-updates]').click()
    expect(page.locator('#updatePanel')).to_be_visible()
    page.locator('[data-act=update_back]').click()
    expect(panel).to_be_visible()
    expect(root).to_have_attribute('lang', 'ja')
    expect(page.locator('.prefLangs button[data-lang-choice="ja"]')).to_have_attribute('aria-pressed', 'true')

    # Switch to English, save, verify persistence across full page reload.
    page.locator('.prefLangs button[data-lang-choice="en"]').click()
    expect(root).to_have_attribute('lang', 'en')
    page.locator('[data-act=pref-save]').click()
    expect(dialog).not_to_be_visible()
    page.reload(wait_until='networkidle')
    expect(root).to_have_attribute('lang', 'en')
    expect(root).to_have_attribute('data-lang', 'en')
    expect(page).to_have_title(TITLES['en'])
    expect(page.locator('.brand b')).to_have_text(TITLES['en'])

    # Backend error localization on invalid path save when lang='en'.
    page.keyboard.press('Control+,')
    expect(panel).to_be_visible()
    page.locator('#pref-database').fill('relative-invalid-path')
    page.locator('[data-act=pref-save]').click()
    expect(dialog).to_be_visible()
    problem = page.locator('#problem').inner_text()
    assert problem and not any('\u4e00' <= ch <= '\u9fff' for ch in problem), problem
    page.locator('[data-act=pref-auto-database]').click()
    page.locator('[data-act=pref-save]').click()
    expect(dialog).not_to_be_visible()

    # Check 520x360 compact viewport non-overflow across all 4 languages.
    page.set_viewport_size(dict(width=520, height=360))
    page.keyboard.press('Control+,')
    expect(panel).to_be_visible()
    for code in ('zh-CN', 'ja', 'en', 'ko'):
        page.locator(f'.prefLangs button[data-lang-choice="{code}"]').click()
        expect(root).to_have_attribute('lang', code)
        assert panel.evaluate('p => p.scrollWidth <= p.clientWidth'), code
        assert dialog.evaluate('d => d.offsetHeight <= innerHeight && d.offsetWidth <= innerWidth'), code
        credit = dialog.get_by_role('link', name='AI-driven by Taketo', exact=True)
        expect(credit).to_be_in_viewport()
        assert credit.bounding_box()['x'] + credit.bounding_box()['width'] < page.locator('[data-act=pref-save]').bounding_box()['x'], code

    # Revert back to saved en on Esc.
    page.keyboard.press('Escape')
    expect(dialog).not_to_be_visible()
    expect(root).to_have_attribute('lang', 'en')
    assert not errors, errors
    print('PASS i18n language selector, live preview, Esc revert, updates round-trip, reload persistence, backend EN error, and 520x360 layout across zh-CN/ja/en/ko')


if __name__ == '__main__':
    with sandbox() as url, sync_playwright() as driver:
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            check(browser.new_page(viewport=dict(width=1300, height=780)), url)
        finally:
            browser.close()
