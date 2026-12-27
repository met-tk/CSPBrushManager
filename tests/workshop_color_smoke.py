"""Exercise Color Jitter via the real workshop, renderer and exported tools.

Run with python -B -X utf8 tests/workshop_color_smoke.py (Edge and Playwright).
Only a temporary, empty library and synthetic image materials are used.
"""
from __future__ import annotations

import contextlib
import sqlite3
import struct
import subprocess
from textwrap import dedent

from playwright.sync_api import expect, sync_playwright

from workshop_ui_smoke import ROOT, sandbox


MAIN = (180, 60, 90)
SUB = (20, 160, 220)
SHIFTED = (90, 180, 60)
SHIFTED_SUB = (220, 20, 160)


def make_tips(folder):
    # Exercise the full .sut import and image decoding path. The three bands
    # distinguish a fixed RGB tip from the black/gray/white parts of a mask.
    script = """
        import sys
        from pathlib import Path
        from unittest.mock import patch
        sys.path.insert(0, 'tests')
        from PIL import Image
        import test_workshop
        import stroke
        folder = Path(sys.argv[1])
        for code, colors in [('a', ['#e53629','#573df7','#1ab77a']),
                             ('b', ['#000000','#808080','#ffffff'])]:
            image = Image.new('RGBA', (96, 96))
            for i, color in enumerate(colors):
                image.paste(color, (i*32, 0, i*32+32, 96))
            with patch.object(test_workshop, 'png_data', return_value=stroke.png(image)):
                data = test_workshop.fixture(code, BrushSize=96., BrushFlow=100, BrushRotation=0.)
            (folder / (code + '.sut')).write_bytes(data)
    """
    subprocess.run([ROOT / '.runtime/python.exe', '-B', '-X', 'utf8', '-c', dedent(script), folder],
                   cwd=ROOT, check=True)


