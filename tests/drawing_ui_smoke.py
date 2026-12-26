"""Comic and object operations on isolated in-memory fixtures in Edge."""
from area_ui_smoke import main


def configure(add):
    add("ball", "balloon", input="figure", selectShape="ellipse", size=5,
        geometry=dict(paintMode=2), balloon=dict(add=True, opacity=1))
    add("free", "balloon", input="pen", geometry=dict(paintMode=2), size=4)
    add("curveBall", "balloon", input="path", poly=dict(kind=1, close=True), geometry=dict(paintMode=2))
    add("tail", "balloonTail", tail=dict(round=False, width=28))
    add("round", "balloonTail", tail=dict(round=True, width=24))
    add("object", "object")
    add("frame", "frame", input="figure", selectShape="rectangle", size=4,
        geometry=dict(paintMode=1), frame=dict(fill=True, stroke=True, add=False))
    add("division", "divideFrame", divider=dict(gapX=12, gapY=18, separate=True))
    add("same", "divideFrame", divider=dict(gapX=12, gapY=18, separate=False))
    add("focus", "focusLines", size=4, input="figure", selectShape="ellipse", geometry=dict(center=True),
        stream=dict(length=55, extend=False, start=0, interval=6, base=0, limit=1000, taperIn=.8, taperOut=0))
    add("speed", "speedLines", size=3, input="path", poly=dict(kind=1, close=False),
        stream=dict(length=200, extend=False, angle=0, interval=15, base=1, limit=100, start=5,
                    intervalVar=.2, sizeVar=.4, taperIn=.3, taperOut=.4))


def exercise(a):
    tool, stroke, click, undo, pixel = a.tool, a.stroke, a.press, a.undo, a.pixel
    above = a.page.locator("#paintAbove")
    below = a.page.locator("#paintBelow")

    def ink(rect=(0,0,1,1)):
        return a.canvas.evaluate("""(c,[x,y,w,h])=>{
            const p=c.getContext('2d').getImageData(x*c.width,y*c.height,w*c.width,h*c.height).data
            let n=0
            for(let i=3;i<p.length;i+=4)if(p[i])n++
            return n
        }""",list(rect))

    for key in ["ball","free","curveBall","tail","round","frame","division","focus","speed"]:
        tool(key)
        a.settings()
        a.page.keyboard.press("Escape")

    tool("ball")
    a.color(a.blue)
    stroke((.16,.12),(.56,.56))
    base=a.snap()
    assert a.count()==2 and pixel(.36,.34)[3]>240 and pixel(.36,.34)[0]>235 and not pixel(.07,.22)[3]
    assert pixel(.16,.34)[2]>185 and pixel(.16,.34)[0]<70
    tool("tail")
    stroke((.08,.11),(.3,.3))
    assert a.snap()==base, "Tail outside a balloon created pixels"
    stroke((.36,.34),(.36,.88))
    assert pixel(.36,.56)[0]>235 and pixel(.36,.70)[0]>235 and pixel(.32,.73)[3]==0
    assert a.count()==2
    a.audit("pad-balloon")
    undo()
    assert a.snap()==base
    tool("round")
    stroke((.36,.34),(.36,.88))
    assert ink((.32,.61,.08,.25))>120 and a.snap()!=base
    a.audit("pad-bubbles")
    undo()
    assert a.snap()==base
    tool("object")
    stroke((.36,.34),(.70,.34))
    moved=a.snap()
    assert pixel(.7,.34)[3] and not pixel(.36,.34)[3]
    a.audit("pad-object")
    stroke((.90,.56),(.93,.74))
    assert a.snap()!=moved and pixel(.735,.65)[3]>240
    undo()
    assert a.snap()==moved
    stroke((.7,.34),(.28,.34), keys=["Alt"])
    assert pixel(.7,.34)[3] and pixel(.28,.34)[3]
    click("Delete")
    assert a.snap()==moved
    undo()
    undo()
    undo()
    assert a.snap()==base
    undo()
    assert a.blank() and a.count()==1
    print("PASS balloon, tapered seam, thought bubbles, move, resize, copy, remove and undo",flush=True)

    for key in ["free","curveBall"]:
        tool(key)
        pts=[(.21,.14),(.56,.22),(.49,.55),(.22,.53)]
        if key=="free":
            stroke(*pts)
        else:
            for pt in pts:
                stroke(pt)
            click("Enter")
        assert pixel(.36,.35)[3] and pixel(.68,.35)[3]==0
        undo()
        assert a.count()==1 and a.blank()
    print("PASS freehand and multipoint balloon",flush=True)

    tool("frame")
    stroke((.12,.12),(.88,.86))
    assert a.count()==2 and a.blank()
    assert pixel(.5,.5,below)[0]==255 and pixel(.02,.5,below)[3]==0
    assert pixel(.12,.4,above)[3]>240 and pixel(.12,.4,above)[0]<65
    tool("pen")
    stroke((.045,.35),(.95,.35))
    assert pixel(.3,.35)[3] and pixel(.08,.35)[3]==pixel(.94,.35)[3]==0
    tool("bucket")
    a.color(a.red)
    stroke((.3,.6))
    assert pixel(.24,.55)==a.r and pixel(.07,.55)[3]==0 and pixel(.3,.22)[3]==0
    filled=a.snap()
    tool("same")
    stroke((.24,.5),(.84,.5))
    assert a.snap()==filled and a.count()==2
    stroke((.5,.03),(.5,.97))
    assert a.count()==2 and pixel(.5,.55)[3]==0 and pixel(.76,.55)==pixel(.24,.55)==a.r
    undo()
    assert a.snap()==filled
    tool("division")
    stroke((.5,.03),(.5,.97))
    assert a.count()==3 and pixel(.50,.35)[3]==0
    assert pixel(.24,.6)==a.r and pixel(.74,.6)[3]==0 and pixel(.74,.6,above)==a.r
    a.audit("pad-frames")
    a.choose(2)
    tool("pen")
    a.color(a.blue)
    stroke((.15,.55),(.8,.55))
    assert not pixel(.32,.55)[3] and pixel(.72,.55)[2]>200
    undo()
    undo()
    assert a.count()==2 and a.snap()==filled
    undo()
    undo()
    undo()
    assert a.count()==1 and a.blank()
    print("PASS frame masks, raster strokes, bucket, split frames, gutters and separate editing",flush=True)

    tool("focus")
    stroke((.5,.5),(.68,.74))
    assert a.count()==2 and not pixel(.5,.5)[3] and ink()>500
    assert not ink((.41,.38,.18,.24)) and ink((.68,.46,.11,.08))
    focus=a.snap()
    a.audit("pad-focus")
    undo()
    click("Control+y")
    assert a.snap()==focus
    undo()
    tool("speed")
    stroke((.5,.12),(.5,.81))
    assert a.blank(), "Provisional reference line changed pixels"
    click("Enter")
    assert a.count()==2 and ink()>400 and not ink((.02,.1,.12,.82))
    a.audit("pad-speed")
    speed=a.snap()
    undo()
    click("Control+y")
    assert a.snap()==speed
    undo()
    stroke((.4,.12))
    stroke((.47,.5))
    stroke((.5,.86))
    click("Escape")
    assert a.blank() and a.count()==1
    print("PASS focus exclusion area, speed lines, provisional paths, cancellation and deterministic redo",flush=True)


if __name__=="__main__":
    main(configure, exercise)
