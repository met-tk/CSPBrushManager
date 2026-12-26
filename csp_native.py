"""Read-only CSP identity checks and draft planning. No file writer or desktop input."""
from __future__ import annotations

import ctypes
from ctypes import wintypes as win
from dataclasses import dataclass
import os
from pathlib import Path
import secrets
import time

import layout
import safeio
from native_plan import make_plan

MAIN = "742DEA58-ED6B-4402-BC11-20DFC6D08040"
TESTED_IMAGE = "16672dc3e5841e7e9e53c426025b034223221ca832e782eef64b50a3d15cb984"


class NativeUnavailable(ValueError):
    """No safe action is available."""


@dataclass(frozen=True)
class CspWindow:
    hwnd: int
    pid: int
    image: Path
    title: str
    class_name: str
    rect: tuple[int, int, int, int]


def _windows():
    if os.name != "nt":
        return []
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    callback = ctypes.WINFUNCTYPE(win.BOOL, win.HWND, win.LPARAM)
    k.OpenProcess.restype = win.HANDLE
    found, errors = [], []

    @callback
    def collect(hwnd, _):
        if not u.IsWindowVisible(hwnd):
            return True
        try:
            pid = win.DWORD()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            cls = ctypes.create_unicode_buffer(256)
            u.GetClassNameW(hwnd, cls, len(cls))
            handle = k.OpenProcess(0x1000, False, pid.value)
            if not handle:
                if cls.value == MAIN:
                    errors.append(hwnd)
                return True
            try:
                image = ctypes.create_unicode_buffer(32768)
                size = win.DWORD(len(image))
                if not k.QueryFullProcessImageNameW(win.HANDLE(handle), 0, image, ctypes.byref(size)):
                    if cls.value == MAIN:
                        errors.append(hwnd)
                    return True
                if not safeio._is_paint(os.path.basename(image.value)):
                    return True
                title = ctypes.create_unicode_buffer(200)
                u.GetWindowTextW(hwnd, title, len(title))
                rect = win.RECT()
                if not u.GetWindowRect(hwnd, ctypes.byref(rect)):
                    errors.append(hwnd)
                    return True
                found.append(CspWindow(int(hwnd), pid.value, Path(image.value), title.value, cls.value,
                                       (rect.left, rect.top, rect.right, rect.bottom)))
            finally:
                k.CloseHandle(win.HANDLE(handle))
        except Exception:
            errors.append(hwnd)
        return True

    if not u.EnumWindows(collect, 0) or errors:
        raise NativeUnavailable("无法完整核对 CSP 窗口")
    return found


def current(*, expected_exe=None):
    windows = _windows()
    mains = [w for w in windows if w.class_name == MAIN]
    if len(mains) != 1 or len({w.pid for w in windows}) != 1:
        raise NativeUnavailable("请只保留一个可见的 CSP 主窗口")
    w = mains[0]
    if expected_exe is None or w.image.resolve() != Path(expected_exe).resolve():
        raise NativeUnavailable("CSP 程序路径不匹配")
    if any(p.is_symlink() or p.is_junction() for p in (w.image, *w.image.parents)):
        raise NativeUnavailable("CSP 程序路径包含链接")
    if any(other.hwnd != w.hwnd and other.class_name.startswith(MAIN) and
           other.title and other.class_name != MAIN for other in windows):
        raise NativeUnavailable("请先关闭 CSP 弹窗和浮动面板")
    if w.rect[2] <= w.rect[0] or w.rect[3] <= w.rect[1]:
        raise NativeUnavailable("CSP 主窗口尺寸无效")
    if os.name == 'nt':
        try:
            if safeio._snapshot_pids() != {w.pid} or safeio._paint_window_pids() != {w.pid}:
                raise NativeUnavailable("请只保留一个 CSP 进程，等待其他实例完全退出")
        except OSError as exc:
            raise NativeUnavailable("无法核对全部 CSP 进程，请使用离线草稿") from exc
        u = ctypes.windll.user32
        if u.IsIconic(w.hwnd) or not u.IsWindowEnabled(w.hwnd) or u.IsHungAppWindow(w.hwnd):
            raise NativeUnavailable("请恢复 CSP 主窗口并关闭弹窗")
    return w