def run(page, folder, url):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.set_default_timeout(10000)
    page.goto(url, wait_until='networkidle')
    page.locator('#bar [data-act=workshop]').click()
    page.locator('#ws-BrushSize').wait_for()
    canvas = page.locator('#paintCanvas')
    controls = page.locator('#wsSettings')
    target = page.locator('[data-field=BrushChangeColorTarget]')
    tip = page.locator('[data-field=BrushChangePatternColor]')
    stroke = page.locator('[data-field=BrushChangeStrokeColor]')
    hue = page.locator('#ws-BrushHueChange')
    stroke_hue = page.locator('#ws-BrushStrokeHueChange')
    floor = page.locator('#wsFloor')
    active = page.locator('[data-act=ws-activeFX]')

    def settle():
        for control in (page.locator('#wsBar'), controls, canvas):
            expect(control).not_to_have_attribute('aria-busy', 'true')
        page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
        assert not errors, errors

    def click(action):
        page.locator(f'[data-act="ws-{action}"]').click()
        settle()

    def field(name, value):
        box = page.locator('#ws-Brush' + name)
        box.fill(str(value))
        box.press('Tab')
        settle()
        expect(box).to_have_value(str(value))

    def foreground(rgb):
        hex_color = '#%02x%02x%02x' % rgb
        page.locator('[data-act=paintSwatch]').click()
        page.locator('#paintHex').fill(hex_color)
        page.keyboard.press('Escape')
        expect(page.locator('#paintColor')).to_have_value(hex_color)
        settle()

    def draw(line=False, offsets=(0,)):
        box = canvas.bounding_box()
        x, y = round(box['width']/2), round(box['height']/2)
        if line:
            page.mouse.move(box['x'] + x - 170, box['y'] + y)
            page.mouse.down()
            page.mouse.move(box['x'] + x + 170, box['y'] + y, steps=32)
            page.mouse.up()
        else:
            page.mouse.click(box['x'] + x, box['y'] + y)
        settle()
        samples = canvas.evaluate("""(c,[x,y,offsets])=>{
            const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
            return offsets.map(dx=>Array.from(g.getImageData((x+dx)*c.width/width,y*c.height/height,1,1).data))
        }""", [x, y, offsets])
        page.locator('[data-act=paintUndo]').click()
        expect(page.locator('[data-act=paintUndo]')).to_be_disabled()
        assert min(pixel[3] for pixel in samples) >= 250, samples
        return [tuple(pixel[:3]) for pixel in samples]

    def tap(*expected):
        samples = draw(offsets=(-30, 0, 30) if len(expected) == 3 else (0,))
        for color, ref in zip(samples, expected, strict=True):
            assert max(abs(a-b) for a,b in zip(color, ref)) <= 1, (samples, expected)

    def solid(samples, expected):
        # Several overlapping antialiased stamps can round a channel down.
        assert samples and all(max(abs(a-b) for a,b in zip(rgb, expected)) <= 3
                               for rgb in samples), (expected, list(samples)[:15])

    def palette(selector='#wsStrip'):
        # Only use opaque interiors. Edge antialiasing would inflate the count.
        return page.locator(selector).evaluate("""c=>{
            const p=c.getContext('2d').getImageData(0,0,c.width,c.height).data
            const seen=new Set()
            for(let i=0;i<p.length;i+=4)if(p[i+3]===255)
                seen.add((p[i]<<16)|(p[i+1]<<8)|p[i+2])
            return [...seen].map(n=>[n>>16,n>>8&255,n&255])
        }""")

    def mode(value):
        target.select_option(str(value))
        settle()

    def load(path):
        with page.expect_file_chooser() as choice:
            page.locator('[data-act=ws-import-base]').click()
        choice.value.set_files(path)
        expect(page.locator('#ws-base')).not_to_have_value('round')
        settle()

    settle()
    page.locator('#ws-partner').select_option('round')
    donor = '#wsSources canvas'
    page.wait_for_function("""()=>document.querySelectorAll('#wsSources canvas').length===2 &&
        [...document.querySelectorAll('#wsSources canvas')].every(c=>!c.hasAttribute('aria-busy')&&c.height!==150)""")
    foreground(SUB)
    canvas.focus()
    page.keyboard.press('x')
    foreground(MAIN)
    click('tab-color')
    for el in (hue, stroke_hue, target):
        expect(el).to_be_disabled()
    tap(MAIN)
    tip.check()
    expect(hue).to_have_attribute('min', '-360')
    expect(hue).to_have_attribute('max', '360')
    expect(stroke_hue).to_be_disabled()
    field('HueChange', 120)
    click('color-fx-BrushHueChange')
    expect(page.locator('#wsEffect')).to_have_value('BrushHueChangeEffector')
    expect(page.locator('#wsInputSource')).to_have_value('random')
    expect(floor).to_have_attribute('min', '-100')
    expect(floor).to_have_value('-100')
    expect(active).to_have_attribute('aria-pressed', 'true')
    offsets = list(range(-125, 126, 5))
    colors = draw(line=True, offsets=offsets)
    # With the default signed range, red can turn both blue and green.
    assert any(b > r and b > g for r,g,b in colors), colors
    assert any(g > r and g > b for r,g,b in colors), colors
    assert len(set(colors)) > 10 and len(palette()) > 10
    floor.press('End')
    settle()
    expect(floor).to_have_value('100')
    solid(draw(line=True, offsets=offsets), SHIFTED)
    floor.press('Home')
    floor.press('ArrowRight')
    expect(floor).to_have_value('-99')
    click('activeFX')
    expect(floor).to_be_disabled()
    click('tab-color')
    field('HueChange', -240)
    tap(SHIFTED)
    solid(palette(), SHIFTED)
    for side in ('base', 'partner'):
        solid(palette(donor + f'[data-side={side}]'), MAIN)
    foreground(SUB)
    tap(SHIFTED_SUB)
    solid(palette(), SHIFTED_SUB)
    for side in ('base', 'partner'):
        solid(palette(donor + f'[data-side={side}]'), SUB)
    foreground(MAIN)
    tip.uncheck()
    settle()
    expect(hue).to_be_disabled()
    expect(hue).to_have_value('-240')
    tap(MAIN)
    tip.check()
    mode(2)
    tap(MAIN)
    field('SubColor', 50)
    # CSP 5.1, basic mixing. Shift the selected swatches before interpolation.
    for index, color in enumerate([(155, 100, 110), (55, 170, 140), (200, 40, 125)]):
        mode(index)
        tap(color)
    # Editing the second swatch must not change which color is active for drawing.
    for value, result in [('#000000', (90, 30, 45)), ('#14a0dc', (200, 40, 125))]:
        page.locator('[data-act=paintSwatch]').click()
        swatch = page.locator('[data-act=paintSubInk]')
        swatch.focus()
        swatch.press('Enter')
        expect(swatch).to_have_attribute('aria-pressed', 'true')
        hex_input = page.locator('#paintHex')
        hex_input.fill(value)
        expect(page.locator('#paintColor')).to_have_value('#b43c5a')
        page.locator('[data-act=paintMainInk]').click()
        expect(hex_input).to_have_value('#B43C5A')
        page.keyboard.press('Escape')
        settle()
        tap(result)
        solid(palette(), result)
    page.locator('#wsName').fill('颜色回归')
    click('save')
    expect(page.locator('#wsDirty')).to_have_text('已保存')
    version = page.locator('#wsVersions').input_value()
    assert version
    click('export')
    expect(page.locator('#wsStatus')).to_contain_text('已导出')
    path, = (folder / 'data/brush-workshop/exports').glob('*/*.sut')
    with contextlib.closing(sqlite3.connect(':memory:')) as db:
        db.deserialize(path.read_bytes())
        for row in db.execute('SELECT BrushChangePatternColor,BrushChangeColorTarget,BrushHueChange,'
                              'BrushSubColor,BrushHueChangeEffector FROM Variant'):
            assert row[:4] == (1, 2, -240, 50), row
            assert struct.unpack_from('>i', row[4], 24)[0] == -99 and not row[4][11] & 128
    click('new')
    expect(hue).to_be_disabled()
    page.locator('#wsVersions').select_option(version)
    expect(page.locator('#wsName')).to_have_value('颜色回归')
    settle()
    expect(target).to_have_value('2')
    expect(hue).to_have_value('-240')
    tap((200, 40, 125))

    field('HueChange', 0)
    mode(0)
    click('tab-mix')
    perceptual = page.locator('[data-field=BrushColorMixingMode]')
    correction = page.locator('#ws-BrushLMSLinearity')
    expect(correction).to_be_disabled()
    perceptual.check()
    expect(correction).to_be_enabled()
    # Native sample colors for the five brightness corrections. The simulator
    # approximates these in LMS, independently of the underlying layer color.
    refs = [(114,103,142), (128,106,143), (139,108,144), (146,110,145), (151,113,146)]
    for level, ref in enumerate(refs):
        field('LMSLinearity', level)
        rgb, = draw()
        assert max(abs(v-w) for v,w in zip(rgb, ref))<=6, (level, rgb, ref)
    perceptual.uncheck()
    settle()
    tap((100,110,155))
    click('tab-color')
    field('SubColor', 0)
    for key, amount, up, down in [
        ('SaturationChange', 50, (180,0,45), (180,150,158)),
        ('ValueChange', 35, (255,85,128), (91,30,45)),
    ]:
        field(key, amount)
        click('color-fx-Brush' + key)
        expect(active).to_have_attribute('aria-pressed', 'true')
        click('activeFX')
        click('tab-color')
        tap(up)
        field(key, -amount)
        tap(down)
        field(key, 0)
    print('PASS native saturation, brightness and five perceptual levels')
    click('new')
    load(path)
    expect(hue).to_have_value('-240')
    tap((200, 40, 125))

    click('new')
    stroke.check()
    expect(hue).to_be_disabled()
    expect(stroke_hue).to_have_attribute('max', '180')
    field('StrokeHueChange', 180)
    expect(page.locator('#wsStrip')).to_have_attribute('aria-label', '三次独立落笔的颜色预览')
    samples = palette()
    assert len({tuple(v//16 for v in p) for p in samples}) >= 3, samples
    strokes = [draw(line=True, offsets=offsets) for _ in range(5)]
    for row in strokes:
        solid(row, row[0])
    assert any(max(abs(a-b) for a,b in zip(row[0], strokes[0][0])) > 12 for row in strokes), strokes
    stroke.uncheck()
    settle()
    tap(MAIN)
    print('PASS workshop color controls, signed random, swatches A/B, targets, stroke, save and .sut reopen')

    click('new')
    click('tab-stroke')
    spray = page.locator('[data-field=BrushUseSpray]')
    spray.check()
    settle()
    click('tab-shape')
    whole = page.locator('[data-field=BrushRotationEffector]')
    particle = page.locator('[data-field=rotationMode]')
    whole.select_option('64')
    settle()
    particle.select_option(label='跟随喷枪方向')
    settle()
    expect(particle).to_have_value('256')
    field('Rotation', 45)
    field('RotationInSpray', 25)
    click('tab-stroke')
    spray.uncheck()
    settle()
    click('tab-shape')
    expect(particle).to_have_value('64')
    expect(page.locator('#ws-BrushRotation')).to_have_value('45')
    click('tab-stroke')
    spray.check()
    settle()
    click('tab-shape')
    expect(particle).to_have_value('256')
    expect(whole).to_have_value('64')
    expect(page.locator('#ws-BrushRotationInSpray')).to_have_value('25')
    click('tab-mix')
    page.locator('[data-field=BrushUseWaterColor2]').check()
    settle()
    page.locator('[data-field=BrushWaterColor]').select_option('1')
    settle()
    blur_mode = page.locator('[data-field=BrushBlurLinkSize]')
    blur_mode.select_option('0')
    settle()
    expect(page.locator('#ws-BrushBlur')).to_be_disabled()
    blur_mode.select_option('1')
    settle()
    field('Blur', 10)
    click('tab-color')
    print('PASS independent whole spray and particle angles, automatic and fixed blur')

    for code in ('a', 'b'):
        click('new')
        load(folder / (code + '.sut'))
        tip.check()
        field('HueChange', 120)
        click('color-fx-BrushHueChange')
        click('activeFX')
        click('tab-color')
        mode(0)
        if code == 'a':
            expect(page.locator('#wsHint')).to_contain_text('保留素材原色')
            tap((229, 54, 41), (87, 61, 247), (26, 183, 122))
        else:
            tap(SHIFTED, (155, 100, 110), SHIFTED_SUB)
            mode(2)
            tap(MAIN, (200, 40, 125), SHIFTED_SUB)
            field('SubColor', 100)
            tap(SHIFTED_SUB, SHIFTED_SUB, SHIFTED_SUB)
    assert not errors, errors
    print('PASS workshop RGB and two-color grayscale .sut tips')


def main():
    with sandbox(False, empty=True) as (folder, url), sync_playwright() as driver:
        make_tips(folder)
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            page = browser.new_page(viewport=dict(width=1460, height=960), device_scale_factor=1)
            run(page, folder, url)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
