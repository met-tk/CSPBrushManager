"""Run with system Python and Playwright. The HTTP service uses only synthetic brushes."""
from playwright.sync_api import sync_playwright, expect
from pad_color_smoke import sandbox


def check(page, url):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    page.goto(url, wait_until='networkidle')
    page.locator('.brand b').click()
    panel = page.locator('#preferencesPanel')
    expect(panel).to_be_visible()
    assert panel.locator('button').evaluate_all(
        'els=>els.every(b=>!b.innerText.trim() && b.hasAttribute("aria-label") && b.hasAttribute("data-tip"))')
    root = page.locator('html')
    dialog = page.locator('#dialog')
    page.locator('[data-choice=forest]').click()
    expect(root).to_have_attribute('data-theme', 'forest')
    page.keyboard.press('Escape')
    expect(root).to_have_attribute('data-theme', 'graphite')
    page.keyboard.press('Control+,')
    page.locator('[data-choice=paper]').click()
    page.locator('#prefFollow').check()
    page.locator('#pref-database').fill('invalid')
    page.locator('[data-act=pref-save]').click()
    expect(page.locator('#problem')).to_contain_text('完整路径')
    expect(dialog).to_be_visible()
    page.locator('[data-act=pref-auto-database]').click()
    page.locator('[data-act=pref-save]').click()
    expect(dialog).not_to_be_visible()
    page.reload(wait_until='networkidle')
    expect(root).to_have_attribute('data-theme', 'paper')
    expect(page.locator('#folders [data-act=locate]')).to_have_class('on')
    page.set_viewport_size(dict(width=520, height=360))
    page.locator('.brand button').focus()
    page.keyboard.press('Enter')
    expect(page.locator('#prefFollow')).to_be_checked()
    assert panel.evaluate('p=>p.scrollWidth<=p.clientWidth')
    assert dialog.evaluate('d=>d.offsetHeight<=innerHeight && d.offsetWidth<=innerWidth')
    page.locator('[data-choice=system]').click()
    page.emulate_media(color_scheme='dark')
    expect(root).to_have_attribute('data-theme', 'graphite')
    page.emulate_media(color_scheme='light')
    expect(root).to_have_attribute('data-theme', 'paper')
    page.locator('[data-act=pref-save]').click()
    expect(dialog).not_to_be_visible()
    assert not errors, errors
    print('PASS settings: title, keyboard, cancel, invalid path, persistence, small viewport and system theme')


if __name__ == '__main__':
    with sandbox() as url, sync_playwright() as driver:
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            check(browser.new_page(viewport=dict(width=1300, height=780)), url)
        finally:
            browser.close()
