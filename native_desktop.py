"""Guided native gestures for one verified CSP 5.1 window on Windows x64.

Hotkeys are leased only while a user-confirmed plan is active. Small panel
samples stay in memory. Never inspect document contents or persist screenshots.
"""
from __future__ import annotations

import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
import time
import numpy as np
from PIL import ImageGrab

import csp_native as native
import layout
import safeio

MAIN = native.MAIN
DIALOG = MAIN + "-6571DDC4-B3AA-45e4-9D35-57C0C1E90AD5"
STOP = native.NativeUnavailable


@dataclass(frozen=True)
class Point:
    x: int
    y: int
    top: int
    bottom: int
    left: int
    right: int


def selected_box(pixels, x, y, kind):
    # Detect the dark theme's selected item; never act on a bare cursor point.
    # Require a rectangular fill on both sides of the pointer. Text, icons and
    # previews interrupt the fill, so measure coverage instead of one pixel.
    a = pixels.astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    mask = (r >= 47) & (r <= 132) & (g-r >= 6) & (g-r <= 24) & (b-g >= 12) & (b-g <= 38)
    mid = mask.shape[1]//2
    cy = mask.shape[0]//2
    span = 33 if kind == "group" else 58
    rows = mask[:, mid-span:mid+span].mean(axis=1) > (.23 if kind == "group" else .27)
    indices = np.where(rows)[0]
    if not len(indices):
        raise STOP("未识别选中高亮，请单击对应笔刷或分组后在中间按 F8")
    pos = int(indices[np.argmin(abs(indices-cy))])
    lo = hi = pos
    while lo > 0 and rows[lo-1]:
        lo -= 1
    while hi+1 < len(rows) and rows[hi+1]:
        hi += 1
    # The thick center of a stroke can briefly cover the entire center band.
    for _ in range(2):
        left = indices[indices < lo]
        right = indices[indices > hi]
        if len(left) and 1 < lo-left[-1] <= 9:
            lo = int(left[-1])
            while lo and rows[lo-1]:
                lo -= 1
        if len(right) and 1 < right[0]-hi <= 9:
            hi = int(right[0])
            while hi+1 < len(rows) and rows[hi+1]:
                hi += 1
    h = hi-lo+1
    if not (17 <= h <= (75 if kind == "group" else 120)) or abs((hi+lo)/2-cy) > max(7, h*.33):
        raise STOP("未能确认条目边界，请将指针停在所选条目的中间")
    columns = mask[lo:hi+1].mean(axis=0) >= .26
    cols = np.flatnonzero(columns)
    if not len(cols):
        raise STOP("无法识别当前选区")
    left = right = int(cols[np.argmin(abs(cols-mid))])
    for col in cols[::-1]:
        if col < left and left-col < 19:
            left = int(col)
    for col in cols:
        if col > right and col-right < 19:
            right = int(col)
    if not left+8 < mid < right-8 or right-left < (43 if kind == "group" else 95):
        raise STOP("所选条目过窄或位置不明，请展开面板并重新定位")
    return Point(x, y, y+lo-cy, y+hi-cy, x+left-mid, x+right-mid)


def landmark(pixels):
    # Selected and idle fills differ. Retain only the relative positions of
    # bright ink, icon and label pixels for the duration of this one gesture.
    a = pixels[:, :, :3].astype(np.float32).mean(axis=2)
    return a > np.median(a) + 8


def same_landmark(before, after):
    if before.shape != after.shape:
        return False
    shared = np.count_nonzero(before & after)
    return shared >= 35 and shared >= .70 * np.count_nonzero(before | after)


