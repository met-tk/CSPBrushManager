"""Round-trip retained text through the real renderer without a CSP profile."""
from playwright.sync_api import expect

from area_ui_smoke import main


def configure(add):
    add("text", "text", text=dict(font="not installed", wrap=True, align=0, leading=1.2), size=28)
    add("circle", "text", text=dict(circular=True, radius=60, align=2, leading=1.25), size=24)
    add("object", "object")
    add("balloon", "balloon", input="figure", selectShape="ellipse", size=4,
        geometry=dict(paintMode=2), balloon=dict(add=True, opacity=1, joinText=True))


def exercise(a):
    page,stroke,tool,undo=a.page,a.stroke,a.tool,a.undo
    field=page.locator("#padTypeInput")
    tool("text")
    a.color(a.blue)
    a.settings()
    page.keyboard.press("Escape")
    stroke((.2,.25))
    expect(field).to_be_focused()
    page.keyboard.insert_text("画笔 B G M")
    page.keyboard.press("Enter")
    page.keyboard.insert_text("中文输入")
    expect(field).to_have_value("画笔 B G M\n中文输入")
    # A key confirming an IME composition must never confirm or close the box.
    field.evaluate("""el=>el.dispatchEvent(new KeyboardEvent('keydown',
        {bubbles:true, key:'Enter', ctrlKey:true, isComposing:true}))""")
    expect(field).to_be_focused()
    assert a.blank()
    a.audit("pad-text-edit")
    page.keyboard.press("Control+Enter")
    expect(field).to_be_hidden()
    assert not a.blank() and a.count()==2
    first=a.snap()
    a.audit("pad-text")
    stroke((.223,.285))
    expect(field).to_have_value("画笔 B G M\n中文输入")
    field.fill("取消输入")
    page.keyboard.press("Escape")
    assert a.snap()==first and a.count()==2
    stroke((.223,.285))
    field.fill("再次编辑中文文字")
    a.button("TypeDone").click()
    assert a.snap()!=first and a.count()==2
    undo()
    assert a.snap()==first
    tool("object")
    stroke((.235,.27),(.53,.56))
    assert a.snap()!=first
    tool("text")
    stroke((.53,.56))
    expect(field).to_have_value("画笔 B G M\n中文输入")
    a.button("TypeCancel").click()
    undo()
    assert a.snap()==first
    undo()
    assert a.count()==1 and a.blank()
    print("PASS plain text, composition, re-edit, cancel, object move and undo", flush=True)
    stroke((.12,.16),(.44,.38))
    field.fill("自动换行 测试 CSP 画板\n多行文字 第三行第四行第五行")
    page.mouse.click(*a.xy(.83,.86))
    expect(field).to_be_hidden()
    assert not a.blank()
    assert a.canvas.evaluate("""c=>{
        const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data
        for(let i=3;i<d.length;i+=4)if(d[i]&&((i>>2)%c.width>c.width*.45||
            Math.floor((i>>2)/c.width)>c.height*.39))return false
        return true
    }""")
    undo()
    tool("circle")
    a.settings()
    page.keyboard.press("Escape")
    stroke((.50,.46),(.5,.66))
    field.fill("圆形文字 画板 0123456789")
    page.keyboard.press("Control+Enter")
    assert a.count()==2 and not a.blank() and a.pixel(.5,.46)[3]==0
    a.audit("pad-circle")
    stroke((.5,.46))
    expect(field).to_have_value("圆形文字 画板 0123456789")
    page.keyboard.press("Escape")
    undo()
    assert a.count()==1
    print("PASS wrap at frame, outside click, circular text and radius",flush=True)
    tool("balloon")
    stroke((.16,.1),(.79,.8))
    original=a.snap()
    tool("text")
    a.color(a.red)
    stroke((.35,.39))
    field.fill("对白框")
    page.keyboard.press("Control+Enter")
    assert a.count()==2 and a.snap()!=original
    a.audit("pad-balloon-type")
    undo()
    assert a.snap()==original
    print("PASS text remains editable on its balloon layer",flush=True)


if __name__=="__main__":
    main(configure, exercise)
