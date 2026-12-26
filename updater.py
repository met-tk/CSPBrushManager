"""Portable updates. Only a verified stable GitHub release can replace program files."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text(encoding="ascii").strip()
REPOSITORY = "met-tk/CSPBrushManager"
RELEASES = f"https://github.com/{REPOSITORY}/releases"
API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"
MANIFEST = RELEASES + "/latest/download/CSPBrushManager-updates.json"
CDNS = {"release-assets.githubusercontent.com", "github-releases.githubusercontent.com",
        "objects.githubusercontent.com"}
APPLICATION = (
    "CSPBrushManager.exe", "README.md", "VERSION", "updater.py",
    "server.py", "library.py", "layout.py", "safeio.py", "stroke.py", "snapshots.py",
    "snapshot_restore.py", "catalog_restore.py",
    "csp_native.py", "native_plan.py", "native_execute.py", "native_desktop.py",
    "ui/index.html", "ui/app.css", "ui/app.js", "ui/mark.svg",
)
MAX_PACKAGE = 256 * 1024 * 1024
MAX_METADATA = 2 * 1024 * 1024
NUMBER = r"(?:0|[1-9][0-9]{0,5})"
SEMVER = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"


def version_key(version):
    if not isinstance(version, str) or not re.fullmatch(SEMVER, version):
        raise ValueError("版本号无效")
    return tuple(map(int, version.split(".")))


def select_release(manifest, current=VERSION):
    """Accept the same strict asset schema from the API and the official fallback."""
    if not isinstance(manifest, dict):
        raise ValueError("无法识别发布信息")
    tag = manifest.get("tag_name")
    if (not isinstance(tag, str) or not tag.startswith("v")
            or manifest.get("draft") is not False or manifest.get("prerelease") is not False
            or manifest.get("html_url") != f"{RELEASES}/tag/{tag}"):
        raise ValueError("无法确认正式版本来源")
    version = tag[1:]
    if version_key(version) <= version_key(current):
        return None
    name = f"CSPBrushManager-{version}-portable.zip"
    url = f"{RELEASES}/download/{tag}/{name}"
    assets = manifest.get("assets")
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name] if isinstance(assets, list) else []
    asset = matches[0] if len(matches) == 1 else {}
    size, digest = asset.get("size"), asset.get("digest")
    if (asset.get("state") != "uploaded" or asset.get("browser_download_url") != url
            or type(size) is not int or not 0 < size <= MAX_PACKAGE
            or not isinstance(digest, str) or not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest)):
        raise ValueError("发布页缺少可校验的便携更新包")
    notes = manifest.get("body")
    notes = re.split(r"^## (?:下载|验证|SHA-256)", notes, flags=re.M)[0].strip() if isinstance(notes, str) else ""
    return dict(version=version, notes=notes[:1200], url=url, size=size, sha256=digest[7:].lower())


class TrustedRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        address = urllib.parse.urlsplit(newurl)
        if (address.scheme != "https" or not (address.netloc in CDNS or
                re.fullmatch(re.escape(RELEASES) + rf"/download/v{SEMVER}/CSPBrushManager-updates\.json", newurl))):
            raise ValueError("更新源重定向到未知地址")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"CSPBrushManager/{VERSION}",
                                               "Accept-Encoding": "identity"})
    response = urllib.request.build_opener(TrustedRedirect).open(req, timeout=15)
    if response.status != 200:
        response.close()
        raise ValueError("服务器没有返回完整文件")
    return response


def check_latest():
    def fetch(url):
        with request(url) as source:
            return source.read(MAX_METADATA + 1)
    try:
        data = fetch(API)
    except OSError:
        data = fetch(MANIFEST)
    if len(data) > MAX_METADATA:
        raise ValueError("版本信息过大")
    try:
        manifest = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("无法读取版本信息") from None
    return select_release(manifest)


def private(path, directory=False):
    info = path.lstat()
    linked = stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    if linked or not valid:
        raise ValueError("更新目录包含链接或异常文件")


def update_dir(root):
    path = root / ".updates"
    path.mkdir(exist_ok=True)
    private(path, True)
    return path


def archive_entries(archive, version):
    """Check every name before opening any output, including Windows aliases."""
    seen, entries, total = set(), [], 0
    prefix = "CSPBrushManager/"
    for item in archive.infolist():
        name = item.orig_filename
        if not name.startswith(prefix):
            raise ValueError("更新包目录无效")
        name = name[len(prefix):]
        parts = name.split("/")
        total += item.file_size
        if len(entries) >= 6000 or total > MAX_PACKAGE * 3:
            raise ValueError("更新包解压大小超限")
        if (name.casefold() in seen or name != item.filename[len(prefix):] or len(name) > 215
                or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
                or item.external_attr & 0x400 or item.flag_bits & 1
                or any(not re.fullmatch(r"[a-zA-Z0-9_.+-]+", p) or p.endswith(".")
                       or re.fullmatch(r"(?i)(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?", p)
                       for p in parts)
                or not (name in APPLICATION or (parts[0] == ".runtime" and len(parts) > 1))):
            raise ValueError("更新包包含重复或不允许的路径")
        seen.add(name.casefold())
        entries.append((name, item))
    required = {*APPLICATION, ".runtime/python.exe", ".runtime/python312._pth", ".runtime/python312.dll"}
    if not required.issubset(name for name, _ in entries):
        raise ValueError("更新包缺少必需文件")
    if (archive.getinfo(prefix + "VERSION").file_size > 32 or
            archive.read(prefix + "VERSION").strip() != version.encode("ascii")):
        raise ValueError("更新包和发布版本不一致")
    return entries


def verify_package(path, release, target=None):
    private(path)
    with path.open("rb") as source:
        if (os.fstat(source.fileno()).st_size != release["size"] or
                hashlib.file_digest(source, "sha256").hexdigest() != release["sha256"]):
            raise ValueError("更新包校验失败，请重新下载")
        with zipfile.ZipFile(source) as archive:
            entries = archive_entries(archive, release["version"])
            if target is None:
                return
            target.mkdir()
            for name, item in entries:
                output = target / name
                output.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as src, output.open("xb") as dst:
                    shutil.copyfileobj(src, dst)


def download(release, path, cancel, progress):
    received, deadline = 0, time.monotonic() + 600
    with request(release["url"]) as response, path.open("xb") as stream:
        while chunk := response.read(128 * 1024):
            if cancel.is_set():
                raise InterruptedError()
            if time.monotonic() >= deadline:
                raise TimeoutError()
            received += len(chunk)
            if received > release["size"]:
                raise ValueError("更新包长度超过发布记录")
            stream.write(chunk)
            progress(received)
    verify_package(path, release)


def swap_files(root, job):
    """Leave user data, browser profiles and unknown top-level files untouched."""
    incoming, previous = job / "new", job / "previous"
    private(root / "ui", True)
    private(root / ".runtime", True)
    if (root / ".git").exists():
        raise ValueError("开发目录请通过 Git 更新")
    previous.mkdir()
    # Copy the old application first. The runtime is a single managed directory.
    for name in APPLICATION:
        private(root / name)
        (previous / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, previous / name)
    replaced = []
    runtime_saved = runtime_installed = False
    try:
        os.replace(root / ".runtime", previous / ".runtime")
        runtime_saved = True
        os.replace(job / "runtime", root / ".runtime")
        runtime_installed = True
        for name in APPLICATION:
            os.replace(incoming / name, root / name)
            replaced.append(name)
    except BaseException:
        # A locked file must not prevent the rest of the rollback. Keep any
        # previous copies that could not be restored in the failed job folder.
        failures = []
        for name in reversed(replaced):
            try:
                os.replace(previous / name, root / name)
            except OSError:
                failures.append(name)
        if runtime_installed:
            os.replace(root / ".runtime", job / "runtime")
        if runtime_saved:
            os.replace(previous / ".runtime", root / ".runtime")
        if failures:
            raise OSError("未能恢复 " + "、".join(failures))
        raise


def apply_after_exit(job, pid, marker):
    """Run in the staged runtime so Windows can release all installed files."""
    from ctypes import wintypes as win
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [win.DWORD, win.BOOL, win.DWORD]
    kernel.OpenProcess.restype = win.HANDLE
    kernel.OpenMutexW.argtypes = [win.DWORD, win.BOOL, win.LPCWSTR]
    kernel.OpenMutexW.restype = win.HANDLE
    kernel.WaitForSingleObject.argtypes = [win.HANDLE, win.DWORD]
    kernel.WaitForSingleObject.restype = win.DWORD
    kernel.CloseHandle.argtypes = [win.HANDLE]
    # Acquire handles before the parent receives a readiness signal. A reused
    # process id or a concurrently double-clicked launcher cannot race this swap.
    parent = kernel.OpenProcess(0x100000, False, pid)
    mutex = kernel.OpenMutexW(0x100000, False, "Local\\" + marker)
    if not parent or not mutex:
        raise OSError("启动器已退出")
    import server  # Smoke-test the staged package and its dependencies before exit.
    if server.ROOT != job / "new":
        raise ValueError("无法确认更新包运行环境")
    shutil.copytree(job / "new/.runtime", job / "runtime")
    print("ready", flush=True)
    if sys.stdin.readline().strip() != "apply":
        return
    try:
        if (kernel.WaitForSingleObject(mutex, 120000) not in (0, 0x80) or
                kernel.WaitForSingleObject(parent, 30000) != 0):
            raise OSError("等待启动器退出超时")
        swap_files(ROOT, job)
    except Exception:
        (job / "failed").touch()
    else:
        (job / "done").touch()
    finally:
        kernel.CloseHandle(parent)
        kernel.CloseHandle(mutex)
    subprocess.Popen([str(ROOT / "CSPBrushManager.exe")], cwd=ROOT, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)


def handoff(job, release, marker):
    # Never persist an executable pending-update descriptor across sessions.
    # The launcher closes its own verified window only after the worker is ready.
    private(job, True)
    verify_package(job / "package.zip", release, job / "new")
    process = subprocess.Popen(
        [str(job / "new/.runtime/python.exe"), "-I", "-B", "-X", "utf8", str(ROOT / "updater.py"),
         "--apply", job.name, str(os.getppid()), marker], cwd=job / "new",
        creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, close_fds=True)
    ready = threading.Event()
    def await_worker():
        if process.stdout.readline().strip() == b"ready":
            ready.set()
    threading.Thread(target=await_worker, daemon=True).start()
    try:
        deadline = time.monotonic() + 60
        while not ready.wait(.1):
            if process.poll() is not None or time.monotonic() > deadline:
                # No instruction has been sent. This child can only be staging
                # its private copy and has not touched the installation.
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
                raise ValueError("更新包启动检查失败，已保留当前版本")
        process.stdin.write(b"apply\n")
        process.stdin.flush()
    finally:
        process.stdin.close()
        process.stdout.close()


class Manager:
    def __init__(self, home, marker=None, root=ROOT):
        self.root, self.marker = root, marker
        self.settings = Path(home) / "update-settings.json"
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.cancel = threading.Event()
        self.phase, self.error = "idle", ""
        self.previous_failure = False
        self.release, self.job = None, None
        self.received = 0
        self.auto = True
        if self.settings.exists():
            try:
                self.auto = json.loads(self.settings.read_bytes()).get("auto") is True
            except (OSError, ValueError, AttributeError):
                self.auto = False
        self.block = ""
        if (root / ".git").exists():
            self.block = "开发目录请通过 Git 更新"
        elif not marker or not (root / ".runtime/python.exe").is_file():
            self.block = "请从便携版启动器打开管理器"

    def start(self):
        threading.Thread(target=self._schedule, daemon=True).start()

    def _schedule(self):
        if self.stop.wait(2.5):
            return
        self._previous_attempts()
        while not self.stop.is_set():
            with self.lock:
                if self.auto and self.phase in ("idle", "current", "error", "available") and not self.previous_failure:
                    self.command({"cmd": "update_check"})
            if self.stop.wait(6 * 3600):
                break

    def _previous_attempts(self):
        folder = self.root / ".updates"
        if not folder.exists():
            return
        try:
            private(folder, True)
            for job in folder.iterdir():
                if job == self.job or not re.fullmatch(r"stage-[a-z0-9_]{8}", job.name):
                    continue
                private(job, True)
                if ((job / "done").is_file() or
                        ((job / "downloading").is_file() and not (job / "new").exists())):
                    shutil.rmtree(job, ignore_errors=True)
                elif (job / "failed").is_file():
                    with self.lock:
                        if self.phase == "idle":
                            self.phase, self.error = "error", "上次更新未完成，请检查 .updates 目录后重试"
                            self.previous_failure = True
                    (job / "failed").rename(job / "reported")
        except (OSError, ValueError):
            pass  # Unavailable staging storage must not block startup.

    def status(self):
        with self.lock:
            release = self.release or {}
            return dict(phase=self.phase, current=VERSION, version=release.get("version", ""),
                        notes=release.get("notes", ""), received=self.received, total=release.get("size", 0),
                        error=self.error, auto=self.auto, canInstall=not self.block, installBlock=self.block)

    def command(self, body):
        from safeio import atomic, encode
        with self.lock:
            cmd = body["cmd"]
            if cmd == "update_status":
                return self.status()
            if self.stop.is_set() or self.phase == "installing":
                raise ValueError("管理器正在退出")
            if cmd == "update_auto":
                enabled = body.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("自动检查选项无效")
                self.settings.parent.mkdir(parents=True, exist_ok=True)
                private(self.settings.parent, True)
                atomic(self.settings, encode({"auto": enabled}), replace=True)
                self.auto = enabled
            elif cmd == "update_cancel":
                if self.phase in ("checking", "downloading"):
                    self.cancel.set()
                elif self.phase == "ready":
                    self._discard()
                    self.phase = "available"
            elif cmd == "update_check":
                if self.phase not in ("checking", "downloading", "ready"):
                    self.release = None
                    self.previous_failure = False
                    self._start("checking")
            elif cmd in ("update_download", "update_install"):
                if self.block or (self.root / ".git").exists():
                    raise ValueError(self.block or "开发目录请通过 Git 更新")
                if not self.release or body.get("version", self.release["version"]) != self.release["version"]:
                    raise ValueError("版本已变化，请重新检查")
                if cmd == "update_download" and self.phase in ("available", "error"):
                    self._start("downloading")
                elif cmd == "update_install" and self.phase == "ready" and body.get("version"):
                    try:
                        (self.job / "downloading").unlink()
                        handoff(self.job, self.release, self.marker)
                    except Exception:
                        self._discard()
                        self.phase, self.error = "error", "更新包启动检查失败，请重新下载"
                    else:
                        self.phase = "installing"
                else:
                    raise ValueError("请等待更新准备完成并确认版本")
            else:
                raise ValueError("未知更新操作")
            return self.status()

    def _start(self, phase):
        self.phase, self.error, self.received = phase, "", 0
        self.cancel.clear()
        threading.Thread(target=self._run, args=(phase,), daemon=True).start()

    def _discard(self):
        if self.job:
            shutil.rmtree(self.job, ignore_errors=True)
        self.job, self.received = None, 0

    def _progress(self, count):
        with self.lock:
            self.received = count

    def _run(self, phase):
        error = ""
        release = self.release
        try:
            if phase == "checking":
                release = check_latest()
            else:
                self.job = Path(tempfile.mkdtemp(prefix="stage-", dir=update_dir(self.root)))
                (self.job / "downloading").touch()
                download(release, self.job / "package.zip", self.cancel, self._progress)
        except ValueError as exc:
            error = str(exc)
        except urllib.error.HTTPError as exc:
            error = f"无法获取更新（HTTP {exc.code}）"
        except Exception:
            error = "无法检查更新，请检查网络后重试" if phase == "checking" else "下载失败，请检查网络和磁盘空间"
        with self.lock:
            if self.cancel.is_set():
                self._discard()
                self.phase = "idle" if phase == "checking" else "available"
            elif error:
                self._discard()
                self.phase, self.error = "error", error
            elif phase == "checking":
                self.release = release
                self.phase = "available" if release else "current"
            else:
                self.phase = "ready"

    def shutdown(self):
        with self.lock:
            self.stop.set()
            self.cancel.set()
            if self.phase == "ready":
                self._discard()


if __name__ == "__main__":
    if (len(sys.argv) != 5 or sys.argv[1] != "--apply"
            or not re.fullmatch(r"stage-[a-z0-9_]{8}", sys.argv[2])
            or not re.fullmatch(r"CSPBrushManager_[0-9a-f]{8}", sys.argv[4])):
        raise SystemExit(2)
    job = update_dir(ROOT) / sys.argv[2]
    private(job, True)
    if Path(sys.executable).resolve() != job / "new/.runtime/python.exe":
        raise SystemExit(2)
    apply_after_exit(job, int(sys.argv[3]), sys.argv[4])