def validate_ops(data, ops):
    try:
        make_plan(data, ops)
        return layout.project(data, ops)
    except (ValueError, TypeError, KeyError) as exc:
        raise NativeUnavailable(str(exc)) from exc


def fingerprint(tree):
    return safeio.sha(safeio.encode([[n["id"], n["kind"], n["parent"], n["name"], n["hidden"],
                                      n["locked"], n["variant"]] for n in tree["nodes"]]))


def _layout_key(data):
    return fingerprint(layout.parse(data))


def preflight(*, data, ops, db, expected_exe=None, expected_layout=None):
    if os.name != "nt" or not safeio.running():
        raise NativeUnavailable("CSP 未运行，无法实时应用")
    window = current(expected_exe=expected_exe)
    if not db.is_file() or any(p.is_symlink() or p.is_junction() for p in (db, *db.parents)):
        raise NativeUnavailable("工具库路径不可用")
    latest = safeio.read_stable(db)
    if expected_layout and _layout_key(latest) != expected_layout:
        raise NativeUnavailable("CSP 已保存了不同布局，请刷新并核对草稿")
    if data != latest:
        raise NativeUnavailable("CSP 刚刚保存了设置，请刷新后重新核对")
    return window, validate_ops(data, ops)


def targets(tree, op):
    nodes = {n["id"]: n for n in tree["nodes"]}
    item = nodes[op["id"] if op["op"] == "rename" else op["ids"][0]]
    points = []

    def add(n, role, kind):
        parent = nodes[n["parent"]]
        label = parent["name"] + " / " + n["name"]
        if kind == "row":
            siblings = [m["id"] for m in tree["nodes"] if m["parent"] == n["parent"] and not m["hidden"]]
            label += "  ·  第 " + str(siblings.index(n["id"]) + 1) + " 项"
        points.append(dict(key=n["id"], kind=kind, label=label, role=role))

    if op["op"] == "move":
        if item["parent"] != op["parent"]:
            add(nodes[op["parent"]], "移入的分组", "group")
        elif op["before"]:
            add(nodes[op["before"]], "插到此项之前", "row")
        else:
            last = next(n for n in reversed(tree["nodes"]) if n["parent"] == op["parent"])
            if last["hidden"]:
                raise NativeUnavailable("末尾有隐藏工具，无法安全定位")
            add(last, "插到此项之后", "row")
    add(item, "要改名的笔刷" if op["op"] == "rename" else "要移动的笔刷", "row")
    if op["op"] == "rename":
        points[-1]["label"] += "  →  " + op["name"]
    return points


def prepare(lib, exe):
    if not lib.run_state or lib.conflict or not lib.draft["steps"]:
        raise NativeUnavailable("需要 CSP 正在运行、草稿非空且无冲突")
    ops = [op for step in lib.draft["steps"] for op in step["ops"]]
    w, final = preflight(data=lib.data, ops=ops, db=lib.path, expected_exe=exe, expected_layout=lib.layout_key)
    if safeio.sha(w.image.read_bytes()) != TESTED_IMAGE:
        raise NativeUnavailable("当前 CSP 程序版本尚未通过实时测试，请使用离线草稿")
    steps = make_plan(lib.data, ops)
    gestures = []
    with layout._memory(lib.data) as c:
        layout._check(c)
        tree = layout._Tree(c)
        prev = tree.export()
        for op in steps:
            points = targets(prev, op)
            before = fingerprint(prev)
            tree.replay([op])
            after = tree.export()
            gestures.append(dict(op=op, targets=points, before=before, after=fingerprint(after)))
            prev = after
    if fingerprint(prev) != fingerprint(final):
        raise NativeUnavailable("实时执行计划与预览不符")
    return dict(token=secrets.token_urlsafe(32), expires=time.monotonic()+180, rev=lib.revision,
                window=w, steps=gestures, original=lib.key, draft=safeio.sha(safeio.read_stable(lib.dfile)))


def summary(plan):
    return dict(token=plan["token"], count=len(plan["steps"]),
                targets=[dict(t, label=t["role"] + " · " + t["label"]) for s in plan["steps"] for t in s["targets"]],
                instructions="仅支持停靠的深色笔触列表。排序时两行须同时可见，跨组时两个标签须同时可见。")
