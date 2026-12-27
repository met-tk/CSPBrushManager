"""Exercise the real workshop transport, pad, and revision store in a temporary directory.

Use python -B -X utf8 tests/workshop_ui_smoke.py. Pass --local to read an
isolated copy of the installed library in place of the synthetic tools.
Use --portable to run the synthetic test directly from the verified release ZIP.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / '.qa'


def serve(folder, local):
    sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
    import library
    import safeio
    import server
    from test_workshop import fixture as preset, png_data, asset
    from test_layout import fixture

    if folder.resolve().parent != QA.resolve() or not folder.name.startswith('workshop-'):
        raise ValueError('Invalid workshop test root')
    source = folder / 'sample.todb'
    if local:
        data = safeio.read_stable(library.DB)
    else:
        data = fixture("""
            ALTER TABLE Variant ADD COLUMN BrushSize REAL DEFAULT 19;
            ALTER TABLE Variant ADD COLUMN BrushSizeUnit INTEGER DEFAULT 0;
            ALTER TABLE Variant ADD COLUMN BrushUsePatternImage INTEGER DEFAULT 0;
            ALTER TABLE Variant ADD COLUMN UseDualBrush INTEGER DEFAULT 0;
            ALTER TABLE Variant ADD COLUMN BrushThickness INTEGER DEFAULT 100;
            ALTER TABLE Variant ADD COLUMN BrushFlow INTEGER DEFAULT 90;
            ALTER TABLE Variant ADD COLUMN BrushHardness INTEGER DEFAULT 100;
            ALTER TABLE Variant ADD COLUMN BrushInterval REAL DEFAULT 12;
            ALTER TABLE Variant ADD COLUMN Opacity INTEGER DEFAULT 100;
            ALTER TABLE Variant ADD COLUMN AntiAlias INTEGER DEFAULT 2;
            ALTER TABLE Variant ADD COLUMN BrushRotation REAL DEFAULT 0;
            UPDATE Node SET NodeCustomIcon=NULL;
            UPDATE Variant SET BrushSize=44,BrushThickness=27,BrushRotation=35 WHERE VariantID=10;
            UPDATE Variant SET BrushSize=52 WHERE VariantID=109;
            UPDATE Node SET NodeName='青墨钢笔' WHERE NodeVariantID=9;
            UPDATE Node SET NodeName='干笔侧锋' WHERE NodeVariantID=10;
        """)
    source.write_bytes(data)
    (folder / 'one.sut').write_bytes(preset('a', BrushSize=44., BrushAutoIntervalType=0, BrushInterval=95., BrushThickness=80))
    (folder / 'two.sut').write_bytes(preset('b', BrushSize=37., BrushAutoIntervalType=0, BrushInterval=40., BrushRotation=35.))
    (folder / 'sync.sut').write_bytes(preset(None, BrushSize=51., BrushSpraySize=7.,
        BrushSpraySizeSyncBrushSize=1, UseDualBrush=0, DualSize=23., SyncDualBrushSize=1,
        DualSpraySize=9., DualSpraySizeSyncBrushSize=1, BrushUseRevision=0, BrushUseSpray=0))
    (folder / 'tip.png').write_bytes(png_data())
    from brushworkshop import abr, model, sut
    sheet, paper = asset('c')
    another, cloth = asset('d')
    blank = model.blank()
    v = dict(blank.current, TextureImage=sut.encode_refs([sheet]), DualTextureImage=sut.encode_refs([another]))
    (folder / 'papers.sut').write_bytes(sut.write('两张纸', blank.node, v, v, [paper, cloth]))
    over = dict(blank.current, BrushUsePatternImage=1, BrushPatternImageArray=sut.encode_refs([sheet]*256))
    (folder / 'long.sut').write_bytes(sut.write('长笔尖', blank.node, over, over, [paper], snapshot=True))
    one = abr.write('甲', sut.png_mask(png_data()), dict(model.blank().current, BrushSize=21))
    two = abr.write('乙', sut.png_mask(png_data()), dict(model.blank().current, BrushSize=65))
    (folder / 'pair.abr').write_bytes(one + two[4:])
    lib = library.Library(path=folder / 'absent.todb' if '--empty' in sys.argv else source, home=folder / 'data', **({} if local else
                          dict(cache=folder / 'no-preview', catalog=folder / 'no-catalog')))
    def forbidden(*args, **kwargs):
        raise AssertionError('The workshop must not install a tool database')
    safeio.install = forbidden
    app = server.start(lib)
    app.workshop.reveal = lambda: dict(file=app.workshop.last_export.name)
    try:
        print(app.url, flush=True)
        sys.stdin.readline()
    finally:
        app.shutdown()
        app.server_close()
        assert data == source.read_bytes()


@contextlib.contextmanager
def sandbox(local, empty=False):
    if QA.is_symlink() or QA.is_junction():
        raise RuntimeError('Refusing redirected test folder')
    QA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=QA, prefix='workshop-') as outer:
        folder = Path(outer)
        original = {k:os.getenv(k) for k in ('TEMP', 'TMP', 'TMPDIR')}
        os.environ.update({k:outer for k in original})
        try:
            cmd = [ROOT / '.runtime/python.exe', '-B', '-X', 'utf8', Path(__file__).resolve(),
                   '--serve', folder] + (['--local'] if local else [])
            if empty:
                cmd.append('--empty')
            with subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  encoding='utf-8') as process:
                try:
                    url = process.stdout.readline().strip()
                    assert url.startswith('http://127.0.0.1:')
                    yield folder, url
                finally:
                    process.communicate('stop\n', timeout=20)
                    assert process.returncode == 0
        finally:
            for key, value in original.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def pixels(page, selector):
    return page.locator(selector).evaluate("""c => {
        const data=c.getContext('2d').getImageData(0,0,c.width,c.height).data
        let count=0,hash=0
        for(let i=3;i<data.length;i+=4)if(data[i]){count++;hash=(Math.imul(hash,37)+data[i]+i)>>>0}
        return [count,hash]
    }""")


def check_ink_modes(page):
    canvas = page.locator('#paintCanvas')
    previous = pixels(page, '#paintCanvas')
    color = page.locator('#paintColor')
    original_color = color.input_value()
    box = canvas.bounding_box()
    x,y = int(box['width']*.48),int(box['height']*.55)

    def tap(mode, rgb, opacity, **fields):
        page.evaluate("""async ([mode,rgb,opacity,fields])=>{
            const recipe={base:'round',name:'合成模式',values:{
                BrushSize:90,BrushFlow:100,BrushHardness:100,BrushUseWaterColor2:0,
                BrushAdjustFlowByInterval:0,CompositeMode:mode,Opacity:opacity,...fields},
                curves:{BrushSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            const effective=fields.BrushUseWaterColor2&&fields.BrushWaterColor!==2?0:mode
            if(data.brush.compositeMode!==effective)throw Error('unexpected ink mode')
            await paintPad.workshopBrush(data,recipe.name)
            const color=document.querySelector('#paintColor')
            color.value=rgb;color.dispatchEvent(new Event('input'))
        }""",[mode,rgb,opacity,fields])
        page.mouse.click(box['x']+x,box['y']+y)
        return canvas.evaluate("""(c,[x,y])=>{
            const {width,height}=c.getBoundingClientRect()
            return Array.from(c.getContext('2d').getImageData(x*c.width/width,y*c.height/height,1,1).data)
        }""",[x,y])

    # A clipping mode must leave an empty layer untouched.
    assert tap(8,'#b94f9a',70)[3] == 0
    assert pixels(page, '#paintCanvas') == previous
    assert tap(0,'#46b0ce',100,BrushSize=150) == [70,176,206,255]
    ground = pixels(page, '#paintCanvas')
    for mode,expected in [(2,[57,90,149,255]),(8,[164,193,227,255]),(12,[200,231,255,255]),
                          (21,[102,121,98,255]),(25,[170,128,189,255]),(27,[70,176,206,76]),
                          (31,[185,79,154,179]),(32,[39,145,175,255]),(34,[70,176,206,255])]:
        result = tap(mode,'#b94f9a',70)
        assert all(abs(actual-ref)<=3 for actual,ref in zip(result,expected)), (mode,result,expected)
        if mode!=34:
            page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas') == ground
    page.locator('[data-act=paintUndo]').click()
    assert pixels(page, '#paintCanvas') == previous
    for kind in range(3):
        active = dict(BrushUseWaterColor2=1, BrushWaterColor=kind, BrushMixColor=100,
                      BrushMixAlpha=100, BrushMixColorExtension=0, BrushColorMixingMode=0, BrushBlur=0)
        # Dabs must accumulate within the stroke without exceeding its opacity.
        tap(0,'#b94f9a',40,BrushFlow=50,BrushInterval=10,BrushAutoIntervalType=0,**active)
        page.locator('[data-act=paintUndo]').click()
        page.mouse.move(box['x']+x-130,box['y']+y)
        page.mouse.down()
        page.mouse.move(box['x']+x+130,box['y']+y,steps=32)
        page.mouse.up()
        middle = canvas.evaluate("""(c,[x,y])=>c.getContext('2d').getImageData(x,y,1,1).data[3]""",[x,y])
        assert abs(middle-102)<=2, (kind,middle)
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas')==previous
        tap(0,'#46b0ce',100,BrushSize=150)
        for amt,flow,mode,ref in [
            (100,100,0,[[110,142,188],[110,142,188],[151,108,170]]),
            (50,100,0,[[80,167,201],[90,159,197],[84,164,200]]),
            (100,35,0,[[91,158,197],[91,158,197],[98,152,193]]),
            (100,100,2,[[110,142,188],[110,142,188],[57,90,149]]),
            (100,100,8,[[110,142,188],[110,142,188],[164,193,227]])]:
            actual=tap(mode,'#b94f9a',70,**dict(active,BrushMixColor=amt,BrushFlow=flow))
            assert actual[3]==255 and all(abs(a-b)<=2 for a,b in zip(actual,ref[kind])), (kind,amt,flow,mode,actual)
            page.locator('[data-act=paintUndo]').click()
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas')==previous
    color.evaluate("(c,v)=>{c.value=v;c.dispatchEvent(new Event('input'))}", original_color)


def check_round_tips(page):
    # Opaque black taps on white, sampled in CSP 5.1. The soft halo
    # extends outside 80 px even though the specified diameter is 160.
    canvas = page.locator('#paintCanvas')
    previous = pixels(page, '#paintCanvas')

    def tap(offsets, **settings):
        page.evaluate("""async values=>{
            const recipe={base:'round',name:'圆形笔尖',values:{
                BrushSize:160,BrushFlow:100,BrushHardness:100,AntiAlias:2,
                BrushAutoIntervalType:0,BrushInterval:100,BrushAdjustFlowByInterval:0,
                BrushUseWaterColor2:0,BrushUseSpray:0,Opacity:100,...values},
                curves:{BrushSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            await paintPad.workshopBrush(data,recipe.name)
        }""", settings)
        box = canvas.bounding_box()
        x, y = round(box['width'] * .46), round(box['height'] * .46)
        page.mouse.click(box['x']+x, box['y']+y)
        samples = canvas.evaluate("""(c,[x,y,offsets])=>{
            const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
            return offsets.map(i=>g.getImageData((x+i)*c.width/width,y*c.height/height,1,1).data[3])
        }""", [x,y,offsets])
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas') == previous
        return samples

    for hardness, expected in [(1,[.898,.747,.527,.292,.127,.029,0]),
                               (25,[1,.947,.753,.425,.151,.014,0]),
                               (50,[1,1,.988,.692,.178,0,0]),
                               (75,[1,1,1,1,.206,0,0])]:
        samples = tap(list(range(0,121,20)), BrushHardness=hardness)
        assert all(abs(a/255-b)<.036 for a,b in zip(samples,expected)), (hardness,samples)
    for aa, expected in enumerate([[255,255,255,255,0],[255,255,204,33,0],
                                   [255,224,122,20,0],[233,160,87,14,0]]):
        samples = tap([25,26,27,28,29], BrushSize=57.4, AntiAlias=aa)
        assert all(abs(a-b)<5 for a,b in zip(samples,expected)), (aa,samples)
        small = tap([0,1,2,3], BrushSize=5.4, AntiAlias=aa)
        target = [[255,255,255,0],[255,190,25,0],[204,114,15,0],[188,106,14,0]][aa]
        assert all(abs(a-b)<5 for a,b in zip(small,target)), (aa,small)
    for spacing, expected in [(5,19),(10,38),(25,95),(50,127)]:
        sample, = tap([0], BrushSize=100, BrushFlow=50, BrushAdjustFlowByInterval=1, BrushInterval=spacing)
        assert abs(sample-expected)<=2, (spacing,sample)
    for mode, expected in enumerate([21,82,55,27]):
        sample, = tap([0], BrushSize=32, BrushFlow=90, BrushAdjustFlowByInterval=1,
                      BrushInterval=2, BrushAutoIntervalType=mode)
        assert abs(sample-expected)<=2, (mode,sample)


def check_crossed_tips(page):
    # Use the actual pad, including brush preparation, dirty regions and undo.
    primary = [.6, 0, .6, .6, 0, .6, .6, .2, .6, 0, 0, .2, 1]
    secondary = [.349, 0, .349, 0, 0, .349, .349, 0, 0, 0, 0, 0, 0]
    overlap = [.741, .208, .953, .247, .349, .6, .741, .478, .925, 0, 0, .549, .722]
    canvas = page.locator('#paintCanvas')
    previous = pixels(page, '#paintCanvas')
    for mode, expected in enumerate(zip(primary, secondary, overlap)):
        page.evaluate("""async mode=>{
            const recipe={base:'round',name:'交叉印记',values:{
                BrushSize:120,BrushThickness:45,BrushVerticalThicknes:1,BrushFlow:60,
                BrushAdjustFlowByInterval:0,UseDualBrush:1,DualSize:120,DualFlow:35,
                DualVerticalThicknes:0,DualAdjustFlowByInterval:0,
                DualThickness:45,DualHardness:100,DualBrushCompositeMode:mode},
                curves:{BrushSizeEffector:{enabled:false},DualSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            if(data.brush.secondary.vertical||data.brush.secondary.adjustFlow)throw Error('Secondary flags')
            await paintPad.workshopBrush(data,recipe.name)
        }""",mode)
        box = canvas.bounding_box()
        x, y = round(box['width'] * .45), round(box['height'] * .32)
        page.mouse.click(box['x'] + x, box['y'] + y)
        sample = canvas.evaluate("""(c,[x,y])=>{
            const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
            const read=(dx,dy)=>g.getImageData((x+dx)*c.width/width,(y+dy)*c.height/height,1,1).data[3]/255
            return [read(42,0),read(0,42),read(0,0)]
        }""",[x,y])
        assert all(abs(a-b)<.015 for a,b in zip(sample,expected)), (mode,sample,expected)
        if pixels(page, '#paintCanvas') != previous:
            page.locator('[data-act=paintUndo]').click()
            assert pixels(page, '#paintCanvas') == previous


def check_taper_stamps(page):
    canvas = page.locator('#paintCanvas')
    baseline = pixels(page, '#paintCanvas')
    page.evaluate("""async ()=>{
        const recipe={base:'round',name:'起收笔',values:{
            BrushSize:32,BrushFlow:92,BrushAutoIntervalType:0,BrushInterval:118,
            BrushInOutType:1,BrushUseIn:1,BrushUseOut:1,BrushInRatio:45,BrushOutRatio:45,
            BrushInOutBySpeed:0,BrushAdjustFlowByInterval:0,FlickerReduction:0},
            taper:{flow:{enabled:true,floor:5}},curves:{BrushSizeEffector:{enabled:false}}}
        const data=await api('workshop_preview',{recipe})
        await paintPad.workshopBrush(data,recipe.name)
    }""")
    box = canvas.bounding_box()
    y = box['y'] + 120
    start = box['x'] + 45
    page.mouse.move(start, y)
    page.mouse.down()
    page.mouse.move(start + 1240 * 32/84, y, steps=20)
    page.mouse.up()
    expected = [.047, .311, .562, .753, .906, .979, 1, 1, .953, .843, .660, .430, .183]
    measured = canvas.evaluate("""c=>{
        const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
        return Array.from({length:13},(_,i)=>g.getImageData(
            (45+i*32*1.18)*c.width/width,120*c.height/height,1,1).data[3]/(255*.92))
    }""")
    assert all(abs(a-b)<.022 for a,b in zip(expected,measured)), measured
    page.locator('[data-act=paintUndo]').click()
    assert pixels(page, '#paintCanvas') == baseline


def check_view_size_and_spraying(page):
    canvas = page.locator('#paintCanvas')
    initial = pixels(page, '#paintCanvas')
    for fixed in (1, 0, 2):
        page.evaluate("""async mode=>{
            const recipe={base:'round',name:'笔径',values:{
                BrushSize:100,BrushFlow:mode===2?20:100,BrushHardness:100,
                BrushSizeSyncViewScale:+(mode===1),BrushContinuousPlot:+(mode===2),
                BrushAdjustFlowByInterval:0}, curves:{BrushSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            await paintPad.workshopBrush(data,recipe.name)
        }""", fixed)
        canvas.focus()
        if fixed != 2:
            page.keyboard.press('Control+=')
        box = page.locator('#paintPaper').bounding_box()
        page.mouse.move(box['x'] + box['width']*.5, box['y'] + box['height']*.5)
        page.mouse.down()
        if fixed == 2:
            page.wait_for_timeout(340)
        page.mouse.up()
        width, opacity = canvas.evaluate("""c=>{
            const a=c.getContext('2d').getImageData(0,Math.floor(c.height/2),c.width,1).data
            let n=0,peak=0
            for(let k=3;k<a.length;k+=4){if(a[k]>=128)n++;peak=Math.max(peak,a[k])}
            return [n*document.getElementById('paintPaper').clientWidth/c.width,peak]
        }""")
        assert abs(width - (80 if fixed==1 else 100)) <= 3, (fixed,width,opacity)
        assert opacity >= (140 if fixed==2 else 252), (fixed, width, opacity)
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas') == initial
        canvas.focus()
        page.keyboard.press('Control+0')


def check_long_sequence(page):
    """Different marks after the old 64-tip cutoff and at the very end."""
    canvas = page.locator('#paintCanvas')
    previous = pixels(page, '#paintCanvas')
    result = page.evaluate("""async ()=>{
        const recipe={base:document.getElementById('ws-base').value,partner:document.getElementById('ws-partner').value,
            name:'长序列',combine:'tips',tipOrder:Array.from({length:256},(_,i)=>+(i===64||i===255)),
            values:{BrushSize:2,BrushThickness:100,BrushRotation:0,BrushUseWaterColor2:0,
                BrushFlow:100,Opacity:100,BrushAutoIntervalType:0,BrushInterval:100,BrushAdjustFlowByInterval:0,
                BrushPatternOrderType2:4,FlickerReduction:0,BrushUseRevision:0},
            curves:{BrushSizeEffector:{enabled:false}}}
        const data=await api('workshop_preview',{recipe})
        const red=data.assets[0][0],color=t=>{
            const c=document.createElement('canvas'),g=c.getContext('2d')
            c.width=c.height=8;g.fillStyle=t;g.fillRect(0,0,8,8)
            return c.toDataURL()
        }
        const a=color('#fb0000'),b=color('#0000fb')
        data.assets[0]=data.assets[0].map(img=>img===red?a:b)
        await paintPad.workshopBrush(data,recipe.name)
        return [data.brush.tips,data.assets[0].length,data.missing]
    }""")
    assert result == [256, 256, 0], result
    box = canvas.bounding_box()
    x, y = box['x']+40, box['y']+145
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+530,y,steps=36)
    page.mouse.up()
    samples = canvas.evaluate("""c=>{
        const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
        return [0,63,64,65,128,254,255,256,257].map(i=>{
            const [r,,b,a]=g.getImageData((40+2*i)*c.width/width,145*c.height/height,1,1).data
            return a<10?'-':r>b?'a':'b'
        }).join('')
    }""")
    assert samples == 'aabaaab--', samples
    page.locator('[data-act=paintUndo]').click()
    assert pixels(page, '#paintCanvas') == previous


def check_ribbons(page):
    canvas = page.locator('#paintCanvas')
    initial = pixels(page, '#paintCanvas')
    # A 96px asymmetric mask was also used for a native CSP ribbon. The
    # horizontal test measures the occupied span of its first four repeats.
    for angle, thickness, vertical, mix, period in (
            (0, 100, 0, 0, 104), (0, 50, 0, 0, 104), (0, 50, 1, 0, 52),
            (90, 100, 0, 0, 104), (0, 100, 0, 1, 104), (0, 100, 0, -1, 104)):
        page.evaluate("""async ([turn,thickness,vertical,mix])=>{
            const recipe={base:'round',name:'丝带',tip:'custom',values:{
                BrushSize:104,BrushFlow:100,BrushUseSpray:0,BrushRibbon:1,BrushRotation:turn,
                BrushThickness:thickness,BrushVerticalThicknes:vertical,
                BrushUseWaterColor2:+(mix===1),BrushMixAlpha:100,BrushMixColor:100,
                BrushInterval:10,BrushAutoIntervalType:0,FlickerReduction:0},
                curves:{BrushSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            if(!data.brush.ribbon)throw Error('Ribbon was not activated')
            if(mix===-1)data.brush.toolType='selectionPen'
            const mask=document.createElement('canvas')
            mask.width=mask.height=96
            const g=mask.getContext('2d')
            g.fillRect(15,10,17,78);g.fillRect(15,54,68,20)
            await paintPad.workshopBrush(data,recipe.name,mask.toDataURL())
        }""",[angle,thickness,vertical,mix])
        box = canvas.bounding_box()
        x, y = box['x']+90, box['y']+175
        page.mouse.click(x,y)
        assert pixels(page, '#paintCanvas') == initial
        page.mouse.move(x,y)
        page.mouse.down()
        page.mouse.move(x+434,y,steps=23)
        page.mouse.up()
        if mix == -1:
            page.locator('#paintEdges').wait_for(state='visible')
            assert pixels(page, '#paintCanvas') == initial
            page.locator('[data-act=paintUndo]').click()
            page.locator('#paintEdges').wait_for(state='hidden')
            continue
        spans = canvas.evaluate("""(c,turn)=>{
            const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
            const {data}=g.getImageData(0,0,c.width,c.height)
            const runs=[]
            let lo=Infinity,hi=-Infinity,started=false
            for(let x=-5;x<451;x++){
                let hit=false
                for(let y=-57;y<=57;y++){
                    const k=Math.floor((175+y)*c.height/height)*c.width+Math.floor((90+x)*c.width/width)
                    if(data[k*4+3]>128){hit=true;lo=Math.min(lo,y);hi=Math.max(hi,y)}
                }
                if(hit&&!started)runs.push([x])
                if(!hit&&started)runs.at(-1).push(x)
                started=hit
            }
            return {runs,lo,hi}
        }""",angle)
        starts = spans['runs']
        assert len(starts)>=4 and starts[-1][1]<=435, spans
        for i, (left,right) in enumerate(starts[:4]):
            a,b = (15,83) if angle==90 else (10,88)
            assert abs(left-period*(i+a/96))<=2 and abs(right-period*(i+b/96))<=2, spans
        extent = 78 if angle else (68 if vertical else 68*thickness/100)
        assert abs(spans['hi']-spans['lo']+1-extent*104/96)<3, spans
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas') == initial


def check_paper_and_watercolor(page):
    canvas = page.locator('#paintCanvas')
    baseline = pixels(page, '#paintCanvas')
    # Reference values measured at the same coordinate of a 37.5% paper.
    expected = [.600, .299, .099, .501, .581, .601, 1., .201, .702, 1.]
    for mode in [*range(10), 11, 19, -1, -2]:
        page.evaluate("""async mode=>{
            const texture=mode>=0
            const recipe={base:'round',name:'纸张与水彩',values:{
                BrushSize:130,BrushFlow:mode===19?10:60,BrushHardness:100,BrushAdjustFlowByInterval:0,
                TextureDensity:mode===19?28:80,TextureCompositeMode:texture?mode%10:0,TextureForPlot:+(mode>=10),
                BrushUseWaterEdge:+!texture,BrushWaterEdgeRadius:10,BrushWaterEdgeAlphaPower:95,
                BrushWaterEdgeValuePower:0,BrushWaterEdgeBlur:0,BrushWaterEdgeAfterDrag:1,
                BrushUseWaterColor2:+(mode===-2),BrushMixAlpha:100,BrushMixColor:100},
                curves:{BrushSizeEffector:{enabled:false}}}
            const data=await api('workshop_preview',{recipe})
            if(texture){
                const paper=document.createElement('canvas')
                paper.width=paper.height=8
                const g=paper.getContext('2d')
                g.fillStyle='rgba(0,0,0,.375)';g.fillRect(0,0,8,8)
                data.assets[1]=[paper.toDataURL()]
                data.brush.texture=true
                data.brush.texturePerDab=mode>=10
            }
            await paintPad.workshopBrush(data,recipe.name)
        }""",mode)
        box = canvas.bounding_box()
        x, y = round(box['width'] * .48), round(box['height'] * .48)
        page.mouse.click(box['x'] + x, box['y'] + y)
        samples = canvas.evaluate("""(c,[x,y])=>{
            const {width,height}=c.getBoundingClientRect(),g=c.getContext('2d')
            return [0,48,60,74].map(dx=>g.getImageData((x+dx)*c.width/width,y*c.height/height,1,1).data[3]/255)
        }""",[x,y])
        if mode >= 0:
            target = .098 if mode==19 else expected[mode%10]
            assert abs(samples[0]-target) < .018, (mode,samples,target)
        elif mode == -1:
            assert abs(samples[0]-.6)<.02 and abs(samples[1]-.6)<.02 and samples[2]>.96, samples
        else:
            assert 0 < samples[0] < samples[2], samples
        assert samples[3] == 0, samples
        page.locator('[data-act=paintUndo]').click()
        assert pixels(page, '#paintCanvas') == baseline


def run(page, folder, url, local):
    from playwright.sync_api import expect
    expect.set_options(timeout=10000)
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type=='error' and '409' not in msg.text else None)
    before = hashlib.sha256((folder / 'sample.todb').read_bytes()).hexdigest()
    page.goto(url, wait_until='networkidle')
    def shot(name):
        page.screenshot(path=QA / ('workshop-' + name + '.png'))
    def button(act):
        return page.locator('[data-act="ws-' + act + '"]')
    def click(act):
        button(act).click()
    def gesture(selector, a, b):
        box = page.locator(selector).bounding_box()
        def at(pair):
            return (box['x'] + box['width'] * pair[0], box['y'] + box['height'] * pair[1])
        page.mouse.move(*at(a))
        page.mouse.down()
        page.mouse.move(*at(b), steps=12)
        page.mouse.up()
    def settle():
        # Wait for the adopted source and its decoded images. A fixed delay
        # alone could race a pending preview and overwrite the test brush.
        page.wait_for_function("""()=>['wsBar','wsSettings'].every(id=>
            document.getElementById(id)?.getAttribute('aria-busy')!=='true')""")
        page.wait_for_timeout(240)
        assert not errors, errors
    def load_file(act, name):
        with page.expect_file_chooser() as choice:
            click(act)
        choice.value.set_files(folder / name)
        settle()

    def ready():
        page.locator('#bar [data-act=workshop]').click()
        expect(page.locator('#wsBar')).to_be_visible()
        expect(page.locator('#ws-BrushSize')).to_be_visible()
        settle()

    try:
        ready()
        assert pixels(page, '#wsStrip')[0] > 20
        shot('wide')
        if not local:
            check_ink_modes(page)
            check_round_tips(page)
            check_crossed_tips(page)
            check_taper_stamps(page)
            check_paper_and_watercolor(page)
            check_ribbons(page)
            check_view_size_and_spraying(page)
            expect(page.locator('#ws-BrushSize')).to_have_value('19')
            click('initial')
            expect(page.locator('#ws-BrushSize')).to_have_value('52')
            click('initial')
            expect(page.locator('#ws-BrushSize')).to_have_value('19')
            page.locator('#ws-partner').select_option('0' * 31 + 'a')
            expect(page.locator('#ws-BrushThickness')).to_have_value('27')
            click('b-size')
            expect(page.locator('#ws-BrushSize')).to_have_value('44')
            click('lock-size')
            click('shuffle')
            expect(button('b-size')).to_have_attribute('aria-pressed', 'true')
            click('restore')
            expect(page.locator('#ws-BrushSize')).to_have_value('19')
        if local:
            click('library-0')
            expect(button('lib-next')).to_be_enabled()
            expect(page.locator('#wsChoices .wsTile')).to_have_count(24)
            page.wait_for_function("()=>[...document.querySelectorAll('#wsChoices img')].every(x=>x.complete)")
            assert page.locator('#wsChoices img').evaluate_all("""items=>items.every(img=>{
                const pic=img.getBoundingClientRect(),tile=img.parentElement.getBoundingClientRect()
                return pic.top>=tile.top&&pic.bottom<=tile.bottom&&pic.left>=tile.left&&pic.right<=tile.right
            })""")
            shot('palette-local')
            click('lib-next')
            expect(page.locator('#wsPage')).to_contain_text('2 /')
            click('lib-prev')
            expect(page.locator('#wsPage')).to_contain_text('1 /')
            page.set_viewport_size(dict(width=520, height=550))
            settle()
            assert page.locator('#wsLibrary').evaluate('el=>el.scrollWidth<=el.clientWidth+1&&el.clientHeight<innerHeight')
            shot('palette-narrow')
            click('lib-close')
            page.set_viewport_size(dict(width=1350, height=850))
        else:
            load_file('import-base', 'long.sut')
            expect(button('export')).to_be_disabled()
            expect(button('save')).to_be_enabled()
            expect(page.locator('#wsStatus')).to_contain_text('64 KiB')
            expect(button('seq-fit')).to_have_attribute('aria-label', '保留前 255 项以便 CSP 导出')
            click('seq-fit')
            expect(page.locator('#wsMaterials [data-index]')).to_have_count(255)
            expect(button('export')).to_be_enabled()
            click('undo')
            expect(page.locator('#wsMaterials [data-index]')).to_have_count(256)
            expect(button('export')).to_be_disabled()
            load_file('import-base', 'papers.sut')
            click('tab-texture')
            click('library-1')
            expect(button('lib-append')).to_be_hidden()
            options = page.locator('#wsChoices button')
            expect(options).to_have_count(2)
            options.first.click()
            options.last.click()
            expect(page.locator('#wsChoiceCount')).to_have_text('已选 1')
            click('lib-apply')
            expect(page.locator('#wsMaterials img')).to_have_attribute('alt', '笔尖 d')
            click('texture')
            expect(page.locator('#wsMaterials img')).to_have_count(0)
            click('texture')
            expect(page.locator('#wsMaterials img')).to_have_attribute('alt', '笔尖 d')
            click('tab-dual')
            click('library-3')
            page.locator('#wsChoices button').first.click()
            click('lib-apply')
            expect(page.locator('#wsMaterials .wsSecondPaper span')).to_have_text('笔尖 c')
            expect(page.locator('input[data-field=UseDualBrush]')).to_be_checked()
            click('dualTexture')
            expect(page.locator('#wsMaterials .wsSecondPaper img')).to_have_count(0)
            click('restore')
            click('tab-shape')
        load_file('import-base','one.sut')
        expect(page.locator('#ws-BrushSize')).to_have_value('44')
        load_file('import-partner','two.sut')
        if not local:
            expect(page.locator('#ws-partner option:checked')).to_contain_text('测试 b')
            expect(page.locator('#wsSettings')).to_have_attribute('aria-busy', 'false')
            check_long_sequence(page)
        click('library-0')
        choices = page.locator('#wsChoices button')
        search = page.locator('#wsMaterialSearch')
        expect(search).to_be_focused()
        if local:
            search.fill('测试 a')
        expect(choices.first).to_have_attribute('aria-label', '笔尖 a')
        search.press('ArrowDown')
        expect(choices.first).to_be_focused()
        page.keyboard.press('Space')
        expect(page.locator('#wsChoiceCount')).to_have_text('已选 1')
        search.fill('测试 b')
        expect(choices.first).to_have_attribute('aria-label', '笔尖 b')
        choices.first.click()
        expect(page.locator('#wsChoiceCount')).to_have_text('已选 2')
        click('lib-append')
        expect(page.locator('#wsLibrary')).to_be_hidden()
        expect(page.locator('#wsMaterials [data-index]')).to_have_count(3)
        expect(button('asset-1')).to_have_attribute('aria-label', '2 · 笔尖 a')
        expect(button('asset-2')).to_have_attribute('aria-label', '3 · 笔尖 b')
        expect(page.locator('#ws-BrushSize')).to_have_value('44')
        click('undo')
        expect(page.locator('#wsMaterials [data-index]')).to_have_count(1)
        click('tab-dual')
        click('library-2')
        if local:
            search.fill('测试 a')
        expect(choices.first).to_have_attribute('aria-label', '笔尖 a')
        choices.first.click()
        page.keyboard.press('Control+Enter')
        expect(page.locator('#wsLibrary')).to_be_hidden()
        expect(button('asset-0')).to_have_attribute('aria-label', '1 · 笔尖 a')
        click('undo')
        expect(page.locator('#wsMaterials [data-index]')).to_have_count(0)
        click('tab-shape')
        click('compare')
        first = button('pick-0')
        expect(first).to_be_enabled()
        settle()
        assert pixels(page, '[data-act=ws-pick-0] canvas')[0] > 0
        shot('compare')
        click('compareAgain')
        expect(first).to_be_enabled()
        click('pick-0')
        expect(page.locator('#wsCompare')).to_be_hidden()
        click('undo')
        settle()
        click('tips')
        expect(page.locator('#wsMaterials img')).to_have_count(2)
        expect(button('asset-0')).to_have_attribute('aria-pressed', 'true')
        button('asset-0').drag_to(button('asset-1'))
        settle()
        expect(button('asset-0')).to_have_attribute('aria-label', '1 · 笔尖 b')
        click('seq-copy')
        expect(page.locator('#wsMaterials img')).to_have_count(3)
        shot('sequence')
        click('asset-2')
        page.keyboard.press('Alt+ArrowLeft')
        settle()
        expect(button('asset-1')).to_have_attribute('aria-pressed', 'true')
        click('seq-isolate')
        expect(page.locator('#wsMaterials img')).to_have_count(1)
        click('undo')
        expect(page.locator('#wsMaterials img')).to_have_count(3)
        click('asset-1')
        page.keyboard.press('Delete')
        expect(page.locator('#wsMaterials img')).to_have_count(2)
        click('seq-reset')
        expect(button('asset-0')).to_have_attribute('aria-label', '1 · 笔尖 a')
        click('tab-pressure')
        expect(page.locator('#wsCurve')).to_be_visible()
        click('curveSoft')
        gesture('#wsCurve',(.42,.53),(.5,.38))
        page.locator('#wsFloor').focus()
        page.keyboard.press('ArrowRight')
        settle()
        shot('pressure')
        for source in ['tilt','velocity','random']:
            page.locator('#wsInputSource').select_option(source)
            if source == 'random':
                expect(page.locator('#wsCurve')).to_be_hidden()
                click('activeFX')
            else:
                click('curveFirm')
            if source == 'velocity':
                page.locator('#wsVelocity').focus()
                page.keyboard.press('ArrowRight')
                shot('velocity')
            page.locator('#wsFloor').focus()
            page.keyboard.press('End')
            expect(button('activeFX')).to_have_attribute('aria-pressed', 'true')
            settle()
        page.locator('#wsInputSource').select_option('pressure')
        click('dual')
        expect(page.locator('#ws-DualSize')).to_have_value('37')
        page.locator('[data-field=DualVerticalThicknes]').check()
        settle()
        page.locator('#ws-DualThickness').fill('62')
        page.locator('#ws-DualThickness').press('Tab')
        page.locator('[data-field=DualBrushCompositeMode]').select_option('6')
        settle()
        click('tab-correction')
        page.locator('[data-field=BrushInOutType]').select_option('1')
        expect(page.locator('#ws-BrushInRatio')).to_be_visible()
        page.locator('#ws-BrushInRatio').fill('42')
        page.locator('input[type=checkbox][data-taper=flow]').check()
        page.locator('input[type=number][data-taper=flow]').fill('17')
        page.locator('input[type=number][data-taper=flow]').press('Tab')
        settle()
        shot('taper')
        click('tab-shape')
        page.locator('#ws-BrushSize').fill('69')
        page.locator('#ws-BrushSize').press('Tab')
        page.locator('#wsName').fill('双笔尖 · 测试')
        settle()
        gesture('#paintCanvas',(.15,.28),(.82,.6))
        assert pixels(page, '#paintCanvas')[0] > 10
        click('save')
        expect(page.locator('#wsDirty')).to_have_text('已保存')
        click('export')
        expect(page.locator('#wsStatus')).to_contain_text('已导出')
        exports = folder / 'data/brush-workshop/exports'
        path, = exports.glob('*/*.sut')
        assert path.name == '双笔尖 · 测试.sut'
        with contextlib.closing(sqlite3.connect(':memory:')) as db:
            db.deserialize(path.read_bytes())
            assert db.execute('SELECT BrushSize,UseDualBrush FROM Variant LIMIT 1').fetchone() == (69,1)
            assert db.execute('SELECT DualVerticalThicknes,DualThickness,DualBrushCompositeMode,'
                              'BrushInOutType,BrushInRatio FROM Variant LIMIT 1').fetchone() == (1,62,6,1,42)
            blob = db.execute('SELECT BrushInOutTarget FROM Variant LIMIT 1').fetchone()[0]
            assert int.from_bytes(blob[40:44], 'big') == 1 and int.from_bytes(blob[44:48], 'big') == 17
            channel = db.execute('SELECT BrushSizeEffector FROM Variant LIMIT 1').fetchone()[0]
            assert int.from_bytes(channel[8:12], 'big') & 240 == 240
            assert int.from_bytes(channel[44:48], 'big') > 0
            assert db.execute('SELECT count(*) FROM MaterialFile').fetchone()[0] == 2
        # A dirty rectangle for a mixed dual tip is in sheet coordinates.
        # A misplaced patch must never erase the upper-left or undo a selection.
        click('tab-mix')
        page.locator('[data-field=BrushUseWaterColor2]').check()
        settle()
        page.evaluate("""()=>{
            const c=document.getElementById('paintCanvas'),g=c.getContext('2d')
            window.priorMixed=new Uint32Array(g.getImageData(0,0,c.width,c.height).data.buffer)
        }""")
        gesture('#paintCanvas',(.72,.72),(.89,.80))
        delta = """()=>{
            const c=document.getElementById('paintCanvas'),g=c.getContext('2d')
            const pix=new Uint32Array(g.getImageData(0,0,c.width,c.height).data.buffer)
            let inside=0, outside=0
            pix.forEach((v,i)=>{if(v!==window.priorMixed[i]){
                if(i%c.width>c.width*.5&&i>=c.width*c.height*.4)inside++
                else outside++
            }})
            return [inside,outside]
        }"""
        count, outside = page.evaluate(delta)
        assert count > 0 and outside == 0, (count, outside)
        page.locator('[data-act=paintUndo]').click()
        assert page.evaluate(delta) == [0,0]
        click('tab-shape')
        click('tip')
        click('capture')
        settle()
        assert pixels(page, '#wsTipCanvas')[0] > 0
        click('clear')
        gesture('#wsTipCanvas',(.2,.3),(.75,.8))
        settle()
        assert pixels(page, '#wsTipCanvas')[0] > 500
        expect(page.locator('#wsFormat')).to_have_text('ABR')
        click('undo')
        settle()
        assert not pixels(page, '#wsTipCanvas')[0]
        click('redo')
        settle()
        assert pixels(page, '#wsTipCanvas')[0] > 100
        load_file('image','tip.png')
        click('scatter')
        settle()
        shot('tip')
        click('png')
        expect(page.locator('#wsStatus')).to_contain_text('.png')
        click('export')
        expect(page.locator('#wsStatus')).to_contain_text('.abr')
        abr_file, = exports.glob('*/*.abr')
        assert abr_file.read_bytes().startswith(b'\0\6\0\1' + b'8BIMsamp')
        assert struct.unpack_from('>4iHB', abr_file.read_bytes(), 67) == (0,0,19,23,8,0)
        png_file, = exports.glob('*/*.png')
        assert struct.unpack_from('>II', png_file.read_bytes(), 16) == (23,19)
        original_tip = pixels(page, '#wsTipCanvas')
        load_file('import-base', abr_file)
        expect(page.locator('#wsStatus')).to_contain_text('ABR 基础参数')
        assert pixels(page, '#wsTipCanvas') == original_tip
        click('undo')
        settle()
        load_file('import-base', 'pair.abr')
        expect(page.locator('#wsSamples')).to_be_visible()
        expect(page.locator('#wsName')).to_have_value('甲')
        page.locator('#wsSamples').select_option('1')
        expect(page.locator('#wsName')).to_have_value('乙')
        expect(page.locator('#ws-BrushSize')).to_have_value('65')
        click('undo')
        expect(page.locator('#wsSamples')).to_have_value('0')
        click('undo')
        expect(page.locator('#wsSamples')).to_be_hidden()
        expect(page.locator('#wsName')).to_have_value('双笔尖 · 测试')
        load_file('image', 'pair.abr')
        expect(page.locator('#wsName')).to_have_value('双笔尖 · 测试')
        expect(page.locator('#wsSamples')).to_be_visible()
        click('undo')
        settle()
        assert pixels(page, '#wsTipCanvas') == original_tip
        click('save')
        expect(page.locator('#wsDirty')).to_have_text('已保存')
        load_file('link','one.sut')
        expect(page.locator('#wsFormat')).to_have_text('SUT')
        click('export')
        expect(page.locator('#wsStatus')).to_contain_text('已导出')
        assert len(list(exports.glob('*/*.sut'))) == 2
        click('group')
        expect(page.locator('#wsGroup')).to_be_visible()
        expect(page.locator('#wsMembers input:disabled')).to_have_count(1)
        page.locator('#wsMembers input:enabled').last.check()
        expect(page.locator('#wsGroupCount')).to_have_text('2 支')
        page.locator('#wsGroupName').fill('试画对比')
        shot('group')
        click('sutg')
        expect(page.locator('#wsStatus')).to_contain_text('试画对比.sutg')
        group, = exports.glob('*/*.sutg')
        with contextlib.closing(sqlite3.connect(':memory:')) as db:
            db.deserialize(group.read_bytes())
            assert db.execute('SELECT count(*) FROM Node').fetchone()[0] == 3
        load_file('import-base', group)
        expect(page.locator('#wsStatus')).to_contain_text('已载入 2 支笔刷')
        expect(page.locator('#ws-base option:checked')).to_contain_text('双笔尖 · 测试')
        click('new')
        expect(page.locator('#wsName')).to_have_value('自定义笔刷')
        page.locator('#wsVersions').select_option(index=1)
        expect(page.locator('#wsFormat')).to_have_text('ABR')
        expect(page.locator('#wsName')).to_have_value('双笔尖 · 测试')
        click('tab-shape')
        settle()
        for w,h in [(1050,700),(900,620),(700,620),(465,740)]:
            page.set_viewport_size(dict(width=w,height=h))
            settle()
            shot(str(w))
            if w < 1030:
                click('origins')
                expect(page.locator('#wsOrigins')).to_be_visible()
                page.keyboard.press('Escape')
            if w < 810:
                click('properties')
                expect(page.locator('#wsSettings')).to_be_visible()
                shot(str(w)+'-properties')
                page.keyboard.press('Escape')
            assert page.evaluate("""()=>[...document.querySelectorAll('.wsPane')]
                .filter(x=>x.offsetWidth).every(x=>x.scrollWidth<=x.clientWidth+1)"""), w
        assert page.locator('.wsPane button').evaluate_all("""els=>els.every(el=>
            el.getAttribute('aria-label') && el.dataset.tip && !el.textContent.trim() &&
            el.querySelector('svg path')?.getAttribute('d')!=='undefined')""")
        click('close')
        expect(page.locator('#wsBar')).to_be_hidden()
        page.set_viewport_size(dict(width=1280,height=800))
        page.keyboard.press('Control+Shift+b')
        expect(page.locator('#wsBar')).to_be_visible()
        if not local:
            click('new')
            # Drop both sources together as one undoable operation.
            page.evaluate("""()=>{
                const elem=document.createElement('input')
                elem.type='file';elem.multiple=true;elem.id='testSources'
                document.body.append(elem)
            }""")
            page.locator('#testSources').set_input_files([folder/'one.sut',folder/'two.sut'])
            page.locator('#testSources').evaluate("""elem=>{
                const transfer=new DataTransfer()
                for(const file of elem.files)transfer.items.add(file)
                document.getElementById('paintPanel').dispatchEvent(new DragEvent('drop',{
                    bubbles:true,cancelable:true,dataTransfer:transfer}))
                elem.remove()
            }""")
            expect(page.locator('#wsName')).to_have_value('测试 a × 测试 b')
            expect(page.locator('#ws-partner option:checked')).to_contain_text('测试 b')
            expect(page.locator('#wsSources canvas')).to_have_count(2)
            page.wait_for_function("""()=>[...document.querySelectorAll('#wsSources canvas')].every(c=>
                c.width!==300&&c.getContext('2d').getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v))""")
            click('undo')
            expect(page.locator('#wsName')).to_have_value('自定义笔刷')
            click('redo')
            expect(page.locator('#wsName')).to_have_value('测试 a × 测试 b')
            click('tips')
            expect(page.locator('#wsMaterials img')).to_have_count(2)
            click('seq-copy')
            expect(page.locator('#wsMaterials img')).to_have_count(3)
            page.locator('#wsName').fill('一次杂交')
            click('save')
            expect(page.locator('#wsDirty')).to_have_text('已保存')
            project = page.locator('#wsVersions').input_value()
            assert project
            click('new')
            page.locator('#ws-partner').select_option('project:'+project)
            expect(page.locator('#ws-partner option:checked')).to_contain_text('一次杂交')
            click('dual')
            expect(page.locator('#wsMaterials img')).to_have_count(3)
            page.locator('#wsName').fill('二次杂交')
            shot('descendant')
            click('export')
            expect(page.locator('#wsStatus')).to_contain_text('二次杂交.sut')
            derived, = exports.glob('*/二次杂交.sut')
            with contextlib.closing(sqlite3.connect(':memory:')) as db:
                db.deserialize(derived.read_bytes())
                assert db.execute('SELECT UseDualBrush, DualSize FROM Variant LIMIT 1').fetchone()==(1,44.)
                assert db.execute('SELECT count(*) FROM MaterialFile').fetchone()[0]==2
            click('new')
            click('tab-shape')
            load_file('import-base','sync.sut')
            expect(page.locator('#ws-BrushSize')).to_have_value('51')
            page.locator('#paintCanvas').focus()
            page.keyboard.press(']')
            expect(page.locator('#ws-BrushSize')).to_have_value('60')
            settle()
            # The native case has hidden particle flags enabled. Linked
            # values follow the size even while spray or dual is disabled.
            page.locator('#wsName').fill('等比联动')
            click('export')
            expect(page.locator('#wsStatus')).to_contain_text('等比联动.sut')
            linked, = exports.glob('*/等比联动.sut')
            with contextlib.closing(sqlite3.connect(':memory:')) as db:
                db.deserialize(linked.read_bytes())
                fields = db.execute('SELECT BrushSize, BrushSpraySize, DualSize, DualSpraySize '
                                    'FROM Variant ORDER BY VariantID').fetchall()
                for values in fields:
                    assert max(abs(v-u*60/51) for v,u in zip(values,[51,7,23,9])) < 1e-10, fields
            page.locator('[data-act=paintReset]').click()
            expect(page.locator('#ws-BrushSize')).to_have_value('51')
            click('tab-stroke')
            expect(page.locator('[data-field=BrushRibbon]')).to_be_disabled()
            click('tab-correction')
            post = page.locator('[data-field=BrushUseRevision]')
            post.check()
            settle()
            expect(post).to_be_focused()
            click('tab-stroke')
            expect(page.locator('[data-field=BrushContinuousPlot]')).to_be_disabled()
            click('tab-shape')
            units = page.locator('[data-field=BrushSizeUnit]')
            units.focus()
            units.select_option('2')
            expect(page.locator('#ws-BrushSize')).to_have_value('5.1')
            expect(units).to_be_focused()
            page.locator('#ws-previewDpi').fill('508')
            page.locator('#ws-previewDpi').press('Tab')
            expect(page.locator('#paintSize')).to_have_value('102')
            page.locator('#wsName').fill('毫米联动')
            click('export')
            expect(page.locator('#wsStatus')).to_contain_text('毫米联动.sut')
            metric, = exports.glob('*/毫米联动.sut')
            with contextlib.closing(sqlite3.connect(':memory:')) as db:
                db.deserialize(metric.read_bytes())
                assert db.execute('SELECT BrushSize, BrushSizeUnit, BrushUseRevision FROM Variant '
                                  'LIMIT 1').fetchone() == (5.1,2,1)
            click('new')
            click('tab-shape')
            composite = page.locator('[data-field=CompositeMode]')
            expect(composite.locator('option')).to_have_count(33)
            composite.select_option('2')
            settle()
            click('tab-mix')
            page.locator('[data-field=BrushUseWaterColor2]').check()
            settle()
            click('tab-shape')
            expect(composite).to_be_disabled()
            expect(composite).to_have_value('2')
            click('undo')
            settle()
            expect(composite).to_be_enabled()
            click('tip')
            # Pasting into the editor preserves transparent margins until an explicit crop.
            page.locator('#wsTipCanvas').evaluate("""async (canvas, bytes) => {
                const transfer = new DataTransfer()
                transfer.items.add(new File([new Uint8Array(bytes)],'tip.png',{type:'image/png'}))
                canvas.dispatchEvent(new ClipboardEvent('paste',{clipboardData:transfer,bubbles:true,cancelable:true}))
            }""", list((folder / 'tip.png').read_bytes()))
            expect(button('trim')).to_be_enabled()
            settle()
            before_trim = pixels(page, '#wsTipCanvas')
            click('trim')
            settle()
            assert pixels(page, '#wsTipCanvas') != before_trim
            click('undo')
            settle()
            assert pixels(page, '#wsTipCanvas') == before_trim
            click('redo')
            settle()
            page.locator('#wsName').fill('裁切笔尖')
            click('png')
            expect(page.locator('#wsStatus')).to_contain_text('裁切笔尖.png')
            cropped, = exports.glob('*/裁切笔尖.png')
            assert struct.unpack_from('>II', cropped.read_bytes(), 16) == (18,13)
            click('export')
            expect(page.locator('#wsStatus')).to_contain_text('裁切笔尖.abr')
            sampled, = exports.glob('*/裁切笔尖.abr')
            assert struct.unpack_from('>4iHB', sampled.read_bytes(), 67) == (0,0,13,18,8,0)
        click('close')
        assert hashlib.sha256((folder / 'sample.todb').read_bytes()).hexdigest() == before
        assert not (folder / 'data/draft.json').exists()
        assert not errors, errors
    except BaseException:
        print('ERRORS', errors[:12], page.locator('#wsStatus').all_text_contents(), flush=True)
        shot('failure')
        raise


def run_packaged():
    """Use the actual archive layout, without imports from the source checkout."""
    sys.path.insert(0, str(ROOT))
    import updater
    from tools import package_portable as package

    if QA.is_symlink() or QA.is_junction():
        raise RuntimeError('Refusing redirected test folder')
    QA.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=QA, prefix='workshop-portable-') as folder:
        feed = json.loads((package.DIST / package.FEED_NAME).read_bytes())
        candidate = updater.select_release([feed], '0.0.0', 'portable')
        assert candidate['version'] == package.VERSION
        root = Path(folder) / 'app'
        updater.verify_package(package.DIST / package.ZIP_NAME, candidate, root)
        tests = root / 'tests'
        tests.mkdir()
        checks = ['workshop_ui_smoke.py', 'workshop_color_smoke.py', 'brush_native_smoke.py',
                  'correction_smoke.py']
        for name in [*checks, 'test_workshop.py', 'test_layout.py']:
            shutil.copyfile(ROOT / 'tests' / name, tests / name)
        assert not (root / 'brushworkshop').exists()
        assert (root / '.runtime/brushworkshop/workshop.js').is_file()
        for name in checks:
            subprocess.run([sys.executable, '-B', '-X', 'utf8', tests / name], cwd=root, check=True)
        print('PASS packaged workshop', package.VERSION)


def main():
    from playwright.sync_api import sync_playwright
    local = '--local' in sys.argv
    with sandbox(local) as (folder, url), sync_playwright() as driver:
        browser = driver.chromium.launch(channel='msedge', headless=True, args=['--disable-background-networking'])
        try:
            page = browser.new_page(viewport=dict(width=1350,height=850), device_scale_factor=1)
            run(page, folder, url, local)
            if not local:
                with sandbox(False, empty=True) as (empty, missing):
                    offline = browser.new_page(viewport=dict(width=1250, height=750))
                    errors = []
                    offline.on('pageerror', lambda err: errors.append(str(err)))
                    offline.goto(missing)
                    offline.locator('#bar [data-act=workshop]').click()
                    offline.locator('#ws-BrushSize').wait_for()
                    offline.locator('#wsName').fill('独立圆笔')
                    offline.locator('[data-act=ws-save]').click()
                    offline.locator('#wsDirty').get_by_text('已保存').wait_for()
                    offline.locator('[data-act=ws-export]').click()
                    offline.locator('#wsStatus').get_by_text('已导出').wait_for()
                    native, = (empty / 'data/brush-workshop/exports').glob('*/*.sut')
                    assert native.name == '独立圆笔.sut'
                    offline.locator('[data-act=ws-close]').click()
                    assert not errors, errors
                    offline.close()
        finally:
            browser.close()
    print('PASS workshop: import, hybrid groups, dual tips, pressure, pad, undo, revision snapshots, exports, narrow layouts')


if __name__ == '__main__':
    if '--portable' in sys.argv:
        run_packaged()
    elif '--serve' in sys.argv:
        serve(Path(sys.argv[2]), '--local' in sys.argv)
    else:
        main()
