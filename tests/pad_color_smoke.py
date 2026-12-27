"""Check the normal drawing pad against synthetic CSP brush records.

Run with python -B -X utf8 tests/pad_color_smoke.py (Playwright and Edge).
The server uses the project's portable Python and never opens an installed library.
"""
from __future__ import annotations

import contextlib
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / '.qa'
MAIN = (180, 60, 90)
SHIFTED = (90, 180, 60)
# A +120 degree HSV rotation cycles RGB to BRG. The secondary color
# #1e5082 becomes #821e50. Average the two rotated colors in RGB.
CASES = {
    7: ('Round control', {}, MAIN),
    8: ('Round hue', dict(BrushChangePatternColor=1), SHIFTED),
    9: ('Water control', dict(BrushUseWaterColor2=1), MAIN),
    10: ('Water hue', dict(BrushUseWaterColor2=1, BrushChangePatternColor=1), SHIFTED),
    11: ('Two colors', dict(BrushChangePatternColor=1, BrushChangeColorTarget=0, BrushSubColor=50), (110, 105, 70)),
    12: ('Main only', dict(BrushChangePatternColor=1, BrushChangeColorTarget=1, BrushSubColor=50), (60, 130, 95)),
    13: ('Sub only', dict(BrushChangePatternColor=1, BrushChangeColorTarget=2, BrushSubColor=50), (155, 45, 85)),
    14: ('Wide round', dict(BrushChangePatternColor=1, BrushThickness=600), SHIFTED),
    15: ('Wide water', dict(BrushUseWaterColor2=1, BrushChangePatternColor=1, BrushThickness=600), SHIFTED),
    16: ('Large particle', dict(BrushSize=2, BrushUseSpray=1, BrushSprayDensity=1, BrushSpraySize=420,
                                BrushChangePatternColor=1), SHIFTED),
    17: ('Large round', dict(BrushSize=420), MAIN),
    18: ('Dense round', dict(BrushSize=180, BrushUseSpray=1, BrushSprayDensity=100, BrushSpraySize=4), MAIN),
    19: ('Dense water', dict(BrushSize=180, BrushUseSpray=1, BrushSprayDensity=100, BrushSpraySize=4,
                             BrushUseWaterColor2=1), MAIN),
}


def sample():
    from brushworkshop import model
    from brushworkshop.schema import TABLES
    from test_layout import fixture, raw

    # Add leaves to the fixture's last group for additional color and shape tests.
    src = model.blank()
    with contextlib.closing(sqlite3.connect(':memory:')) as db:
        db.deserialize(fixture('UPDATE Node SET NodeCustomIcon=NULL;'))
        for uid in range(13, max(CASES) + 1):
            db.execute('UPDATE Node SET NodeNextUuid=? WHERE NodeVariantID=?', (raw(uid), uid - 1))
            db.execute("""INSERT INTO Node (NodeUuid,NodeIcon,NodeNextUuid,NodeFirstChildUuid,
                          NodeSelectedUuid,NodeVariantID,NodeInitVariantID,NodeLock)
                          VALUES (?,101,?,?,?,?,?,0)""", (raw(uid), raw(0), raw(0), raw(0), uid, uid + 100))
            db.execute('INSERT INTO Variant (VariantID) VALUES (?), (?)', (uid, uid + 100))
        keys = list(src.current)
        for key in keys:
            db.execute(f'ALTER TABLE Variant ADD COLUMN {key} {TABLES["Variant"][key]}')
        update = 'UPDATE Variant SET ' + ','.join(k + '=?' for k in keys) + ' WHERE VariantID IN (?,?)'
        for uid, (name, overrides, _) in CASES.items():
            op = 11 if overrides.get('BrushUseWaterColor2') else 10
            db.execute('UPDATE Node SET NodeName=?,NodeInputOp=?,NodeOutputOp=? WHERE NodeVariantID=?',
                       (name, op, op, uid))
            # Keep the hue amount nonzero even on the controls. Only the switch changes.
            variant = model.compose(src, None, dict(
                values=dict(AntiAlias=0, BrushHueChange=120, BrushMixColor=100, BrushMixAlpha=100,
                            BrushMixColorExtension=0, BrushColorMixingMode=0, **overrides),
                curves={'BrushSizeEffector': dict(enabled=False)},
                inputs={'BrushHueChangeEffector': {'random': dict(enabled=False)}}))
            db.execute(update, [variant[k] for k in keys] + [uid, uid + 100])
        db.commit()
        return db.serialize()


def serve(folder):
    sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
    import library
    import safeio
    import server

    if folder.resolve().parent != QA.resolve() or not folder.name.startswith('pad-color-'):
        raise ValueError('Invalid pad test root')

    def forbidden(*args, **kwargs):
        raise AssertionError('The pad must not install a tool library')

    safeio.install = forbidden
    safeio.running = lambda: False
    library.MATERIAL = folder / 'no-material'
    data = sample()
    source = folder / 'sample.todb'
    with source.open('xb') as stream:
        stream.write(data)
    lib = library.Library(path=source, home=folder / 'data', cache=folder / 'no-preview', catalog=folder / 'no-catalog')
    app = server.start(lib)
    try:
        print(app.url, flush=True)
        sys.stdin.readline()
    finally:
        app.shutdown()
        with lib.lock:
            app.updates.shutdown()
            lib.snapshots.shutdown()
            app.server_close()
        assert source.read_bytes() == data
        assert not lib.dfile.exists()


