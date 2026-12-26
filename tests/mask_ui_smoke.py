"""Quick-mask isolation, layer thumbnails and the selection launcher's soft edges."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    add("through", "eraser", size=30, eraser=True, eraseAll=True)
    add("light", "lightTable", light=dict(rotate=False, pivot=False, touch=2))
    add("timeline", "timeline", timeline=dict(forward=True, rightNext=True))


def exercise(a):
    page, stroke, tool, button, press, pixel = a.page, a.stroke, a.tool, a.button, a.press, a.pixel

    def thumb(i, *mod):
        a.layers()
        page.locator(f"#padLayers [data-act=paintLayer{i}]").click(modifiers=["Control", *mod])
        a.ready()
        expect(page.locator("#padLayers")).not_to_be_visible()

    def accept():
        press("q")
        expect(button("Quick")).to_have_attribute("aria-pressed","false")

    tool("pen")
    a.color(a.blue)
    stroke((.16,.4),(.77,.4))
    base=a.snap()
    assert a.canvas.evaluate("""(c,rgb)=>{
        const x=Math.round(c.width*.17),w=Math.round(c.width*.57)
        const p=c.getContext('2d').getImageData(x,Math.round(c.height*.4),w,1).data
        return p.every((v,i)=>v===rgb[i%4])
    }""",a.b), "Repeated opaque dabs left color seams in a solid stroke"
    press("q")
    assert a.blank()
    expect(button("Layers")).to_be_disabled()
    stroke((.22,.18),(.22,.66))
    stripe=a.snap()
    assert pixel(.22,.25)[3]
    tool("through")
    stroke((.22,.4))
    assert not pixel(.22,.4)[3]
    a.audit("pad-quick")
    a.undo()
    assert a.snap()==stripe
    press("Control+y")
    assert not pixel(.22,.4)[3]
    accept()
    assert a.snap()==base and a.edges.is_visible()
    a.color(a.red)
    press("Alt+Delete")
    assert pixel(.22,.31)==a.r and pixel(.22,.4)==a.b
    a.undo()
    assert a.snap()==base
    a.undo()
    assert not a.edges.is_visible() and a.snap()==base
    press("Control+y")
    assert a.edges.is_visible()
    press("q")
    assert pixel(.22,.31)[3] and not pixel(.22,.4)[3]
    press("Delete")
    assert a.blank()
    press("Escape")
    assert a.edges.is_visible() and a.snap()==base
    press("Control+d")
    print("PASS quick-mask brush, through eraser, local undo, redo, accept and cancel", flush=True)

    a.add()
    thumb(0)
    assert a.blank() and a.edges.is_visible()
    press("Alt+Delete")
    assert pixel(.43,.4)==a.r and not pixel(.5,.22)[3]
    a.undo()
    press("Control+d")
    tool("rect")
    stroke((.32,.2),(.58,.67))
    thumb(0,"Alt","Shift")
    press("Alt+Delete")
    assert pixel(.4,.4)==a.r and not pixel(.25,.4)[3] and not pixel(.48,.3)[3]
    a.clear()
    tool("rect")
    stroke((.32,.2),(.58,.67))
    a.settings()
    button("BlurMask").click()
    press("Alt+Delete")
    assert pixel(.46,.4)==a.r and 0<pixel(.32,.4)[3]<255
    assert not pixel(.18,.4)[3]
    a.undo()
    a.undo()
    a.button("SelectionTone").click()
    assert a.count()==3
    a.undo()
    assert a.count()==2 and a.blank()
    a.settings()
    a.options.locator("[data-act=paintQuick]").click()
    expect(a.canvas).not_to_have_attribute("aria-busy","true")
    expect(button("Quick")).to_have_attribute("aria-pressed","true")
    assert pixel(.42,.4)[3] and not pixel(.25,.4)[3]
    tool("bucket")
    stroke((.04,.8))
    accept()
    assert a.blank()
    press("Alt+Delete")
    assert pixel(.42,.4)==a.r and pixel(.25,.4)==a.r
    a.clear()
    print("PASS layer alpha and intersection, soft border, new tone and quick-mask fill", flush=True)

    press("Alt+[")
    assert a.snap()==base
    press("Alt+]")
    assert a.blank()
    tool("pen")
    stroke((.25,.4),keys=("Control","Shift"))
    assert a.snap()==base
    press("Alt+]")
    tool("rect")
    stroke((.32,.2),(.58,.67))
    tool("auto")
    stroke((.49,.4),keys=("Control",))
    press("Alt+Delete")
    assert pixel(.4,.4)==a.r and not pixel(.45,.25)[3] and pixel(.18,.4)==a.r
    a.clear()
    tool("timeline")
    a.settings()
    button("AddCel").click()
    expect(page.locator("#padFrames output")).to_have_text("2 / 2")
    stroke((.3,.42),keys=("Alt",))
    expect(page.locator("#padFrames output")).to_have_text("1 / 2")
    assert a.blank()
    press("Alt+[")
    tool("light")
    a.settings()
    button("RegisterLight").click()
    page.keyboard.press("Escape")
    light=page.locator("#paintLight")
    stroke((.41,.4),keys=("Control",))
    stroke((.62,.4),(.41,.74),keys=("Alt",))
    assert pixel(.41,.57,light)[3] and a.snap()==base
    print("PASS Ctrl-click wand scope, layer shortcuts, temporary timeline reversal and pivot rotation",flush=True)


if __name__ == "__main__":
    main(configure,exercise)
