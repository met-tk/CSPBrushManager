"""Compare running color, spray angle and edge timing to CSP 5.1 test swatches."""
from playwright.sync_api import sync_playwright

from workshop_ui_smoke import sandbox


def check(page):
    canvas = page.locator('#paintCanvas')
    box = canvas.bounding_box()
    x, y = int(box['width']/2), int(box['height']/2)

    def brush(color, angle=0, **settings):
        page.evaluate("""async ([rgb,angle,settings])=>{
            const recipe={base:'round',name:'对照',values:{BrushSize:92,BrushFlow:100,Opacity:100,
                BrushHardness:100,AntiAlias:0,BrushUseWaterColor2:0,BrushUseSpray:0,
                BrushUseRevision:0,BrushAdjustFlowByInterval:0,FlickerReduction:0,
                BrushColorMixingMode:0,BrushMixColorExtension:0,...settings},
                angles:{BrushRotationEffector:0,BrushRotationEffectorInSpray:angle},
                curves:{BrushSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            await paintPad.workshopBrush(data,recipe.name)
            const el=document.querySelector('#paintColor')
            el.value=rgb;el.dispatchEvent(new Event('input'))
        }""", [color, angle, settings])

    def tap(dx=0):
        page.mouse.click(box['x'] + x + dx, box['y'] + y)

    def row():
        return canvas.evaluate("""(c,[x,y])=>{
            const d=c.getContext('2d').getImageData(x-65,y,130,1).data
            return Array.from(d).filter((v,i)=>i%4===0)
        }""", [x, y])

    def undo():
        page.locator('[data-act=paintUndo]').click()

    # Two solid colors sharing a vertical boundary. Measure the actual edge
    # location to tolerate rounding of the browser's CSS pixel coordinates.
    brush('#14a0dc', BrushSize=350)
    tap()
    brush('#b43c5a', BrushSize=300)
    tap(150)
    ground = row()
    mid = ground.index(180)
    assert 63 <= mid <= 67 and ground[mid-1] == 20, ground
    # Red channel, CSP 5.1, from left to right at -12,-4,-2,-1,0,1,3,11.
    offsets = (-12, -4, -2, -1, 0, 1, 3, 11)
    for auto, width, amount, expected in [
        (False, 2, 0, (20, 20, 36, 52, 148, 164, 180, 180)),
        (False, 10, 0, (20, 46, 54, 58, 142, 146, 153, 180)),
        (False, 30, 0, (45, 55, 58, 59, 141, 142, 145, 155)),
        (True, 0, 0, (26, 50, 56, 59, 141, 144, 150, 174)),
        (True, 30, 0, (26, 50, 56, 59, 141, 144, 150, 174)),
        (False, 0, 50, (76, 76, 76, 76, 196, 196, 196, 196)),
        (False, 10, 50, (76, 89, 93, 95, 177, 179, 183, 196)),
    ]:
        brush('#f4d200', BrushUseWaterColor2=1, BrushWaterColor=1, BrushBlurLinkSize=int(not auto),
              BrushBlur=width, BrushSize=88 if auto else 92, BrushMixAlpha=80 if amount else 0,
              BrushMixColor=amount)
        tap()
        red = row()
        result = [red[mid+i] for i in offsets]
        assert all(abs(a-b)<=2 for a,b in zip(result,expected)), (auto, width, amount, result, expected)
        undo()
        assert row() == ground
    undo()
    undo()
    print('PASS running color, fixed/automatic radii, pigment and undo')

    # On a flattened round tip, zero degrees is vertical. A positive
    # rotation leans right at the top. Compare shape moments, not just bounds.
    for angle, whole, part, expected in [(0,45,0,0), (0,75,25,25), (256,45,0,45),
                                         (256,75,25,100), (256,90,90,180)]:
        brush('#b43c5a', angle, BrushThickness=25, BrushSize=2, BrushUseSpray=1,
              BrushSpraySize=82, BrushSprayDensity=1, BrushSpraySizeSyncBrushSize=0,
              BrushRotation=whole, BrushRotationInSpray=part)
        tap()
        tilt = canvas.evaluate("""(c,[x,y])=>{
            const d=c.getContext('2d').getImageData(x-50,y-50,100,100).data
            let xx=0,xy=0,yy=0
            for(let i=0;i<10000;i++)if(d[i*4+3]>128){
                const dx=i%100-49.5,dy=Math.floor(i/100)-49.5
                xx+=dx*dx;xy+=dx*dy;yy+=dy*dy
            }
            return Math.atan2(-2*xy,yy-xx)*90/Math.PI
        }""", [x, y])
        assert abs((tilt-expected+90)%180-90) < 2, (angle, whole, part, tilt)
        undo()
    print('PASS separate spray and particle angles')

    for after in (0, 1):
        brush('#b43c5a', BrushUseWaterEdge=1, BrushWaterEdgeRadius=6,
              BrushWaterEdgeAlphaPower=50, BrushWaterEdgeValuePower=80, BrushWaterEdgeAfterDrag=after)
        page.mouse.move(box['x'] + x, box['y'] + y)
        page.mouse.down()
        page.evaluate('()=>new Promise(f=>requestAnimationFrame(()=>requestAnimationFrame(f)))')
        down = row()
        page.mouse.up()
        final = row()
        assert (down == final) == (not after), (after, down[15:26], final[15:26])
        assert min(final[21:25]) < 160, final[15:26]
        undo()
    print('PASS watercolor edge timing before and after release')


def main():
    with sandbox(False, empty=True) as (_, url), sync_playwright() as driver:
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            page = browser.new_page(viewport=dict(width=1350, height=850), device_scale_factor=1)
            errors = []
            page.on('pageerror', lambda exc: errors.append(str(exc)))
            page.goto(url)
            page.locator('#bar [data-act=workshop]').click()
            page.locator('#ws-BrushSize').wait_for()
            page.wait_for_function("""()=>['wsBar','wsSettings'].every(id=>
                document.getElementById(id)?.getAttribute('aria-busy')!=='true')""")
            check(page)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == '__main__':
    main()
