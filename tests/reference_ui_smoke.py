"""Per-layer reference filters, selection hit-testing and write protection."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    for key in ("Locked", "Draft", "Text", "All"):
        ref = {"multiple": True, "excludePaper": True, "layers": 0}
        if key != "All":
            ref["exclude"+key] = True
        add("skip"+key, "fill", reference=ref, fill=dict(connected=True, margin=0, antiAlias=False))
    add("picker", "selectLayer", pickLayer=dict(excludeLocked=True))
    add("through", "eraser", size=45, eraser=True, eraseAll=True)
    add("ball", "balloon", input="figure", selectShape="ellipse", size=6,
        geometry=dict(paintMode=2), balloon=dict(add=True, opacity=1))


def exercise(a):
    def mark(name):
        a.layers()
        a.button(name).click()
        a.page.keyboard.press("Escape")
        a.ready()

    def check(key, exclude):
        a.tool("skip"+key)
        a.stroke((.45,.45))
        assert a.pixel(.45,.45) == a.b
        assert (a.pixel(.86,.45) == a.b) == exclude, (key, a.pixel(.86,.45))
        a.undo()
        assert a.blank()

    a.tool("box")
    a.color(a.red)
    a.stroke((.18,.2),(.72,.7))
    lines=a.snap()
    mark("Lock0")
    a.tool("pen")
    a.stroke((.22,.42),(.68,.42))
    a.press("Delete")
    a.press("Control+x")
    a.tool("move")
    a.stroke((.18,.3),(.6,.3))
    assert a.snap()==lines
    a.tool("rect")
    a.stroke((.11,.17),(.46,.58))
    assert a.edges.is_visible()
    a.press("Alt+Delete")
    a.press("Control+ArrowRight")
    a.press("Delete")
    assert a.snap()==lines
    a.press("Control+d")
    a.add(below=True)
    a.color(a.blue)
    check("All",False)
    check("Locked",True)
    mark("Draft1")
    check("Draft",True)
    check("All",False)
    a.tool("picker")
    a.stroke((.18,.5))
    assert a.blank()
    a.settings()
    a.button("OptSkipLocked").click()
    a.page.keyboard.press("Escape")
    a.stroke((.18,.5))
    assert a.snap()==lines
    a.choose(0)
    a.tool("through")
    a.stroke((.18,.5))
    a.choose(1)
    assert a.snap()==lines
    a.layers()
    expect(a.button("Draft1")).to_have_attribute("aria-pressed","true")
    expect(a.button("Lock1")).to_have_attribute("aria-pressed","true")
    a.audit("pad-reference")
    a.button("Lock1").click()
    a.page.keyboard.press("Escape")
    a.undo()
    a.press("Delete")
    assert a.snap()==lines
    a.press("Control+y")
    a.press("Delete")
    assert a.blank()
    print("PASS locked and draft layers, picker exclusions, read-only selection, through eraser, undo and redo",flush=True)
    a.tool("ball")
    a.stroke((.19,.17),(.73,.72))
    a.choose(0)
    check("All",False)
    check("Text",True)
    a.tool("skipAll")
    a.settings()
    a.button("OptSkipText").click()
    a.page.keyboard.press("Escape")
    a.stroke((.45,.45))
    assert a.pixel(.86,.45) == a.b
    print("PASS reference filter switches ignore or retain text and balloon layers",flush=True)


if __name__ == "__main__":
    main(configure,exercise)
