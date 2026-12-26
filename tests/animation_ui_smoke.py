"""Exercise frame isolation, cross-frame history and light-table-only transformations."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    add("light", "lightTable", light=dict(rotate=False, pivot=False, touch=2))
    add("timeline", "timeline", timeline=dict(forward=True, rightNext=True))


def exercise(a):
    page, button, press, tool, stroke = a.page, a.button, a.press, a.tool, a.stroke
    light = page.locator("#paintLight")
    counter = page.locator("#padFrames output")
    def cel(n, total=2):
        expect(counter).to_have_text(f"{n} / {total}")
        a.ready()

    def ref():
        return light.evaluate("c=>c.toDataURL()")

    def light_cmd(k):
        if not a.options.is_visible():
            a.settings()
        button(k).click()
        a.ready()

    def close():
        page.keyboard.press("Escape")
        a.canvas.focus()
        a.ready()

    def tune(key, value):
        a.options.locator(f'[data-tune="{key}"]').evaluate("""(el,v)=>{
            el.value=v
            for(const type of ['input','change'])el.dispatchEvent(new Event(type,{bubbles:true}))
        }""", value)
        a.ready()

    tool("timeline")
    stroke((.2,.23))
    expect(a.options).to_be_visible()
    close()
    tool("pen")
    a.color(a.red)
    stroke((.15,.32),(.42,.32))
    first = a.snap()
    tool("rect")
    stroke((.1,.18),(.7,.52))
    assert a.edges.is_visible()
    tool("timeline")
    a.settings()
    button("AddCel").click()
    cel(2)
    assert a.blank() and not a.edges.is_visible()
    tool("light")
    light_cmd("PrevLight")
    close()
    expect(light).to_be_visible()
    assert a.blank() and 70<=a.pixel(.3,.32,light)[3]<=110
    start=ref()
    stroke((.27,.32),(.57,.56))
    translated=ref()
    assert a.blank() and translated!=start
    assert 70<=a.pixel(.60,.56,light)[3]<=110 and a.pixel(.3,.32,light)[3]==0
    a.audit("pad-light")
    a.undo()
    assert ref()==start
    press("Control+y")
    assert ref()==translated
    light_cmd("ResetLight")
    assert ref()==start
    light_cmd("OptLightPivot")
    light_cmd("OptLightRotate")
    close()
    stroke((.28,.32))
    assert ref()==start
    stroke((.42,.32),(.28,.74))
    assert ref()!=start and a.blank() and a.pixel(.28,.44,light)[3]
    a.undo()
    assert ref()==start
    light_cmd("FlipLight")
    assert ref()!=start
    light_cmd("ResetLight")
    tune("lightAlpha", 60)
    assert 150<=a.pixel(.3,.32,light)[3]<=155
    tune("lightScale", 135)
    assert not a.pixel(.4,.32,light)[3]
    light_cmd("ResetLight")
    close()
    assert a.blank() and a.pixel(.3,.32,light)[3]>=150
    button("ShowLight").click()
    expect(light).to_be_hidden()
    button("ShowLight").click()
    expect(light).to_be_visible()
    tool("pipette")
    stroke((.3,.32))
    expect(page.locator("#paintColor")).to_have_value("#efeee9")
    tool("ref")
    a.color(a.blue)
    stroke((.85,.85))
    assert a.pixel(.3,.32)==a.b, "Light-table pixels blocked a multi-layer fill"
    a.undo()
    assert a.blank()
    print("PASS light reference, rotate around clicked pivot, move, scale, flip, opacity, restore, no pick/fill leak",flush=True)

    tool("pen")
    stroke((.34,.75),(.75,.75))
    second=a.snap()
    assert a.pixel(.51,.75)==a.b and second!=first
    tool("timeline")
    stroke((.48,.4),(.36,.4))
    cel(1)
    assert a.snap()==first and a.edges.is_visible()
    stroke((.45,.41))
    cel(2)
    assert a.snap()==second and not a.edges.is_visible()
    press("PageUp")
    cel(1)
    a.undo()
    cel(2)
    assert a.blank(), "Undo must operate on the cel that owns the edit"
    press("Control+y")
    assert a.snap()==second
    a.settings()
    button("CopyCel").click()
    cel(3,3)
    assert a.snap()==second
    press("Delete")
    assert a.blank()
    press("PageUp")
    cel(2,3)
    assert a.snap()==second, "Copied frame shared a mutable bitmap"
    press("PageDown")
    a.settings()
    button("DropCel").click()
    cel(2)
    a.undo()
    cel(3,3)
    assert a.blank()
    press("Control+y")
    cel(2)
    a.settings()
    button("OptCelBack").click()
    button("OptCelReverse").click()
    close()
    stroke((.43,.6))
    cel(1)
    stroke((.55,.4),(.46,.4))
    cel(2)
    page.mouse.move(*a.xy(.32,.4))
    page.mouse.down()
    page.mouse.move(*a.xy(.47,.4),steps=3)
    cel(1)
    page.keyboard.press("Escape")
    page.mouse.up()
    cel(2)
    assert a.snap()==second
    a.audit("pad-cels")
    print("PASS new, duplicate and delete frame, selection isolation, undo across frames, click/drag reversal and cancellation",flush=True)

    tool("light")
    light_cmd("RegisterLight")
    close()
    assert a.pixel(.45,.75,light)[3] and not a.pixel(.3,.32,light)[3]
    prior=ref()
    def touch(kind,ident,x,y):
        a.canvas.dispatch_event("pointer"+kind,dict(pointerId=ident,pointerType="touch",
            clientX=a.xy(x,y)[0],clientY=a.xy(x,y)[1],buttons=0 if kind in ("up","cancel") else 1))
    def gesture(cancel=False):
        touch("down",41,.25,.25)
        touch("down",42,.75,.25)
        touch("move",42,.28,.73)
        touch("cancel" if cancel else "up",42,.28,.73)
        touch("up",41,.25,.25)
        a.ready()
    gesture(True)
    assert ref()==prior
    for kind in ("0","1","2"):
        a.settings()
        a.options.locator("[data-tune=lightTouch]").select_option(kind)
        close()
        gesture()
        assert ref()!=prior and a.snap()==second
        a.undo()
        assert ref()==prior
    light_cmd("DropLight")
    close()
    expect(light).to_be_hidden()
    a.undo()
    expect(light).to_be_visible()
    assert ref()==prior and a.snap()==second
    print("PASS touch pan, pinch and rotation limited to registered reference, cancellation, deletion and undo",flush=True)


if __name__=="__main__":
    main(configure,exercise)
