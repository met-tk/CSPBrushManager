"""Exercise stroke correction with controlled pen samples on an isolated workshop pad."""
from playwright.sync_api import sync_playwright

from workshop_ui_smoke import pixels, sandbox


def check(page):
    blank = pixels(page, '#paintCanvas')

    def stroke(points, *, pen=True, taper=False, **fields):
        result = page.evaluate("""async ([points,pen,taper,fields])=>{
            const recipe={base:'round',name:'修正测试',values:{
                BrushSize:12,BrushFlow:100,Opacity:100,BrushHardness:100,AntiAlias:0,
                BrushAutoIntervalType:0,BrushInterval:8,BrushAdjustFlowByInterval:0,
                BrushAdjustVelocity:0,FlickerReduction:0,FlickerReductionBySpeed:0,
                BrushSharpenCorner:0,BrushUseRevision:0,Stickness:0,
                ...fields},curves:{BrushSizeEffector:{enabled:false}}}
            if(taper)recipe.taper={flow:{enabled:true,floor:5}}
            const data=await api('workshop_preview',{recipe})
            await paintPad.workshopBrush(data,recipe.name)
            const c=document.querySelector('#paintCanvas'),box=c.getBoundingClientRect()
            function send(type,[x,y,time,pressure]){
                const e=new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:51,
                    pointerType:pen?'pen':'mouse',buttons:type==='pointerup'?0:1,button:0,
                    clientX:box.x+x,clientY:box.y+y,pressure:type==='pointerup'?0:pressure})
                Object.defineProperty(e,'timeStamp',{value:time+(type==='pointerup'?1:0)})
                c.dispatchEvent(e)
            }
            points.forEach((pt,i)=>send(i?'pointermove':'pointerdown',pt))
            send('pointerup',points.at(-1))
            const w=c.width,h=c.height,rgba=c.getContext('2d').getImageData(0,0,w,h).data
            const alpha=(x,y)=>rgba[(y*w+x)*4+3]
            let right=0,corner=0
            for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(alpha(x,y)){
                right=Math.max(x,right)
                if(y<120)corner=Math.max(x,corner)
            }
            return {right,corner,flow:[60,180,300].map(x=>alpha(x,115))}
        }""", [points, pen, taper, fields])
        assert result['right'] > 0, result
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas') == blank
        return result

    turn = [[70, 115, 0, 1], [200, 115, 1200, 1], [200, 235, 2400, 1]]
    fast = [[x, y, t/20, p] for x, y, t, p in turn]
    tip = stroke(turn)['corner']
    smooth = stroke(turn, FlickerReduction=80)['corner']
    assert smooth < tip - 20, (smooth, tip)
    assert stroke(turn, FlickerReduction=80, BrushSharpenCorner=1)['corner'] == tip
    assert stroke(turn, BrushUseRevision=1, BrushRevision=100)['corner'] < tip - 20
    assert stroke(turn, BrushUseRevision=1, BrushRevision=100, BrushSharpenCorner=1)['corner'] == tip
    slow_mode = dict(FlickerReductionBySpeed=1, FlickerReductionBySpeedType=0)
    assert stroke(turn, FlickerReduction=15, **slow_mode)['corner'] < stroke(turn, FlickerReduction=15)['corner']
    assert stroke(turn, FlickerReduction=30, **slow_mode)['corner'] == stroke(turn, FlickerReduction=30)['corner']
    quick_mode = dict(FlickerReductionBySpeed=1, FlickerReductionBySpeedType=1)
    assert stroke(fast, FlickerReduction=80, **quick_mode)['corner'] > smooth

    flick = [[70+32*i, 115, 20*i, p] for i, p in enumerate((1, .85, .6, .35))]
    baseline = stroke(flick)['right']
    half = stroke(flick, Stickness=50)['right']
    full = stroke(flick, Stickness=100)['right']
    assert baseline < half < full, (baseline, half, full)
    assert stroke(flick, Stickness=100, pen=False)['right'] == baseline
    assert stroke([[x, y, t, 1] for x, y, t, _ in flick], Stickness=100)['right'] == baseline
    assert stroke(flick, Stickness=100, BrushUseRevision=1, BrushRevision=90)['right'] == full

    fields = dict(BrushSize=20, BrushInterval=120, BrushInOutType=1,
                  BrushUseIn=1, BrushInRatio=40, BrushUseOut=1, BrushOutRatio=40)
    def flow(first, last, by_speed=1):
        path = [[60,115,0,1],[180,115,first,1],[300,115,first+last,1]]
        return stroke(path, taper=True, **fields, BrushInOutBySpeed=by_speed)['flow']

    # The two ends have independent velocities. The center stays opaque.
    low, high = 1200, 60
    fixed = flow(low, low, 0)
    assert fixed[0] < 25 and fixed[1] == 255 and fixed[2] < 25, fixed
    assert flow(high, high) == fixed
    start, middle, end = flow(low, high)
    assert start > 180 and middle == 255 and end == fixed[2], (start, middle, end)
    start, middle, end = flow(high, low)
    assert start == fixed[0] and middle == 255 and end > 180, (start, middle, end)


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
    print('OK: stabilization, sharp angles, pen lift and speed-sensitive stroke ends')


if __name__ == '__main__':
    main()
