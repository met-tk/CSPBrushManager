r"""Windows-only launcher checks. Run from CSPBrushManager with portable Python.

    .\.runtime\python.exe -B -X utf8 tests\launcher_smoke.py --check
    .\.runtime\python.exe -B -X utf8 tests\launcher_smoke.py [--exe FILE]

The interactive checks run on a fresh, never-displayed desktop. There is no
fallback to the user's desktop. No CSP launch, foreground input or real
application data is needed. The first case copies the release EXE unchanged
and checks the warm paper theme on the native WebView2 frame.
The second compiles a temporary variant with exactly two browser candidates.
The third simulates an Edge page that never signals readiness. Use --case
to select a single check on systems where one browser cannot start.
"""
from __future__ import annotations

import argparse
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / ".qa"
sys.path.insert(0, str(ROOT / "tools"))
import package_portable as package

TITLE = "CSP 笔刷管理器"
TIMEOUT = 90
U32 = W.DWORD
HANDLE = W.HANDLE


def require(value, message):
    if not value:
        raise RuntimeError(message)


def win(value):
    if not value:
        raise C.WinError(C.get_last_error())
    return value


def checked(path, directory=False):
    require(path.is_absolute() and path.is_relative_to(ROOT), "Path outside project")
    for part in path.parents:
        package.checked(part, directory=True)
        if part == ROOT:
            break
    package.checked(path, directory=directory)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment(base):
    env = os.environ.copy()
    for key, sub in dict(APPDATA="user/AppData/Roaming", LOCALAPPDATA="user/AppData/Local",
                         USERPROFILE="user", TEMP="tmp", TMP="tmp", HOME="user").items():
        target = base / sub
        target.mkdir(exist_ok=True, parents=True)
        checked(target, directory=True)
        env[key] = str(target)
    return env


def fixture(env):
    template = ROOT / "lab/run/input/EditImageTool.todb"
    manifest = template.with_name("manifest.json")
    checked(template)
    checked(manifest)
    baseline = json.loads(manifest.read_bytes())["source"]["sha256"]
    require(sha(template) == baseline, "Test template changed")
    db = Path(env["APPDATA"]) / "CELSYSUserData/CELSYS/CLIPStudioPaintVer1_5_0/Tool/EditImageTool.todb"
    db.parent.mkdir(parents=True)
    with db.open("xb") as output:
        output.write(template.read_bytes())
    checked(db)
    require(not db.samefile(template) and sha(db) == baseline, "Test copy mismatch")
    return db, baseline


def chrome_path():
    for name in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if not os.environ.get(name):
            continue
        path = Path(os.environ[name]) / "Google/Chrome/Application/chrome.exe"
        if path.is_file() and path.is_absolute():
            return path.resolve(strict=True)
    raise RuntimeError("Chrome is required for the fallback test")


def compile_variant(base, exe, env, chrome):
    bad_edge = base / "msedge.exe"
    bad_edge.touch(exist_ok=False)  # Existing file, invalid PE: CreateProcess must fail.
    source = ROOT / "Launcher.cs"
    checked(source)
    code = source.read_text("utf-8-sig")
    method = re.compile(r"(?ms)^    private static List<string> BrowserPaths\(\)\s*\{.*?^    \}")
    require(len(method.findall(code)) == 1, "Please review the BrowserPaths signature")
    candidates = ", ".join('@"' + str(p).replace('"', '""') + '"' for p in (bad_edge, chrome))
    replacement = ("    private static List<string> BrowserPaths()\n    {\n"
                   "        return new List<string> { " + candidates + " };\n    }")
    variant = base / "Launcher.Test.cs"
    variant.write_text(method.sub(lambda _: replacement, code), encoding="utf-8")
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    require(compiler.is_file(), "Local .NET Framework compiler missing")
    subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                    "/codepage:65001", "/reference:System.Windows.Forms.dll", "/out:" + str(exe),
                    str(variant), str(ROOT / "installer/Distribution.cs")], cwd=base, env=env, check=True, timeout=45,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    checked(exe)


