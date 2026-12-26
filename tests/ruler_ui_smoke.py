"""Ruler overlays, reference strokes, undo, symmetry and grid behavior in Edge."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    for name in ["line","pen","guide","parallel","figure","curve","radial","concentric","symmetry","perspective"]:
        add(name+"Rule","ruler",input="path" if name=="curve" else name,selectShape="ellipse",
            ruler=dict(kind=name,local=name!="guide",number=2,reflect=True,rotate=name=="concentric"),
            poly=dict(kind=1,close=False),geometry=dict())
    add("grid","moveGrid")
    add("unsnapped","brush",snap=False,size=5)
    add("ink","brush",snap=True,size=5)
    add("bucketSym","fill",snapSymmetry=True,fill=dict(connected=True,margin=0,antiAlias=False))
    add("wandSym","autoSelect",snapSymmetry=True,selection=dict(mode=0),fill=dict(connected=True,margin=0,antiAlias=False))


def exercise(a):
    tool,stroke,pixel,undo,press=a.tool,a.stroke,a.pixel,a.undo,a.press
    marks=a.page.locator("#paintRulers")
    a.color(a.blue)
    tool("lineRule")
    stroke((.10,.42),(.88,.42))
    expect(marks).to_be_visible()
    assert a.blank()
    tool("ink")
    stroke((.18,.423),(.28,.32),(.77,.57))
    assert pixel(.45,.42)[3] and pixel(.28,.32)[3]==0
    undo()
    assert a.blank()
    press("Control+1")
    stroke((.18,.423),(.3,.26),(.72,.21))
    assert pixel(.3,.26)[3] and pixel(.30,.42)[3]==0
    undo()
    press("Control+1")
    tool("unsnapped")
    stroke((.18,.423),(.3,.26),(.72,.21))
    assert pixel(.3,.26)[3]
    undo()
    a.add()
    expect(marks).to_be_hidden()
    undo()
    expect(marks).to_be_visible()
    undo()
    expect(marks).to_be_hidden()
    print("PASS ordinary ruler snapping, disabled brush, local scope and undo",flush=True)

    tool("parallelRule")
    stroke((.12,.15),(.68,.15))
    tool("ink")
    stroke((.13,.49),(.5,.36),(.76,.79))
    assert pixel(.5,.49)[3] and pixel(.5,.36)[3]==0
    undo()
    undo()
    tool("guideRule")
    stroke((.25,.1),(.26,.74))
    a.add()
    expect(marks).to_be_visible()
    tool("ink")
    stroke((.25,.21),(.37,.71))
    assert pixel(.25,.57)[3] and pixel(.37,.7)[3]==0
    undo()
    undo()
    undo()
    tool("figureRule")
    stroke((.18,.2),(.82,.8))
    tool("ink")
    stroke((.50,.2),(.58,.22),(.66,.24),(.74,.3),(.82,.5))
    assert pixel(.5,.2)[3] and not pixel(.5,.46)[3]
    undo()
    undo()
    tool("curveRule")
    for p in [(.1,.52),(.4,.33),(.7,.60)]:
        stroke(p)
    press("Enter")
    expect(marks).to_be_visible()
    assert a.blank()
    undo()
    tool("penRule")
    stroke((.15,.21),(.5,.65),(.8,.33))
    expect(marks).to_be_visible()
    undo()
    print("PASS parallel, guide, shape, curve and pen rulers",flush=True)

    tool("symmetryRule")
    stroke((.5,.25),(.5,.8))
    tool("ink")
    stroke((.23,.32),(.23,.49))
    assert pixel(.23,.4)[3] and pixel(.77,.4)[3]
    undo()
    press("Control+2")
    stroke((.23,.32),(.23,.49))
    assert pixel(.23,.4)[3] and not pixel(.77,.4)[3]
    undo()
    press("Control+2")
    tool("box")
    stroke((.13,.22),(.36,.72))
    assert pixel(.13,.48)[3] and pixel(.87,.48)[3]
    tool("bucketSym")
    a.color(a.red)
    stroke((.21,.45))
    assert pixel(.21,.45)==pixel(.79,.45)==a.r and not pixel(.5,.45)[3]
    a.audit("pad-symmetry")
    undo()
    tool("wandSym")
    stroke((.21,.45))
    press("Alt+Delete")
    assert pixel(.21,.45)==pixel(.79,.45)==a.r and not pixel(.5,.45)[3]
    undo()
    undo()
    undo()
    undo()
    assert a.blank() and not marks.is_visible()
    print("PASS reflected strokes and symmetric seed regions for fill and magic wand",flush=True)

    tool("perspectiveRule")
    stroke((.1,.12),(.5,.5))
    assert a.blank() and marks.is_visible()
    press("Escape")
    expect(marks).to_be_hidden()
    stroke((.1,.12),(.5,.5))
    stroke((.1,.88),(.5,.5))
    expect(marks).to_be_visible()
    tool("ink")
    stroke((.1,.12),(.29,.31),(.6,.68))
    assert pixel(.5,.5)[3] and not pixel(.5,.6)[3]
    a.audit("pad-perspective")
    undo()
    undo()
    tool("concentricRule")
    stroke((.5,.4),(.65,.63))
    stroke((.65,.63))
    expect(marks).to_be_visible()
    assert a.blank()
    undo()
    tool("radialRule")
    stroke((.5,.5))
    expect(marks).to_be_visible()
    undo()
    print("PASS two-guide perspective, cancel, concentric and radial rulers",flush=True)

    tool("grid")
    stroke((.1,.13),(.25,.26))
    expect(marks).to_be_visible()
    assert a.blank()
    a.button("Rulers").click()
    expect(marks).to_be_hidden()
    a.button("Rulers").click()
    expect(marks).to_be_visible()
    tool("ink")
    press("Control+3")
    stroke((.2,.2),(.45,.47))
    assert not a.blank()
    undo()
    assert a.blank()
    print("PASS grid, reposition, display toggle and snap",flush=True)


if __name__=="__main__":
    main(configure,exercise)
