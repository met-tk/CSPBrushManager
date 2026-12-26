"""One-shot native execution. Only project-side backups, receipts and drafts are writable."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes as W
import os
from pathlib import Path
import secrets
import time

import csp_native as native
import layout
import safeio as io


@contextmanager
def exclusive():
    # Also coordinates distinct portable copies on this desktop.
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = W.HANDLE
    mutex = k.CreateMutexW(None, True, "Local\\CSPBrushManager-Native-v1")
    if not mutex or ctypes.get_last_error() == 183:
        if mutex:
            k.CloseHandle(W.HANDLE(mutex))
        raise ValueError("另一个管理器正在执行实时操作")
    try:
        yield
    finally:
        k.ReleaseMutex(W.HANDLE(mutex))
        k.CloseHandle(W.HANDLE(mutex))


def clean_path(p):
    if any(x.is_symlink() or x.is_junction() for x in (p, *p.parents)):
        raise ValueError("备份或工具库路径包含链接")


def snapshot(lib, plan):
    p = lib.home / "native" / io.stamp_name()
    clean_path(p)
    clean_path(lib.path)
    if p.resolve().is_relative_to(lib.path.parent.resolve()):
        raise ValueError("备份目录不得位于 CSP 工具库中")
    p.mkdir(parents=True, exist_ok=False)
    backup = p / lib.path.name
    raw = io.read_stable(lib.path)
    if io.sha(raw) != plan["original"] or io.sha(io.read_stable(lib.dfile)) != plan["draft"]:
        raise ValueError("操作前内容已变更，请核对后重新预检")
    io.atomic(backup, raw)
    io.atomic(p / "draft.json", io.encode(lib.draft))
    if io.read_stable(backup) != raw:
        raise ValueError("实时操作前的备份校验失败")
    io.atomic(p / "plan.json", io.encode(dict(source=str(lib.path), before=plan["original"], steps=plan["steps"])))
    return backup


def execute(lib, body, exe):
    plan, lib.live_plan = lib.live_plan, None
    token = body.get("token")
    if (not plan or body.get("confirm") != "native_apply" or not isinstance(token, str) or
            set(body) != {"cmd", "rev", "token", "confirm"} or not token.isascii() or
            not secrets.compare_digest(token, plan["token"]) or time.monotonic() > plan["expires"] or
            plan["rev"] != lib.revision or lib.conflict or not lib.run_state or not lib.draft["steps"]):
        raise ValueError("请重新核对实时操作，确认仅对本次预览有效")
    if native.current(expected_exe=exe) != plan["window"] or io.sha(exe.read_bytes()) != native.TESTED_IMAGE:
        raise ValueError("CSP 窗口或程序已改变，请重新预检")
    with exclusive():
        return run(lib, plan)


def run(lib, plan):
    from native_desktop import Desktop
    backup = snapshot(lib, plan)
    steps = plan["steps"]
    done = 0
    message = ""
    check = plan["draft"]
    last = None

    def check_draft():
        clean_path(lib.dfile)
        if io.sha(io.read_stable(lib.dfile)) != check:
            raise ValueError("草稿已被另一窗口修改")

    try:
        with Desktop(plan["window"], lib.path, check_draft) as driver:
            for idx, step in enumerate(steps, 1):
                check_draft()
                last = driver.perform(step, idx, len(steps))
                if native.fingerprint(layout.parse(last)) != step["after"]:
                    raise ValueError("保存结果与预演不一致")
                done += 1
                io.atomic(backup.parent / ("verified-%03d.json" % idx),
                          io.encode(dict(verified=idx, sha256=io.sha(last), layout=step["after"])))
        message = "CSP 已保存，逐项核对通过"
    except (ValueError, OSError, RuntimeError) as e:
        message = str(e) or "操作中断"
    except Exception as e:
        message = "操作中断，请核对 CSP 窗口和草稿（" + type(e).__name__ + "）"
    # Never submit the legacy writer here, even if CSP exited or a save timed out.
    # A verified prefix is only retired when the *entire* current tree still matches it.
    try:
        check_draft()
        # Losing focus can cause CSP to start a save while cancellation is
        # unwinding. Only repeat the read. Never replay an input or a save.
        until = time.monotonic() + 4
        while True:
            try:
                current = io.read_stable(lib.path)
                actual = layout.parse(current)
                if io.stamp(lib.path) is None:
                    raise ValueError("工具库暂不可用")
                break
            except (OSError, ValueError):
                if time.monotonic() >= until:
                    raise
                time.sleep(.12)
        check_draft()
        final_key = native.fingerprint(actual)
        if done and final_key == steps[done-1]["after"]:
            remaining = [s["op"] for s in steps[done:]]
            if remaining and native.fingerprint(layout.project(current, remaining)) != steps[-1]["after"]:
                raise ValueError("剩余草稿需要重新核对")
            from library import stamp_batch, shape
            pending = []
            if remaining:
                b = dict(ops=remaining, label="剩余实时操作 · " + str(len(remaining)) + " 项")
                stamp_batch(b, actual, layout.project(current, remaining))
                pending.append(b)
            check_draft()
            lib.save(dict(source=str(lib.path), steps=pending, redo=[], base=shape(actual) if pending else ""))
        elif done:
            message = "核验后布局又发生了变化，请检查 CSP 和草稿"
        lib.stamps = None
        lib.refresh(force=True)
        complete = (done == len(steps) and not lib.draft["steps"] and
                    native.fingerprint(lib.live) == steps[-1]["after"])
        result = dict(complete=complete, verified=done, total=len(steps), backup=str(backup), message=message)
        io.atomic(backup.parent / "result.json", io.encode(dict(**result, observed=io.sha(current))))
        return dict(**lib.state(), nativeResult=result)
    except (OSError, ValueError, RuntimeError) as exc:
        lib.stamps = None
        raise ValueError(f"已核验 {done} 项，最终回读未完成。请勿重复执行。备份位于 {backup}。{exc}") from exc