class Startup(C.Structure):
    _fields_ = [("cb", U32), ("reserved", W.LPWSTR), ("desktop", W.LPWSTR), ("title", W.LPWSTR),
                *[(x, U32) for x in ("x", "y", "w", "h", "xc", "yc", "fill", "flags")],
                ("show", W.WORD), ("pad", W.WORD), ("buf", C.c_void_p),
                ("stdin", HANDLE), ("stdout", HANDLE), ("stderr", HANDLE)]


class ProcessInfo(C.Structure):
    _fields_ = [("process", HANDLE), ("thread", HANDLE), ("pid", U32), ("tid", U32)]


class BasicLimit(C.Structure):
    _fields_ = [("cpu", C.c_int64), ("jobtime", C.c_int64), ("flags", U32),
                ("min", C.c_size_t), ("max", C.c_size_t), ("active", U32),
                ("affinity", C.c_size_t), ("priority", U32), ("sched", U32)]


class ExtendedLimit(C.Structure):
    _fields_ = [("basic", BasicLimit), ("io", C.c_uint64 * 6), ("memory", C.c_size_t * 4)]


class JobAccounting(C.Structure):
    _fields_ = [("times", C.c_int64 * 4), ("faults", U32), ("total", U32),
                ("active", U32), ("terminated", U32)]


def marker(directory):
    hash32 = 2166136261
    raw = (str(directory) + "\\").upper().encode("utf-16-le")
    for pos in range(0, len(raw), 2):
        hash32 = ((hash32 ^ int.from_bytes(raw[pos:pos+2], "little")) * 16777619) & 0xffffffff
    return f"CSPBrushManager_{hash32:08x}"


def bind(dll, name, result, *params):
    fn = getattr(dll, name)
    fn.restype = result
    fn.argtypes = params
    return fn


