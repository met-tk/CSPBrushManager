"""Vector color jitter and deterministic edits on the isolated pad fixture."""
from area_ui_smoke import main


def configure(add):
    add("control", "vector", vector=dict(mode="control", point=1, allLayers=True))
    add("width", "vector", size=16, vector=dict(mode="width", whole=True, widthMode=0,
                                               widths=[8, 3, 1.5, .6, 8]))
    add("object", "object")
    add("shift", "brush", jitter=dict(tip=[120, 0, 0, 0], target=1))
    add("two", "brush", mixPerceptual=False, jitter=dict(tip=[120, 0, 0, 50], target=0))
    add("tip", "brush", spacing=.5, jitter=dict(tip=[180, 0, 0, 0], target=1),
        dynamics=dict(hue=dict(random=-1)))
    add("stroke", "brush", jitter=dict(stroke=[180, 0, 0, 0], target=1))
    add("pressure", "brush", jitter=dict(tip=[120, 0, 0, 0], target=1),
        pressure=dict(hue=[[0, 0], [1, 1]]))


def exercise(a):
    def row(y, layer=None):
        return (layer or a.canvas).evaluate("""(c,y)=>{
            const data=c.getContext('2d').getImageData(Math.floor(.2*c.width),Math.floor(y*c.height),
                Math.floor(.6*c.width),1).data
            const result=[]
            for(let i=0;i<data.length;i+=4)if(data[i+3]===255)
                result.push(data[i]*65536+data[i+1]*256+data[i+2])
            return result
        }""", y)

    def line(y):
        a.stroke((.12, y), (.88, y))

    a.tool("control")
    a.settings()
    a.options.locator('[data-act="paintVectorLayer"]').click()
    assert a.count() == 2
    a.color(a.blue)
    a.press("x")
    a.color(a.red)
    a.tool("shift")
    line(.14)
    assert a.pixel(.5, .14) == [59, 217, 59, 255]
    a.tool("two")
    line(.32)
    # Red and blue each rotate by 120 degrees before a 50% RGB blend.
    assert a.pixel(.5, .32) == [138, 128, 79, 255], a.pixel(.5, .32)
    a.tool("tip")
    a.page.mouse.move(*a.xy(.12, .5))
    a.page.mouse.down()
    a.page.mouse.move(*a.xy(.88, .5), steps=7)
    a.ready()
    preview = row(.5, a.page.locator("#paintGuide"))
    a.page.mouse.up()
    a.ready()
    original = row(.5)
    assert len(set(original)) > 8 and preview == original
    a.color(a.blue)
    a.press("x")
    a.color("#f2cc2e")
    a.tool("width")
    before = a.snap()
    a.stroke((.5, .14))
    assert a.snap() != before
    assert row(.5) == original and a.pixel(.5, .32) == [138, 128, 79, 255]
    a.undo()
    assert a.snap() == before
    a.tool("object")
    a.stroke((.5, .5), (.5, .73))
    assert row(.73) == original and not row(.5)
    a.undo()
    assert a.snap() == before
    print("PASS vector hue, two-color blending and stable tip jitter on preview, edit, move and undo")

    a.clear()
    a.color(a.red)
    a.tool("stroke")
    colors = set()
    for y in (.14, .33, .52, .71):
        line(y)
        values = set(row(y))
        assert len(values) == 1
        colors.update(values)
    assert len(colors) > 1
    a.tool("control")
    keep = row(.33)
    a.stroke((.5, .33), (.5, .44))
    assert a.pixel(.5, .44)[3] == 255 and not a.pixel(.5, .33)[3]
    assert set(row(.44)) == set(keep)
    a.undo()
    assert row(.33) == keep
    print("PASS one color per vector stroke, retained through control-point editing")

    a.clear()
    a.tool("pressure")
    a.canvas.evaluate("""c=>{
        const box=document.getElementById('paintPaper').getBoundingClientRect()
        const send=(type,x,p)=>c.dispatchEvent(new PointerEvent(type,{
            bubbles:true,pointerType:'pen',pointerId:74,button:0,buttons:p?1:0,pressure:p,
            clientX:box.left+x*box.width,clientY:box.top+.5*box.height}))
        send('pointerdown',.12,.05)
        send('pointermove',.36,.05)
        send('pointermove',.48,1)
        send('pointermove',.62,1)
        send('pointermove',.75,.05)
        send('pointermove',.88,.05)
        send('pointerup',.88,0)
    }""")
    a.ready()
    assert a.pixel(.54, .5) == [59, 217, 59, 255]
    assert a.pixel(.24, .5)[0] == a.pixel(.82, .5)[0] == 217
    print("PASS straight vector stroke retains pressure-driven hue at constant width")


if __name__ == "__main__":
    main(configure, exercise)