def drop_feedback(pixels, cross):
    a = pixels.astype(np.int16)
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    red = (r > 165) & (r-g > 85) & (r-b > 80)
    h,w = red.shape
    if cross:
        top = red[:h//2].sum(axis=1).max()
        bottom = red[h//2:].sum(axis=1).max()
        return bool(min(top,bottom) > 35 and red.sum(axis=0).max() >= 13)
    return bool(red[h//2-5:h//2+6].sum(axis=1).max() >= 60)


class KeyboardInput(C.Structure):
    _fields_ = [('kind',W.DWORD), ('reserved',W.DWORD), ('vk',W.WORD), ('scan',W.WORD),
                ('flags',W.DWORD), ('when',W.DWORD), ('extra',C.c_size_t), ('pad',C.c_uint64)]


class Desktop:
    def __init__(self, window, db, check_draft):
        if C.sizeof(C.c_void_p) != 8:
            raise STOP("实时应用需要 64 位 Windows")
        self.w, self.db, self.check_draft = window, db, check_draft
        u = self.u = C.WinDLL("user32", use_last_error=True)
        u.CreateWindowExW.restype = W.HWND
        u.WindowFromPoint.argtypes = [W.POINT]
        u.WindowFromPoint.restype = W.HWND
        u.GetForegroundWindow.restype = W.HWND
        u.GetAsyncKeyState.restype = C.c_short
        u.GetWindow.restype = W.HWND
        self.hotkeys = []
        self.prompt = self.label = self.font = None

    def __enter__(self):
        u = self.u
        try:
            for vk in (27,119):
                if not u.RegisterHotKey(None,vk,0x4000,vk):
                    raise STOP("无法独占 F8 或 Esc，已停止")
                self.hotkeys.append(vk)
            l,t,r,b = self.w.rect
            scale = max(1, u.GetDpiForWindow(self.w.hwnd) / 96)
            width, height = min(int(430*scale),r-l-40), int(108*scale)
            if width < 330:
                raise STOP("请展开 CSP 主窗口")
            # The caption is machine-readable. Only the child label is displayed.
            self.prompt = u.CreateWindowExW(0x88,'STATIC','',0x80800000,
                l+(r-l-width)//2,max(t+int(64*scale),t+(b-t-height)//2),
                width,height,None,None,None,None)
            if not self.prompt:
                raise STOP("无法创建定位提示")
            self.label = u.CreateWindowExW(0,'STATIC','',0x50000081,2,2,width-8,height-8,
                                           W.HWND(self.prompt),None,None,None)
            if not self.label:
                raise STOP("无法创建定位标签")
            g = self.gdi = C.windll.gdi32
            g.CreateFontW.restype = W.HANDLE
            self.font = g.CreateFontW(-int(16*scale),0,0,0,500,0,0,0,1,0,0,5,0,"Microsoft YaHei UI")
            if self.font:
                u.SendMessageW(self.label,0x30,W.HANDLE(self.font),1)
            return self
        except Exception:
            self.__exit__(None,None,None)
            raise

    def __exit__(self, *exc):
        for vk in self.hotkeys:
            self.u.UnregisterHotKey(None,vk)
        if self.prompt:
            self.u.DestroyWindow(self.prompt)
        if self.font:
            self.gdi.DeleteObject(W.HANDLE(self.font))

    def pump(self, accept=False):
        msg = W.MSG()
        picked = False
        while self.u.PeekMessageW(C.byref(msg),None,0,0,1):
            if msg.message == 0x312:
                if msg.wParam == 27:
                    raise STOP("已按 Esc 停止")
                picked |= accept and msg.wParam == 119
            else:
                self.u.TranslateMessage(C.byref(msg))
                self.u.DispatchMessageW(C.byref(msg))
        return picked

    def cursor(self):
        pt = W.POINT()
        if not self.u.GetCursorPos(C.byref(pt)):
            raise STOP("无法读取指针")
        return pt.x,pt.y

    def owner(self, hwnd):
        pid = W.DWORD()
        if hwnd:
            self.u.GetWindowThreadProcessId(hwnd,C.byref(pid))
        return pid.value

    def identity(self):
        rc = W.RECT()
        if (self.owner(self.w.hwnd)!=self.w.pid or not self.u.GetWindowRect(self.w.hwnd,C.byref(rc))
                or (rc.left,rc.top,rc.right,rc.bottom)!=self.w.rect or self.u.IsIconic(self.w.hwnd)
                or self.u.IsHungAppWindow(self.w.hwnd)):
            raise STOP("CSP 窗口改变或未响应")
        if any(self.u.GetAsyncKeyState(v)&0x8000 for v in (16,17,18,91,92)):
            raise STOP("检测到修饰键，已停止")

    def guard(self, *, hwnd=None, point=None, drag=False):
        self.pump()
        self.identity()
        fg = self.u.GetForegroundWindow()
        if self.owner(fg)!=self.w.pid or (not drag and fg!=(hwnd or self.w.hwnd)):
            raise STOP("CSP 失去焦点或弹窗状态改变")
        if not drag and any(self.u.GetAsyncKeyState(v)&0x8000 for v in (1,2,4)):
            raise STOP("检测到鼠标按键占用")
        if point and self.u.WindowFromPoint(W.POINT(*point)) != self.w.hwnd:
            raise STOP("指针处并非已验证的 CSP 主窗口")

    def position(self, x, y):
        if not self.u.SetCursorPos(x,y) or self.cursor()!=(x,y):
            raise STOP("指针受干扰，已停止")

    def check_window(self):
        if native.current(expected_exe=self.w.image) != self.w:
            raise STOP("CSP 实例、窗口或布局已改变")

    def focus(self, hwnd):
        self.u.SetForegroundWindow(hwnd)
        until = time.monotonic()+.75
        while self.u.GetForegroundWindow()!=hwnd:
            self.pump()
            if time.monotonic()>until:
                raise STOP("无法安全切换焦点，请核对 CSP 后重试")
            time.sleep(.025)

    def show(self, text, title):
        self.u.SetWindowTextW(self.label,text)
        self.u.SetWindowTextW(self.prompt,title)
        self.u.ShowWindow(self.prompt,4)
        self.u.UpdateWindow(self.prompt)
        self.pump()

    def locate(self, t, title):
        self.check_window()
        u = self.u
        if u.GetForegroundWindow() != self.w.hwnd:
            u.SetForegroundWindow(self.w.hwnd)
        self.show("\n"+title+"   "+t["role"]+"\n"+t["label"][:64]+"\n单击选中，指针留在中间按 F8     Esc 停止",
                  "CSP Brush Manager | "+t["kind"]+" "+t["key"])
        until = time.monotonic()+90
        active = False
        down = click = None
        while time.monotonic()<until:
            ready = self.pump(True)
            self.identity()
            if u.GetForegroundWindow()==self.w.hwnd:
                active=True
            elif active or ready:
                raise STOP("定位时 CSP 失去焦点")
            if u.GetAsyncKeyState(1)&0x8000:
                down = self.cursor()
                click = None
            elif down is not None:
                click, down = self.cursor(), None
            if ready:
                while u.GetAsyncKeyState(119)&0x8000:
                    self.pump()
                    if time.monotonic()>until:
                        raise STOP("F8 未释放")
                    time.sleep(.025)
                pt = self.cursor()
                if click is None or max(abs(pt[i]-click[i]) for i in (0,1)) > 5:
                    raise STOP("请在提示出现后单击目标，保持指针位置再按 F8")
                self.guard(point=pt)
                self.check_window()
                self.check_draft()
                if self.cursor()!=pt:
                    raise STOP("定位时指针已移动")
                return self.sample(pt,t["kind"])
            time.sleep(.02)
        raise STOP("定位超时，已停止")

    def sample(self, pt, kind):
        x,y=pt
        pic=ImageGrab.grab(bbox=(x-235,y-83,x+236,y+84),all_screens=True)
        return selected_box(np.asarray(pic),x,y,kind)

    def sync(self, expected, target=None):
        # CSP writes selections and layout on deactivation. Wait for a complete,
        # stable tree, and do not infer a match from a file timestamp alone.
        self.guard()
        self.show("\n正在核对 CSP 保存的布局\n请暂时不要操作鼠标或键盘","CSP Brush Manager")
        self.focus(self.prompt)
        deadline = time.monotonic()+5
        time.sleep(.24)
        msg = "CSP 未保存预期布局"
        while time.monotonic()<deadline:
            self.pump()
            self.identity()
            if self.u.GetForegroundWindow()!=self.prompt:
                raise STOP("核对期间焦点被切换")
            try:
                data = safeio.read_stable(self.db)
                tree = layout.parse(data)
            except (ValueError,OSError):
                time.sleep(.08)
                continue
            if native.fingerprint(tree) != expected:
                msg = "布局与预演不一致，请核对 CSP"
                if target:
                    raise STOP(msg)
            else:
                n = next(n for n in tree["nodes"] if n["id"] == tree["current"])
                if not target or (n["parent"] if target["kind"]=="group" else n["id"])==target["key"]:
                    self.check_draft()
                    self.focus(self.w.hwnd)
                    self.u.ShowWindow(self.prompt,0)
                    time.sleep(.12)
                    self.guard()
                    return data,tree
                msg = "CSP 当前选中项与目标 ID 不一致"
            time.sleep(.10)
        raise STOP(msg)

    @staticmethod
    def mark(p):
        box = p.left+3, p.top+3, p.right-2, p.bottom-2
        return landmark(np.asarray(ImageGrab.grab(bbox=box,all_screens=True)))

    def perform(self, step, idx, total):
        points = []
        for t in step["targets"]:
            p=self.locate(t,f"{idx} / {total}")
            data,tree=self.sync(step["before"],t)
            if self.cursor()!=(p.x,p.y):
                raise STOP("确认后指针已移动")
            self.guard(point=(p.x,p.y))
            self.check_window()
            again = self.sample((p.x,p.y),t["kind"])
            if abs(again.top-p.top)>3 or abs(again.bottom-p.bottom)>3:
                raise STOP("选中项在核对时移动了")
            if not points and len(step["targets"]) == 2:
                marker = self.mark(p)
            points.append(p)
        op=step["op"]
        if safeio.read_stable(self.db)!=data:
            raise STOP("操作前 CSP 再次保存了数据")
        self.check_draft()
        if op["op"]=="rename":
            self.rename(points[-1],op["name"])
        else:
            if not same_landmark(marker, self.mark(points[0])):
                raise STOP("目标文字或图标已改变，无法确认投放位置，请保持面板固定")
            self.drag(points[-1],points[0],tree,step)
        time.sleep(.38)
        data,_ = self.sync(step["after"])
        return data

    def popup(self, title, timeout=1.6):
        u = self.u
        until = time.monotonic()+timeout
        while time.monotonic() < until:
            self.pump()
            self.identity()
            h = u.GetForegroundWindow()
            if self.owner(h) != self.w.pid:
                raise STOP("弹窗失去焦点")
            if h != self.w.hwnd:
                cls, name, rc = C.create_unicode_buffer(180), C.create_unicode_buffer(256), W.RECT()
                u.GetClassNameW(h,cls,len(cls))
                u.GetWindowTextW(h,name,len(name))
                if cls.value == DIALOG and name.value == title and u.GetWindowRect(h,C.byref(rc)):
                    return h,rc
            time.sleep(.025)
        raise STOP("未能确认 CSP 的工具菜单或工具设置窗口")

    def keys(self, h, events):
        self.guard(hwnd=h)
        inputs = (KeyboardInput*len(events))(*(KeyboardInput(1,0,*args) for args in events))
        if self.u.SendInput(len(events),C.byref(inputs),C.sizeof(KeyboardInput)) != len(events):
            raise STOP("键盘输入未完成，请核对 CSP")

    def rename(self, p, name):
        u = self.u
        xy = (p.x,p.y)
        self.guard(point=xy)
        if self.cursor()!=xy:
            raise STOP("改名前指针已移动")
        u.mouse_event(8,0,0,0,0)
        try:
            time.sleep(.055)
        finally:
            u.mouse_event(16,0,0,0,0)
        time.sleep(.21)
        h,rc = self.popup("")
        width, height = rc.right-rc.left, rc.bottom-rc.top
        if (not 170<=width<=680 or not 1.34<height/width<1.85
                or min(abs(rc.left-p.x),abs(rc.right-p.x))>8
                or min(abs(rc.top-p.y),abs(rc.bottom-p.y))>8 or self.cursor()!=xy):
            raise STOP("工具菜单的位置或尺寸异常")
        # Use the accelerator rather than guessing a menu command by coordinates.
        self.keys(h,[(69,0,0),(69,0,2)])
        time.sleep(.25)
        dialog,rc = self.popup("工具设置")
        if not 2.05 < (rc.right-rc.left)/max(1,rc.bottom-rc.top) < 2.45:
            raise STOP("工具设置窗口尺寸异常")
        self.check_draft()
        self.keys(dialog,[(17,0,0),(65,0,0),(65,0,2),(17,0,2)])
        time.sleep(.08)
        raw = name.encode("utf-16-le")
        for i in range(0,len(raw),2):
            unit = int.from_bytes(raw[i:i+2],"little")
            self.keys(dialog,[(0,unit,4),(0,unit,6)])
        time.sleep(.18)
        if self.cursor()!=xy or self.popup("工具设置")[0]!=dialog:
            raise STOP("名称输入期间窗口或指针已改变")
        self.check_draft()
        self.keys(dialog,[(13,0,0),(13,0,2)])

    def cancel_drag(self, p):
        u = self.u
        # If another application got focus, do not send Escape to it. Ask
        # only the verified CSP window to drop modal capture before button-up.
        if self.owner(self.w.hwnd) == self.w.pid and self.owner(u.GetForegroundWindow()) != self.w.pid:
            u.PostMessageW(self.w.hwnd, 0x001F, 0, 0)  # WM_CANCELMODE
            time.sleep(.06)
            return
        if self.owner(u.GetForegroundWindow()) == self.w.pid:
            if 27 in self.hotkeys and u.UnregisterHotKey(None,27):
                self.hotkeys.remove(27)
            u.keybd_event(27,0,0,0)
            u.keybd_event(27,0,2,0)
            time.sleep(.08)
            if self.owner(u.WindowFromPoint(W.POINT(p.x,p.y))) == self.w.pid:
                u.SetCursorPos(p.x,p.y)
                time.sleep(.06)

    def drag(self, p, to, tree, step):
        u = self.u
        src = p.x,p.y
        first = step["targets"][0]
        cross = first["kind"]=="group"
        if cross:
            tx,ty = to.x,to.y
            area = (tx-135,ty-40,tx+136,ty+41)
        else:
            op = step["op"]
            ids = [n["id"] for n in tree["nodes"] if n["parent"]==op["parent"] and not n["hidden"]]
            distance = ids.index(first["key"])-ids.index(op["ids"][0])
            pitch = (p.bottom-p.top+to.bottom-to.top)/2 + 2
            if (not distance or abs(p.left-to.left)>8 or abs(p.right-to.right)>8
                    or abs(to.top-p.top-distance*pitch)>max(6,abs(distance)*2)
                    or abs((p.bottom-p.top)-(to.bottom-to.top))>4):
                raise STOP("两行位置不匹配，请确保同时可见且列表未滚动")
            edge = to.top if op["before"] else to.bottom
            tx,ty = to.x, edge + (5 if op["before"] else -5)
            area = (tx-100,edge-15,tx+101,edge+16)
        self.guard(point=(tx,ty))
        self.guard(point=src)
        if self.cursor()!=src:
            raise STOP("拖动前指针已移动")
        if drop_feedback(np.asarray(ImageGrab.grab(bbox=area,all_screens=True)),cross):
            raise STOP("目标位置已有相似标记，无法确认投放位置")
        self.guard(point=src)
        if self.cursor()!=src:
            raise STOP("拖动前指针已移动")
        last = src
        release = False
        u.mouse_event(2,0,0,0,0)
        try:
            time.sleep(.115)
            for i in range(1,29):
                self.guard(drag=True)
                if self.cursor()!=last or not u.GetAsyncKeyState(1)&0x8000:
                    raise STOP("拖动受到干扰")
                last = (round(p.x+(tx-p.x)*i/28),round(p.y+(ty-p.y)*i/28))
                self.position(*last)
                time.sleep(.021)
            time.sleep(.17)
            self.guard(drag=True)
            if not drop_feedback(np.asarray(ImageGrab.grab(bbox=area,all_screens=True)),cross):
                raise STOP("未识别预期插入线或目标组边框，已取消拖动")
            self.check_draft()
            self.guard(drag=True)
            if self.cursor()!=last or self.owner(u.WindowFromPoint(W.POINT(tx,ty)))!=self.w.pid:
                raise STOP("投放位置已变动")
            release=True
        finally:
            try:
                if not release:
                    self.cancel_drag(p)
            finally:
                u.mouse_event(4,0,0,0,0)