class Session:
    """Every executable is assigned to our own job while its main thread is suspended."""
    def __init__(self, exe, env):
        self.exe, self.env = exe, env
        self.key = marker(exe.parent)
        self.name = "BrushSmoke_" + secrets.token_hex(12)
        self.handles = []
        k = self.k = C.WinDLL("kernel32", use_last_error=True)
        u = self.u = C.WinDLL("user32", use_last_error=True)
        ptr, s, b = C.c_void_p, W.LPCWSTR, W.BOOL
        self.callback = C.WINFUNCTYPE(b, W.HWND, W.LPARAM)
        bind(k, "CloseHandle", b, HANDLE)
        bind(k, "CreateJobObjectW", HANDLE, ptr, s)
        bind(k, "SetInformationJobObject", b, HANDLE, C.c_int, ptr, U32)
        bind(k, "QueryInformationJobObject", b, HANDLE, C.c_int, ptr, U32, ptr)
        bind(k, "AssignProcessToJobObject", b, HANDLE, HANDLE)
        bind(k, "IsProcessInJob", b, HANDLE, HANDLE, C.POINTER(b))
        bind(k, "OpenProcess", HANDLE, U32, b, U32)
        bind(k, "QueryFullProcessImageNameW", b, HANDLE, U32, W.LPWSTR, C.POINTER(U32))
        bind(k, "CreateProcessW", b, s, W.LPWSTR, ptr, ptr, b, U32, ptr, s,
             C.POINTER(Startup), C.POINTER(ProcessInfo))
        bind(k, "ResumeThread", U32, HANDLE)
        bind(k, "TerminateProcess", b, HANDLE, U32)
        bind(k, "WaitForSingleObject", U32, HANDLE, U32)
        bind(k, "GetExitCodeProcess", b, HANDLE, C.POINTER(U32))
        bind(u, "CreateDesktopW", HANDLE, s, s, ptr, U32, U32, ptr)
        bind(u, "CloseDesktop", b, HANDLE)
        bind(u, "EnumDesktopWindows", b, HANDLE, self.callback, W.LPARAM)
        bind(u, "GetWindowThreadProcessId", U32, W.HWND, C.POINTER(U32))
        bind(u, "GetWindowTextW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        bind(u, "GetClassNameW", C.c_int, W.HWND, W.LPWSTR, C.c_int)
        bind(u, "GetPropW", HANDLE, W.HWND, s)
        bind(u, "IsWindowVisible", b, W.HWND)
        bind(u, "PostMessageW", b, W.HWND, U32, W.WPARAM, W.LPARAM)
        self.job = self.desktop = None

    def __enter__(self):
        self.job = win(self.k.CreateJobObjectW(None, None))
        try:
            limits = ExtendedLimit()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win(self.k.SetInformationJobObject(self.job, 9, C.byref(limits), C.sizeof(limits)))
            # No DESKTOP_SWITCHDESKTOP access. The desktop is never made visible.
            self.desktop = win(self.u.CreateDesktopW(self.name, None, None, 0, 0xC7, None))
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *_):
        if self.job:
            # WebView2 can still be flushing its private profile after the form
            # closes. Allow its own workers to finish before temporary cleanup.
            info = JobAccounting()
            deadline = time.monotonic() + 3
            while (time.monotonic() < deadline and
                   self.k.QueryInformationJobObject(self.job, 1, C.byref(info), C.sizeof(info), None)
                   and info.active):
                time.sleep(.05)
            self.k.CloseHandle(self.job)
        for proc in self.handles:
            self.k.WaitForSingleObject(proc, 3500)
            self.k.CloseHandle(proc)
        if self.desktop:
            self.u.CloseDesktop(self.desktop)

    def start(self):
        si, pi = Startup(), ProcessInfo()
        si.cb = C.sizeof(si)
        si.desktop = self.name
        block = C.create_unicode_buffer("\0".join(k+"="+v for k,v in
                                               sorted(self.env.items(), key=lambda pair: pair[0].upper()))+"\0")
        flags = 4 | 0x400 | subprocess.CREATE_NO_WINDOW  # suspended, Unicode environment
        args = C.create_unicode_buffer('"' + str(self.exe) + '"')
        win(self.k.CreateProcessW(str(self.exe), args, None, None, False, flags,
                                  block, str(self.exe.parent), C.byref(si), C.byref(pi)))
        self.handles.append(pi.process)
        try:
            win(self.k.AssignProcessToJobObject(self.job, pi.process))
            if self.k.ResumeThread(pi.thread) == 0xffffffff:
                raise C.WinError(C.get_last_error())
        except BaseException:
            # Only the child just created in a suspended state, never an existing process.
            self.k.TerminateProcess(pi.process, 1)
            raise
        finally:
            self.k.CloseHandle(pi.thread)
        return pi.process

    def owner_image(self, pid):
        handle = self.k.OpenProcess(0x1000, False, pid)
        if not handle:
            return None
        try:
            mine = W.BOOL()
            if not self.k.IsProcessInJob(handle, self.job, C.byref(mine)) or not mine.value:
                return None
            image = C.create_unicode_buffer(32768)
            length = U32(len(image))
            if self.k.QueryFullProcessImageNameW(handle, 0, image, C.byref(length)):
                return Path(image.value)
        finally:
            self.k.CloseHandle(handle)
        return None

    def windows(self, diagnostics=False):
        found, errors = [], []
        u = self.u
        @self.callback
        def scan(hwnd, _):
            try:
                if not u.IsWindowVisible(hwnd) or (not diagnostics and not u.GetPropW(hwnd, self.key)):
                    return True
                pid, title, cls = U32(), C.create_unicode_buffer(512), C.create_unicode_buffer(120)
                u.GetWindowThreadProcessId(hwnd, C.byref(pid))
                image = self.owner_image(pid.value)
                if not image:
                    return True
                u.GetClassNameW(hwnd, cls, len(cls))
                u.GetWindowTextW(hwnd, title, len(title))
                if diagnostics:
                    status = ("ready" if TITLE in title.value else "starting" if "正在打开笔刷库" in title.value
                              else "loopback" if "127.0.0.1" in title.value else "other")
                    found.append((image.name,cls.value,status,bool(u.GetPropW(hwnd,self.key))))
                    return True
                if image.name.lower() == self.exe.name.lower() and TITLE in title.value:
                    found.append((hwnd, pid.value, image))
                    return True
                if image.name.lower() not in ("msedge.exe", "chrome.exe"):
                    return True
                if cls.value == "Chrome_WidgetWin_1" and TITLE in title.value:
                    found.append((hwnd, pid.value, image))
            except Exception as exc:
                errors.append(exc)
            return True
        # A newly created desktop may have no windows to enumerate yet.
        C.set_last_error(0)
        if not u.EnumDesktopWindows(self.desktop, scan, 0) and C.get_last_error():
            raise C.WinError(C.get_last_error())
        if errors:
            raise errors[0]
        return found

    def wait_clean_exit(self, proc, timeout):
        require(self.k.WaitForSingleObject(proc, int(timeout*1000)) == 0, "Launcher did not exit in time")
        code = U32()
        win(self.k.GetExitCodeProcess(proc, C.byref(code)))
        require(code.value == 0, f"Launcher exit status {code.value}")

    def check_paper_frame(self, hwnd):
        """Render only our private host into memory, without capturing the desktop."""
        u, g = self.u, C.WinDLL("gdi32", use_last_error=True)
        num = C.c_int
        bind(u, "GetClientRect", W.BOOL, W.HWND, C.POINTER(W.RECT))
        bind(u, "ClientToScreen", W.BOOL, W.HWND, C.POINTER(W.POINT))
        bind(u, "PrintWindow", W.BOOL, W.HWND, W.HDC, U32)
        bind(u, "SendMessageTimeoutW", W.LPARAM, W.HWND, U32, W.WPARAM, W.LPARAM,
             U32, U32, C.POINTER(C.c_size_t))
        bind(u, "GetWindowDpiAwarenessContext", HANDLE, W.HWND)
        bind(u, "SetThreadDpiAwarenessContext", HANDLE, HANDLE)
        bind(g, "CreateCompatibleDC", W.HDC, W.HDC)
        bind(g, "CreateBitmap", HANDLE, num, num, U32, U32, C.c_void_p)
        bind(g, "SelectObject", HANDLE, W.HDC, HANDLE)
        bind(g, "GetPixel", U32, W.HDC, num, num)
        bind(g, "DeleteObject", W.BOOL, HANDLE)
        bind(g, "DeleteDC", W.BOOL, W.HDC)

        # Coordinates and the two-pixel inset must be in the host's physical pixels.
        previous = win(u.SetThreadDpiAwarenessContext(win(u.GetWindowDpiAwarenessContext(hwnd))))
        dc = bitmap = old = None
        try:
            rect, origin = W.RECT(), W.POINT()
            win(u.GetClientRect(hwnd, C.byref(rect)))
            win(u.ClientToScreen(hwnd, C.byref(origin)))
            w, h = rect.right, rect.bottom
            require(w > 64 and h > 64, "Invalid launcher client bounds")
            # HTLEFT, HTRIGHT, HTTOP and HTBOTTOM. Do not drive the mouse.
            edges = [(2, h//2, 10), (w-3, h//2, 11), (w//2, 2, 12), (w//2, h-3, 15)]
            for x, y, hit in edges:
                pos = ((origin.x + x) & 0xffff) | (((origin.y + y) & 0xffff) << 16)
                result = C.c_size_t()
                win(u.SendMessageTimeoutW(hwnd, 0x0084, 0, pos, 2, 3000, C.byref(result)))
                require(result.value == hit, f"Resize hit at {(x, y)} was {result.value}, expected {hit}")

            dc = win(g.CreateCompatibleDC(None))
            bitmap = win(g.CreateBitmap(w, h, 1, 32, None))
            old = win(g.SelectObject(dc, bitmap))
            # PW_CLIENTONLY | PW_RENDERFULLCONTENT. Without full rendering the
            # inactive desktop can return a successful but entirely black bitmap.
            win(u.PrintWindow(hwnd, dc, 0x03))
            colors = [g.GetPixel(dc, x, y) for x, y, _ in edges]
            require(colors == [0xf3f7f8]*4, f"Expected warm paper #f8f7f3, got COLORREF {colors!r}")
        finally:
            if old:
                g.SelectObject(dc, old)
            if bitmap:
                g.DeleteObject(bitmap)
            if dc:
                g.DeleteDC(dc)
            win(u.SetThreadDpiAwarenessContext(previous))

    def check_restore(self, hwnd, found):
        bind(self.u, "IsZoomed", W.BOOL, W.HWND)
        self.check_paper_frame(hwnd)
        for command, maximized in ((0xf030, True), (0xf120, False)):  # SC_MAXIMIZE, SC_RESTORE
            require(self.windows() == found, "Private window changed before frame test")
            win(self.u.PostMessageW(hwnd, 0x0112, command, 0))  # WM_SYSCOMMAND
            deadline = time.monotonic() + 8
            while bool(self.u.IsZoomed(hwnd)) != maximized:
                require(time.monotonic() < deadline, "Private window did not change state")
                time.sleep(.05)
        require(self.windows() == found, "Private window changed after restore")
        self.check_paper_frame(hwnd)
        print("PASS native warm paper #f8f7f3 and four resize hits at startup and after restore", flush=True)

    def run(self, fallback, chrome, paper=False):
        first = self.start()
        until = time.monotonic() + TIMEOUT
        while time.monotonic() < until:
            require(self.k.WaitForSingleObject(first, 0) == 258, "Launcher exited without a ready window")
            found = self.windows()
            if found:
                break
            state = self.windows(diagnostics=True)
            if any(row[0] == self.exe.name and row[1].startswith("WindowsForms10.") and row[2] == "ready" and not row[3] for row in state):
                dumps = {p.name: len(list(p.glob("Crashpad/**/*.dmp")))
                         for p in self.exe.parent.glob(".browser*")}
                raise RuntimeError(f"Launcher error on private desktop. Browser diagnostic dump counts {dumps}")
            time.sleep(.15)
        else:
            raise TimeoutError("No tagged browser window on private desktop; no default-desktop retry")
        require(len(found) == 1, "Unexpected window count")
        hwnd, pid, image = found[0]
        if fallback:
            require(image.samefile(chrome), "Fallback did not start the expected Chrome binary")
        self.wait_clean_exit(self.start(), 12)
        time.sleep(.6)
        require(self.windows() == found and self.k.WaitForSingleObject(first, 0) == 258,
                "Second launch changed the primary instance")
        if paper and image.samefile(self.exe):
            self.check_restore(hwnd, found)
        # Recheck identity just before addressing this window. No keyboard or mouse input.
        owner = U32()
        self.u.GetWindowThreadProcessId(hwnd, C.byref(owner))
        require(owner.value == pid and self.owner_image(pid) == image and self.u.GetPropW(hwnd, self.key),
                "Window owner changed")
        win(self.u.PostMessageW(hwnd, 0x0010, 0, 0))  # WM_CLOSE
        self.wait_clean_exit(first, 25)
        require(not self.windows(), "Application remained open")
        return image.name


def installed_variant(base, exe, env):
    # Route the two Known Folder lookups into an isolated profile. Do not expose a
    # shipping command-line switch which could redirect an installation or its data.
    stub = base / "KnownFolder.cs"
    stub.write_text('using System;\n'
                    '[assembly: System.Reflection.AssemblyVersion("' + package.VERSION + '.0")]\n'
                    'internal static class SandboxIntegration { internal static string LocalDirectory() { '
                    'return Environment.GetEnvironmentVariable("LOCALAPPDATA"); } }', encoding="utf-8")
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([str(compiler), "/nologo", "/target:winexe", "/platform:x64", "/optimize+",
                    "/codepage:65001", "/reference:System.Windows.Forms.dll", "/define:INSTALLER_TEST",
                    "/out:" + str(exe), str(ROOT / "Launcher.cs"), str(ROOT / "installer/Distribution.cs"),
                    str(stub)], cwd=base, env=env, check=True, timeout=45, creationflags=subprocess.CREATE_NO_WINDOW)
    app = exe.parent
    record = dict(appId="io.github.met-tk.CSPBrushManager", installed=True, version=package.VERSION)
    (app / "installed.json").write_text(json.dumps(record, separators=(",", ":")), encoding="utf-8")
    (app / "Uninstall.exe").touch()
    service = app / "server.py"
    redirect = ("import os, pathlib, updater\n_local = pathlib.Path(os.environ['LOCALAPPDATA'])\n"
                "updater.install_paths = lambda: (_local / 'Programs/CSPBrushManager', _local / 'CSPBrushManager')\n")
    service.write_text(redirect + service.read_text("utf8"), encoding="utf8")


def run_case(root, source, entries, chrome, name, static):
    base = root / name
    env = environment(base)
    local = Path(env["LOCALAPPDATA"])
    app = local / "Programs/CSPBrushManager" if name == "installed" else base / "app"
    storage = local / "CSPBrushManager" if name == "installed" else app
    app.mkdir(parents=True)
    (storage / "data").mkdir(parents=True)
    (storage / "data/update-settings.json").write_text('{"auto":false}', encoding="utf-8")
    if name == "release":
        (storage / "data/preferences.json").write_text(
            json.dumps(dict(theme="paper", follow=False, database="", program="")), encoding="utf-8")
    db, baseline = fixture(env)
    exe = app / "CSPBrushManager.exe"
    for relative, digest in entries.items():
        if relative == exe.name:
            continue
        target = app / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package.source_path(relative), target)
        require(package.digest(target.read_bytes()) == digest, "Package source changed: " + relative)
    if name == "installed":
        installed_variant(base, exe, env)
    elif name == "fallback":
        compile_variant(base, exe, env, chrome)
    else:
        shutil.copyfile(source, exe)
        checked(exe)
        require(sha(source) == sha(exe), "Launcher copy mismatch")
    if name == "stalled":
        # Fail before the JavaScript ready signal on Edge only. Test the
        # *unchanged* production launcher against a real, unready app window.
        js = app / "ui/app.js"
        js.write_text("if (/Edg\\//.test(navigator.userAgent)) throw Error('QA renderer stalled');\n"
                      + js.read_text("utf8"), encoding="utf8")
    if static:
        print("PASS", name, "staged", sha(exe), "(no processes launched except compiler)", flush=True)
        return
    fallback = name in ("fallback", "stalled")
    with Session(exe, env) as session:
        browser = session.run(fallback, chrome, paper=name == "release")
    if name == "installed":
        require((storage / ".browser").is_dir(), "Installed browser data is missing")
        require(not (app / "data").exists() and not list(app.glob(".browser*")), "Data leaked to program directory")
    if fallback:
        require((app / ".browser").is_dir() and (app / ".browser-chrome").is_dir(),
                "Expected an attempted Edge launch before the separate Chrome profile")
    require(sha(db) == baseline, "The private database copy changed")
    require(not (storage / "data/draft.json").exists(), "Unexpected draft")
    print("PASS", name, browser, "startup, duplicate launch, close, unchanged fixture", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Private-desktop launcher checks")
    parser.add_argument("--check", action="store_true", help="Check staging and compile only, without GUI")
    parser.add_argument("--exe", type=Path, default=ROOT / "CSPBrushManager.exe")
    parser.add_argument("--case", choices=("release","installed","fallback","stalled"))
    args = parser.parse_args()
    require(os.name == "nt" and C.sizeof(HANDLE) == 8, "64-bit Windows required")
    exe = args.exe.absolute()
    require(exe.suffix.lower() == ".exe" and exe.parent.resolve().is_relative_to(ROOT),
            "Use a reviewed launcher in this project")
    checked(exe)
    chrome = chrome_path()
    entries = package.manifest()
    QA.mkdir(exist_ok=True)
    checked(QA, directory=True)
    with tempfile.TemporaryDirectory(prefix="launch-", dir=QA) as work:
        root = Path(work)
        require(root.parent.resolve() == QA and root.name.startswith("launch-"), "Unsafe staging path")
        checked(root, directory=True)
        for name in ([args.case] if args.case else ("release", "installed", "fallback", "stalled")):
            run_case(root, exe, entries, chrome, name, args.check)


if __name__ == "__main__":
    main()
