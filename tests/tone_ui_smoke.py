"""Screen movement changes the dots, preserving the layer's soft mask and source."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    add("tone", "moveTone")


def exercise(a):
    def coverage(x1, y1, x2, y2):
        return a.canvas.evaluate("""(c, r) => {
          const [l,t,x,y]=r.map((p,i)=>Math.round(p*(i%2?c.height:c.width)))
          const im=c.getContext('2d').getImageData(l,t,x-l,y-t).data
          let total=0
          for(let i=3;i<im.length;i+=4)total+=im[i]
          return total/(im.length/4*255)
        }""", [x1,y1,x2,y2])

    a.tool("tone")
    a.stroke((.12,.2),(.62,.2))
    assert a.blank() and a.count()==1
    a.tool("rect")
    a.color(a.blue)
    a.stroke((.19,.22),(.68,.68))
    a.tool("tone")
    a.settings()
    a.button("ToneLayer").click()
    a.press("Control+d")
    assert a.count()==2
    before=a.snap()
    assert .28<coverage(.24,.28,.62,.6)<.42
    assert coverage(.05,.1,.18,.74)==0
    a.stroke((.27,.33),(.59,.34))
    placed=a.snap()
    assert placed!=before
    assert coverage(.05,.1,.18,.74)==0 and coverage(.7,.15,.9,.85)==0
    assert .28<coverage(.23,.26,.63,.63)<.42
    a.audit("pad-tone")
    a.undo()
    assert a.snap()==before
    a.press("Control+y")
    assert a.snap()==placed
    a.settings()
    a.button("ToneReset").click()
    assert a.snap()==before
    a.settings()
    a.options.locator('[data-tune=toneDensity]').evaluate("""el=>{
        el.value=82
        for(const type of ['input','change'])el.dispatchEvent(new Event(type,{bubbles:true}))
    }""")
    assert .77<coverage(.25,.3,.61,.62)<.87
    a.options.locator('[data-tune=tonePattern]').select_option("2")
    a.page.keyboard.press("Escape")
    assert .77<coverage(.25,.3,.61,.62)<.87
    a.undo()
    a.undo()
    assert a.snap()==before
    a.tool("move")
    a.stroke((.2,.4),(.37,.4))
    assert coverage(.20,.3,.34,.5)==0 and coverage(.7,.3,.8,.5)>.2
    a.tool("tone")
    a.stroke((.4,.4),(.5,.42))
    assert coverage(.20,.3,.34,.5)==0 and coverage(.7,.3,.8,.5)>.2
    a.undo()
    a.undo()
    assert a.snap()==before
    a.tool("pen")
    a.stroke((.02,.11),(.9,.11))
    a.undo()
    assert a.snap()==before
    a.tool("tone")
    a.stroke((.21,.33),(.24,.35))
    assert a.snap()!=before
    a.choose(0)
    assert a.blank()
    print("PASS clipping, dot coverage, pattern phase, layer move, reset and retained tone undo",flush=True)


if __name__=="__main__":
    main(configure,exercise)