@contextlib.contextmanager
def sandbox():
    if QA.is_symlink() or QA.is_junction():
        raise RuntimeError('Refusing redirected test folder')
    QA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=QA, prefix='pad-color-') as folder:
        cmd = [ROOT / '.runtime/python.exe', '-B', '-X', 'utf8', Path(__file__).resolve(), '--serve', folder]
        with patch.dict(os.environ, TEMP=folder, TMP=folder, TMPDIR=folder), subprocess.Popen(
                cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding='utf-8') as proc:
            try:
                url = proc.stdout.readline().strip()
                assert url.startswith('http://127.0.0.1:')
                yield url
            finally:
                proc.communicate('stop\n', timeout=20)
                assert proc.returncode == 0


def check(page, url):
    from playwright.sync_api import expect
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.set_default_timeout(8000)
    page.goto(url, wait_until='networkidle')
    canvas = page.locator('#paintCanvas')
    size = page.locator('#paintSize')

    def button(action):
        return page.locator(f'[data-act="paint{action}"]:visible').first

    def foreground(value):
        button('Swatch').click()
        page.locator('#paintHex').fill(value)
        page.keyboard.press('Escape')
        expect(page.locator('#paintColor')).to_have_value(value.lower())

    def tap():
        box = canvas.bounding_box()
        page.mouse.click(box['x'] + box['width']/2, box['y'] + box['height']/2)
        expect(button('Undo')).to_be_enabled()
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")

    def undo():
        button('Undo').click()
        expect(button('Undo')).to_be_disabled()

    def dense_spray(label, expected):
        # A 4px particle covers about 13 opaque pixels. Leave room for overlaps
        # and rasterization, but reject the old 12/24-particle caps on each tap.
        tap()
        count = canvas.evaluate("""(c,[r,g,b]) => {
            const p=c.getContext('2d').getImageData(0,0,c.width,c.height).data
            let count=0
            for(let i=0;i<p.length;i+=4) if(p[i+3]===255 && p[i]===r && p[i+1]===g && p[i+2]===b) ++count
            return count
        }""", expected)
        print(label, 'opaque pixels', count)
        if count < 750:
            errors.append(f'{label}: expected 100 particles, only {count} opaque pixels')
        undo()

    def stamp(label, expected, diameter, ink_width=None):
        if ink_width is None:
            ink_width = diameter
        tap()
        pixel, width = canvas.evaluate("""c => {
            const x=c.width>>1,y=c.height>>1
            const row=c.getContext('2d').getImageData(0,y,c.width,1).data
            let width=0
            for(let i=3;i<row.length;i+=4) if(row[i]>=128) ++width
            return [Array.from(row.slice(4*x,4*x+4)),width]
        }""")
        actual = float(size.input_value())
        print(label, 'center RGBA', pixel, 'width', width, 'slider', actual)
        if tuple(pixel[:3]) != expected or pixel[3] < 250:
            errors.append(f'{label}: expected opaque {expected}, got {pixel}')
        if abs(width - ink_width) > 2 or actual != diameter:
            errors.append(f'{label}: expected width {ink_width}px with slider {diameter}, got {width}px with slider {actual}')
        undo()

    button('').click()
    expect(canvas).to_be_visible()
    expect(page.locator('#paintPanel.workshop')).to_have_count(0)
    foreground('#1e5082')
    canvas.focus()
    page.keyboard.press('x')
    expect(page.locator('#paintColor')).not_to_have_value('#1e5082')
    foreground('#B43C5A')
    for uid, (name, overrides, expected) in CASES.items():
        page.fill('#query', name)
        page.locator(f'#r{uid:032x}').click(position=dict(x=45, y=15))
        expect(page.locator('#paintName')).to_have_text(name)
        expect(canvas).not_to_have_attribute('aria-busy', 'true')
        expect(button('Mix')).to_have_attribute('aria-pressed', 'true' if overrides.get('BrushUseWaterColor2') else 'false')
        if overrides.get('BrushSprayDensity') == 100:
            dense_spray(name, expected)
            continue
        diameter = overrides.get('BrushSize', 32)
        ink_width = overrides.get('BrushSpraySize', diameter) * overrides.get('BrushThickness', 100) / 100
        if ink_width > 300:
            button('Expand').click()
        stamp(name, expected, diameter, ink_width)
        if diameter > 300:
            size.fill('40')
            size.dispatch_event('input')
            stamp('Manual size', expected, 40)
            button('Reset').click()
            expect(button('Reset')).to_be_disabled()
            stamp('Reset size', expected, diameter)
        if ink_width > 300:
            button('Expand').click()
    assert not errors, '\n'.join(errors)
    print('PASS normal pad colors, watercolor, all three color targets, tip thickness, spray and large brush reset')


def main():
    from playwright.sync_api import sync_playwright
    with sandbox() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            check(browser.new_page(viewport=dict(width=1460, height=960), device_scale_factor=1), url)
        finally:
            browser.close()


if __name__ == '__main__':
    if '--serve' in sys.argv:
        serve(Path(sys.argv[2]))
    else:
        main()
