"""Headless vector-layer creation, corrective gestures, and eraser semantics."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    add("bluePen","brush",size=6, pressure=dict(size=[[0,.1],[1,1]]))
    add("through","eraser",size=24,eraser=True,eraseAll=True)
    add("control","vector",vector=dict(mode="control",point=1,allLayers=True))
    add("pinch","vector",vector=dict(mode="pinch",radius=45,strength=10,fix=0,pressure=True,allLayers=True))
    add("simplify","vector",size=30,vector=dict(mode="simplify",smooth=True,tolerance=20,whole=True))
    add("connect","vector",size=34,vector=dict(mode="connect",link=15,different=False))
    add("width","vector",size=24,vector=dict(mode="width",whole=False,widthMode=0,widths=[14,3,1.5,.6,8]))
    add("redraw","vector",size=12,vector=dict(mode="redraw",fix=0,allLayers=True))
    add("redrawWidth","vector",size=26,vector=dict(mode="redrawWidth"))
    for mode in range(3):
        add("erase"+str(mode),"eraser",size=16,eraser=True,eraseVector=mode,eraseReferAll=True)


def exercise(a):
    tool, stroke, pixel, undo=a.tool, a.stroke, a.pixel, a.undo
    def size_at(x):
        return a.canvas.evaluate("""(c,x)=>{
            const data=c.getContext('2d').getImageData(c.width*x,0,1,c.height).data
            let n=0;for(let i=3;i<data.length;i+=4)if(data[i]>160)n++
            return n
        }""",x)
    def retained():
        a.layers()
        expect(a.page.locator("#padLayers .active .layerPick")).to_have_attribute("aria-label","矢量图层 2")
        a.page.keyboard.press("Escape")
    tool("control")
    stroke((.22,.26),(.5,.6))
    assert a.blank() and a.count()==1
    a.settings()
    a.options.locator("[data-act=paintVectorLayer]").click()
    assert a.count()==2
    retained()
    for key in ("pinch","simplify","connect","width","redraw","redrawWidth"):
        tool(key)
        a.settings()
        a.page.keyboard.press("Escape")
    tool("bluePen")
    a.color(a.blue)
    stroke((.12,.4),(.88,.4))
    original=a.snap()
    assert size_at(.38)>=4
    retained()
    tool("control")
    stroke((.5,.4),(.5,.68))
    assert pixel(.5,.68)[3] and not pixel(.5,.40)[3]
    assert pixel(.12,.4)[3] and pixel(.88,.4)[3]
    undo()
    assert a.snap()==original
    tool("pinch")
    stroke((.50,.4),(.50,.58))
    assert pixel(.5,.58)[3] and not pixel(.50,.4)[3] and pixel(.2,.4)[3]
    a.audit("pad-pinch")
    undo()
    assert a.snap()==original
    tool("redraw")
    stroke((.26,.4),(.32,.28),(.54,.23),(.70,.4))
    assert pixel(.54,.23)[3] and not pixel(.54,.4)[3] and pixel(.79,.4)[3]
    undo()
    assert a.snap()==original
    tool("width")
    stroke((.53,.4))
    assert size_at(.53)>2*size_at(.18)
    undo()
    assert a.snap()==original
    a.settings()
    a.options.locator("[data-act=paintOptWholeLine]").click()
    a.page.keyboard.press("Escape")
    stroke((.53,.4))
    assert size_at(.18)>14 and size_at(.53)==size_at(.18)
    undo()
    tool("redrawWidth")
    stroke((.32,.4),(.67,.4))
    assert size_at(.46)>size_at(.78)*3
    a.audit("pad-line-width")
    undo()
    assert a.snap()==original
    retained()
    print("PASS editable line, control point, pinch, redraw, local and whole line width",flush=True)

    a.clear()
    tool("bluePen")
    stroke((.12,.46),(.25,.46),(.255,.469),(.265,.45),(.28,.467),(.29,.458),(.7,.46))
    jagged=a.snap()
    tool("simplify")
    stroke((.3,.46))
    assert a.snap()!=jagged and pixel(.55,.46)[3]
    undo()
    assert a.snap()==jagged
    a.clear()
    tool("bluePen")
    stroke((.12,.4),(.48,.4))
    stroke((.52,.4),(.84,.4))
    before=a.snap()
    assert not pixel(.5,.4)[3]
    tool("connect")
    stroke((.465,.4),(.535,.4))
    assert pixel(.5,.4)[3] and pixel(.7,.4)[3]
    undo()
    assert a.snap()==before
    print("PASS simplification and joining endpoints without editing adjacent lines",flush=True)
    a.clear()
    tool("line")
    stroke((.09,.5),(.92,.5))
    stroke((.31,.2),(.31,.78))
    stroke((.7,.2),(.7,.78))
    grid=a.snap()
    for key in ("erase0","erase1","erase2"):
        tool(key)
        stroke((.5,.5))
        assert pixel(.5,.5)[3]==0 and pixel(.31,.35)[3] and pixel(.7,.67)[3]
        if key=="erase0":
            assert pixel(.44,.5)[3] and pixel(.59,.5)[3]
        else:
            assert not pixel(.44,.5)[3] and not pixel(.59,.5)[3]
        assert bool(pixel(.18,.50)[3])==(key!="erase2")
        if key=="erase1":
            a.audit("pad-vector-erase")
        undo()
        assert a.snap()==grid
    retained()
    print("PASS vector erase contact, intersection and whole-line modes",flush=True)
    tool("move")
    stroke((.5,.5),(.50,.61))
    retained()
    undo()
    assert a.snap()==grid
    a.add()
    tool("bluePen")
    stroke((.5,.15),(.5,.8))
    crossed=a.snap()
    below=a.page.locator("#paintBelow")
    assert pixel(.5,.5)[3] and pixel(.5,.5,below)[3]
    tool("through")
    stroke((.5,.5))
    assert not pixel(.5,.5)[3] and not pixel(.5,.5,below)[3]
    undo()
    assert a.snap()==crossed and pixel(.5,.5,below)[3]
    a.choose(1)
    retained()
    assert a.snap()==grid
    print("PASS model-preserving layer move, through-layer erase and atomic undo",flush=True)


if __name__=="__main__":
    main(configure,exercise)
