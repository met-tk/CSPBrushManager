"""Selection and layer scale/rotate, soft clipping, cancel and single-step undo."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    add("vcheck","vector",vector=dict(mode="control",point=1))


def exercise(a):
    page, press, tool, stroke, pixel = a.page, a.press, a.tool, a.stroke, a.pixel
    bar=page.locator("#padTransform")
    def begin():
        press("Control+t")
        expect(bar).to_be_visible()
        assert not a.edges.is_visible()
        assert bar.locator("button").evaluate_all("""buttons=>buttons.every(
            b=>b.ariaLabel&&b.dataset.tip&&!b.textContent.trim()&&b.querySelector('svg path')&&!b.innerHTML.includes('undefined'))""")
    def area():
        return a.edges.evaluate("""c=>{
            const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data
            let l=c.width,r=0,t=c.height,b=0
            for(let i=0;i<a.length;i+=4)if(a[i+3]){
                const x=(i/4)%c.width,y=Math.floor((i/4)/c.width)
                l=Math.min(x,l);r=Math.max(x,r);t=Math.min(y,t);b=Math.max(y,b)
            }
            return [l/c.width,t/c.height,r/c.width,b/c.height]
        }""")

    tool("rect")
    a.color(a.red)
    stroke((.19,.22),(.33,.44))
    press("Alt+Delete")
    press("Control+d")
    a.color(a.blue)
    stroke((.73,.24),(.86,.45))
    press("Alt+Delete")
    press("Control+d")
    original=a.snap()
    stroke((.13,.17),(.48,.58))
    start=area()
    a.button("ScaleRotate").click()
    expect(bar).to_be_visible()
    stroke((.25,.28),(.48,.58))
    assert pixel(.44,.6)==a.r and not pixel(.25,.29)[3] and pixel(.81,.32)==a.b
    a.audit("pad-transform")
    press("Escape")
    expect(bar).not_to_be_visible()
    assert a.snap()==original and area()==start
    begin()
    stroke((.25,.28),(.48,.58))
    press("Enter")
    assert pixel(.44,.6)==a.r and area()[0]>.33 and pixel(.81,.32)==a.b
    moved=a.snap()
    a.undo()
    assert a.snap()==original and area()==start
    press("Control+y")
    assert a.snap()==moved
    a.undo()
    begin()
    stroke((.48,.58),(.68,.85))
    a.button("TransformApply").click()
    assert pixel(.41,.57)==a.r and pixel(.81,.32)==a.b
    assert area()[2]>.65 and area()[3]>.8
    a.undo()
    assert a.snap()==original and area()==start
    begin()
    a.button("TransformFlipX").click()
    assert pixel(.39,.3)==a.r and not pixel(.22,.3)[3]
    a.button("TransformReset").click()
    assert a.snap()==original
    a.button("TransformMask").click()
    stroke((.21,.25),(.51,.45))
    press("Enter")
    assert a.snap()==original and area()[0]>.4
    a.undo()
    assert area()==start
    begin()
    stroke((.57,.375),(.305,.8),keys=("Shift",))
    press("Enter")
    rotated=area()
    assert rotated[2]-rotated[0]<.30 and rotated[3]-rotated[1]>.48, rotated
    assert pixel(.81,.32)==a.b and a.snap()!=original
    a.undo()
    assert a.snap()==original and area()==start
    begin()
    press("Shift+ArrowRight")
    press("Enter")
    assert a.snap()!=original
    a.undo()
    assert a.snap()==original
    print("PASS selection move, scale, rotation, flip, boundary-only transform, cancel, mask and pixel undo",flush=True)

    press("Control+d")
    begin()
    expect(a.button("TransformMask")).to_be_disabled()
    a.button("TransformFlipY").click()
    a.button("TransformCancel").click()
    assert a.snap()==original and not a.edges.is_visible()
    begin()
    stroke((.26,.29),(.26,.46))
    page.mouse.dblclick(*a.xy(.26,.46))
    a.ready()
    expect(bar).not_to_be_visible()
    assert pixel(.25,.5)==a.r and not pixel(.81,.26)[3]
    a.undo()
    assert a.snap()==original
    a.layers()
    a.button("VectorLayer").click()
    close=page.keyboard.press
    close("Escape")
    tool("line")
    stroke((.21,.3),(.66,.3))
    original_line=a.snap()
    begin()
    press("Shift+ArrowDown")
    press("Enter")
    assert a.snap()!=original_line
    a.layers()
    expect(page.locator("#padLayers .active .layerPick")).to_have_attribute("aria-label","矢量图层 2")
    close("Escape")
    a.undo()
    assert a.snap()==original_line
    tool("rect")
    stroke((.29,.42),(.7,.7))
    begin()
    stroke((.33,.46),(.44,.5))
    tool("pen")
    assert a.snap()==original_line and not bar.is_visible()
    print("PASS whole-layer bounds, double-click confirmation, vector retention and tool-switch cancellation",flush=True)


if __name__=="__main__":
    main(configure,exercise)
