"""Dual-channel GitHub updates with an explicit, verified handoff on Windows."""
from __future__ import annotations

import contextlib
import ctypes
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import queue
import re
import shutil
import socket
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
API = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=30"
MANIFEST = RELEASES + "/latest/download/CSPBrushManager-updates.json"
APP_ID = "io.github.met-tk.CSPBrushManager"
# OnKyou's reviewed mirror pool. The user must opt in before any third-party request.
MIRRORS = (
    "https://hk.gh-proxy.org", "https://ghproxy.icu", "https://fastfile.asfd.cn",
    "https://gh.monlor.com", "https://github.ihnic.com", "https://github.880824.xyz",
    "https://gh-proxy.gdpicp.top", "https://git.yylx.win",
)
MIRROR_LISTS = tuple("https://" + node + ".jsdelivr.net/gh/mihsian77/MirrorHub@main/active-nodes.json"
                     for node in ("cdn", "fastly", "gcore"))
SHARED_SUFFIXES = {"com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn", "co.uk", "eu.org",
                   "nyc.mn", "dpdns.org", "xx.kg", "pages.dev", "workers.dev"}
PUBLIC_DOMAIN = r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}"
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


def install_paths():
    """Use the same known folder as the launcher and Setup, independent of the CWD."""
    if os.name != "nt":
        return None, None
    folder = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x1c, None, 0, folder) != 0 or not folder.value:
        raise OSError("无法定位当前用户目录")
    base = Path(folder.value)
    return base / "Programs" / "CSPBrushManager", base / "CSPBrushManager"


def distribution(root=ROOT):
    """Never apply a portable zip to an installation with a damaged/moved marker."""
    install, storage = install_paths()
    marker = root / "installed.json"
    if root != install and not os.path.lexists(marker):
        return "portable", root
    if root != install:
        raise ValueError("请从原安装目录启动，或重新安装管理器")
    try:
        private(root, True)
        private(marker)
        if marker.stat().st_size > 1024 or json.loads(marker.read_bytes()) != {
                "appId": APP_ID, "installed": True, "version": VERSION}:
            raise ValueError()
        private(root / "Uninstall.exe")
        if os.path.lexists(storage):
            private(storage, True)
    except (OSError, ValueError, RecursionError):
        raise ValueError("安装标记异常，请使用安装包修复管理器") from None
    return "installed", storage


def package_name(version, channel):
    suffix = {"installed": "setup-win-x64.exe", "portable": "portable.zip"}[channel]
    return f"CSPBrushManager-{version}-{suffix}"


def asset_info(manifest, name, limit):
    assets = manifest.get("assets")
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name] if isinstance(assets, list) else []
    asset = matches[0] if len(matches) == 1 else {}
    url = f"{RELEASES}/download/{manifest['tag_name']}/{name}"
    size = asset.get("size")
    if (asset.get("state") != "uploaded" or asset.get("browser_download_url") != url
            or type(size) is not int or not 0 < size <= limit):
        raise ValueError("发布页缺少可校验的更新文件 " + name)
    return url, size, asset.get("digest")


def official_checksum(manifest, version, name):
    url, length, digest = asset_info(manifest, f"CSPBrushManager-{version}-SHA256SUMS.txt", 256 * 1024)
    try:
        data = fetch_bytes(url, length)
    except (OSError, http.client.HTTPException):
        # The official release is already known. Never replace it with mirror metadata.
        raise ValueError("无法获取官方校验清单，请稍后重试") from None
    if len(data) != length or (digest is not None and digest != "sha256:" + hashlib.sha256(data).hexdigest()):
        raise ValueError("校验清单与发布记录不符")
    matches = re.findall(rb"^([a-fA-F0-9]{64}) [ *]" + re.escape(name.encode("ascii")) + rb"\r?$", data, re.M)
    if len(matches) != 1:
        raise ValueError("校验清单缺少唯一的文件记录")
    return "sha256:" + matches[0].decode("ascii")


def select_release(manifest, current=VERSION, channel="portable", *, checksums=False):
    """Handle GitHub's list and the single-release feed supported since 1.6."""
    if isinstance(manifest, list):
        if not manifest:
            return None
        stable = {}
        for item in manifest:
            if not isinstance(item, dict):
                raise ValueError("无法识别发布信息")
            if item.get("draft") is True or item.get("prerelease") is True:
                continue
            tag = item.get("tag_name")
            if not isinstance(tag, str) or not re.fullmatch("v" + SEMVER, tag) or tag in stable:
                raise ValueError("正式版本标记异常")
            stable[tag] = item
        if not stable:
            return None
        manifest = stable[max(stable, key=lambda tag: version_key(tag[1:]))]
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
    name = package_name(version, channel)
    url, size, digest = asset_info(manifest, name, MAX_PACKAGE)
    if digest is None and checksums:
        digest = official_checksum(manifest, version, name)
    if not isinstance(digest, str) or not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest):
        raise ValueError("更新包缺少有效的 SHA-256")
    notes = manifest.get("body")
    notes = re.split(r"^## (?:下载|验证|SHA-256)", notes, flags=re.M)[0].strip() if isinstance(notes, str) else ""
    return dict(version=version, notes=notes[:1200], url=url, size=size, sha256=digest[7:].lower(),
                channel=channel)


class TrustedRedirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        address = urllib.parse.urlsplit(newurl)
        original = urllib.parse.urlsplit(req.full_url) if req else None
        same_mirror = (original and "https://" + original.netloc in MIRRORS and
                       address.netloc == original.netloc and address.path.startswith("/" + RELEASES + "/"))
        tagged = (req and req.full_url == MANIFEST and
                  re.fullmatch(re.escape(RELEASES) + rf"/download/v{SEMVER}/CSPBrushManager-updates\.json", newurl))
        if address.scheme != "https" or not (address.netloc in CDNS or same_mirror or tagged):
            raise ValueError("更新源重定向到未知地址")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def request(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"CSPBrushManager/{VERSION}",
                                               "Accept-Encoding": "identity"})
    mirror = "https://" + urllib.parse.urlsplit(url).netloc in MIRRORS
    timeout = 6 if url in MIRROR_LISTS else 8 if mirror else 15
    response = urllib.request.build_opener(TrustedRedirect).open(req, timeout=timeout)
    if response.status != 200:
        response.close()
        raise ValueError("服务器没有返回完整文件")
    return response


def fetch_bytes(url, limit):
    with request(url) as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError("版本信息过大")
    return data


def read_feed(url, channel, current=VERSION):
    data = fetch_bytes(url, MAX_METADATA)
    try:
        manifest = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("无法读取版本信息") from None
    return select_release(manifest, current, channel, checksums=url in (API, MANIFEST))


def mirror_apex(domain):
    labels = domain.lower().split(".")
    suffix = ".".join(labels[-2:])
    return ".".join(labels[-3:]) if suffix in SHARED_SUFFIXES else suffix


def mirror_nodes(data):
    """MirrorHub supplies optional corroboration, never an executable download URL."""
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        return []
    candidates = []
    for entry in data["nodes"]:
        if (not isinstance(entry, dict) or entry.get("category") != "universal_proxy"
                or entry.get("verified") is not True or not isinstance(entry.get("capabilities"), list)
                or "release" not in entry["capabilities"] or not isinstance(entry.get("domain"), str)):
            continue
        host = entry["domain"].strip().lower()
        if (len(host) > 253 or not re.fullmatch(PUBLIC_DOMAIN, host)
                or host.endswith((".local", ".internal", ".localhost", ".lan", ".home", ".arpa"))
                or host in SHARED_SUFFIXES):
            continue
        latency = entry.get("latency_ms")
        if type(latency) not in (int, float) or not 0 <= latency < 60000:
            latency = 60000
        candidates.append((latency, host))
    excluded = {"github.com", "githubusercontent.com", "jsdelivr.net", "github.io"}
    excluded.update(mirror_apex(urllib.parse.urlsplit(base).hostname) for base in MIRRORS)
    result = []
    for _, host in sorted(candidates):
        apex = mirror_apex(host)
        if apex not in excluded:
            result.append(host)
            excluded.add(apex)
            if len(result) == 12:
                break
    return result


def dynamic_nodes(cancel):
    for url in MIRROR_LISTS:
        if cancel and cancel.is_set():
            raise InterruptedError()
        try:
            nodes = mirror_nodes(json.loads(fetch_bytes(url, 64 * 1024)))
            if nodes:
                return nodes
        except (OSError, ValueError, RecursionError, http.client.HTTPException):
            continue
    return []


class PublicConnection(http.client.HTTPSConnection):
    """Pin a public address for the TLS handshake. Dynamic hosts cannot redirect or reach a LAN."""
    def connect(self):
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        if not addresses or any(not public_address(item[4][0]) for item in addresses):
            raise ValueError("备用节点地址不允许")
        family, kind, protocol, _, address = addresses[0]
        with socket.socket(family, kind, protocol) as raw:
            raw.settimeout(self.timeout)
            raw.connect(address)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def public_address(value):
    address = ipaddress.ip_address(value)
    return (address.is_global and not address.is_multicast and not address.is_reserved
            and not getattr(address, "ipv4_mapped", None) and not getattr(address, "scope_id", None))


def corroborate(host, channel):
    with contextlib.closing(PublicConnection(host, timeout=8)) as connection:
        connection.request("GET", "/" + MANIFEST, headers={"User-Agent": f"CSPBrushManager/{VERSION}"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError("备用节点无法确认发布信息")
            data = response.read(MAX_METADATA + 1)
            if len(data) > MAX_METADATA:
                raise ValueError("版本信息过大")
    return select_release(json.loads(data), current="0.0.0", channel=channel)


def mirror_consensus(channel, cancel):
    """Require two independent roots, including a vote from the built-in pool."""
    votes = {}

    def probes(sources, dynamic):
        results = queue.Queue()

        def probe(host):
            try:
                release = (corroborate(host, channel) if dynamic else
                           read_feed("https://" + host + "/" + MANIFEST, channel, current="0.0.0"))
            except Exception:
                release = None
            results.put((host, release))

        for offset in range(0, len(sources), 4):
            if cancel and cancel.is_set():
                raise InterruptedError()
            group = sources[offset:offset+4]
            for host in group:
                threading.Thread(target=probe, args=(host,), daemon=True).start()
            pending = len(group)
            while pending:
                if cancel and cancel.is_set():
                    raise InterruptedError()
                try:
                    host, release = results.get(timeout=.1)
                except queue.Empty:
                    continue
                pending -= 1
                if not release:
                    continue
                key = (release["version"], release["url"], release["size"], release["sha256"])
                if dynamic and key not in votes:
                    continue
                chosen, origins = votes.setdefault(key, (release, {}))
                origins.setdefault(mirror_apex(host), "https://" + host)
                if len(origins) >= 2:
                    chosen["mirror_bases"] = tuple(origin for origin in origins.values() if origin in MIRRORS)
                    return chosen
        return None

    winner = probes([urllib.parse.urlsplit(base).hostname for base in MIRRORS], False)
    if not winner and votes:
        winner = probes(dynamic_nodes(cancel), True)
    if not winner:
        raise ValueError("镜像未能交叉确认版本，请稍后重试")
    return winner if version_key(winner["version"]) > version_key(VERSION) else None


def check_latest(channel="portable", mirrors=False, cancel=None):
    # Only unavailability permits fallback. A malformed official response is terminal.
    for url, source in ((API, "github"), (MANIFEST, "manifest")):
        if cancel and cancel.is_set():
            raise InterruptedError()
        try:
            release = read_feed(url, channel)
            break
        except (OSError, http.client.HTTPException):
            if url == MANIFEST and not mirrors:
                raise
    else:
        source = "mirrors"
        release = mirror_consensus(channel, cancel)
    if release:
        release.update(source=source, mirrors=mirrors)
    return release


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


def verify_setup(path, version):
    """Check fixed file version and identity without running code from the download."""
    api = ctypes.WinDLL("version", use_last_error=True)
    size = api.GetFileVersionInfoSizeW(str(path), None)
    if not 0 < size <= 1024 * 1024:
        raise ValueError("安装包缺少版本信息")
    buf = ctypes.create_string_buffer(size)
    if not api.GetFileVersionInfoW(str(path), 0, size, buf):
        raise ValueError("无法读取安装包版本")

    def field(name, kind, minimum):
        ptr = ctypes.POINTER(kind)()
        length = ctypes.c_uint()
        if not api.VerQueryValueW(buf, name, ctypes.byref(ptr), ctypes.byref(length)) or length.value < minimum:
            raise ValueError("安装包标识不完整")
        return ptr
    info = field("\\", ctypes.c_uint32, 16)
    actual = info[2] >> 16, info[2] & 65535, info[3] >> 16, info[3] & 65535
    language = field(r"\VarFileInfo\Translation", ctypes.c_uint16, 4)
    prefix = rf"\StringFileInfo\{language[0]:04x}{language[1]:04x}"
    title = field(prefix + r"\FileDescription", ctypes.c_wchar, 1)
    if (info[0] != 0xFEEF04BD or actual != (*version_key(version), 0)
            or ctypes.wstring_at(title) != "CSP Brush Manager Setup"):
        raise ValueError("安装包的应用标识或版本不匹配")


def verify_digest(source, release):
    if (os.fstat(source.fileno()).st_size != release["size"] or
            hashlib.file_digest(source, "sha256").hexdigest() != release["sha256"]):
        raise ValueError("更新包校验失败，请重新下载")


@contextlib.contextmanager
def locked_setup(path, release):
    """Keep write/delete sharing disabled from final verification through CreateProcess."""
    import msvcrt
    from ctypes import wintypes as win
    private(path)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [win.LPCWSTR, win.DWORD, win.DWORD, win.LPVOID, win.DWORD, win.DWORD, win.HANDLE]
    kernel.CreateFileW.restype = win.HANDLE
    handle = kernel.CreateFileW(str(path), 0x80000000, 1, None, 3, 0x00200000, None)
    if handle == win.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except Exception:
        kernel.CloseHandle(win.HANDLE(handle))
        raise
    with os.fdopen(fd, "rb") as source:
        verify_digest(source, release)
        verify_setup(path, release["version"])
        yield


def verify_package(path, release, target=None):
    private(path)
    with path.open("rb") as source:
        verify_digest(source, release)
        if release.get("channel") == "installed":
            if target is not None:
                raise ValueError("安装包不能作为便携更新解压")
            return verify_setup(path, release["version"])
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


class TransportError(OSError):
    pass


def chunks(url):
    try:
        with request(url) as response:
            while data := response.read(128 * 1024):
                yield data
    except (OSError, http.client.HTTPException) as error:
        raise TransportError() from error


def download(release, path, cancel, progress):
    urls = [release["url"]]
    if release.get("mirrors"):
        preferred = tuple(base for base in release.get("mirror_bases", ()) if base in MIRRORS)
        bases = list(dict.fromkeys((*preferred, *MIRRORS)))[:6]
        urls.extend(base + "/" + release["url"] for base in bases)
    deadline = time.monotonic() + 600
    for index, url in enumerate(urls):
        if cancel.is_set():
            raise InterruptedError()
        received = 0
        if index:
            progress(0)
        try:
            with path.open("xb") as stream:
                for chunk in chunks(url):
                    if cancel.is_set():
                        raise InterruptedError()
                    if time.monotonic() >= deadline:
                        raise TimeoutError()
                    received += len(chunk)
                    if received > release["size"]:
                        raise ValueError("更新包长度超过发布记录")
                    stream.write(chunk)
                    progress(received)
        except TransportError:
            if cancel.is_set() or index == len(urls) - 1 or time.monotonic() >= deadline:
                raise
            # Never join partial responses or retry disk and verification failures as network errors.
            path.unlink()
            continue
        verify_package(path, release)
        return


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
    options = dict(creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                   stderr=subprocess.DEVNULL, close_fds=True)
    channel, storage = distribution()
    if release.get("channel", "portable") != channel or job.parent != storage / ".updates":
        raise ValueError("更新包类型或更新目录不匹配")
    if channel == "installed":
        path = job / "setup.exe"
        with locked_setup(path, release):
            process = subprocess.Popen([str(path), "--update", release["version"], str(os.getppid()), marker],
                                       cwd=job, **options)
    else:
        verify_package(job / "package.zip", release, job / "new")
        process = subprocess.Popen(
            [str(job / "new/.runtime/python.exe"), "-I", "-B", "-X", "utf8", str(ROOT / "updater.py"),
             "--apply", job.name, str(os.getppid()), marker], cwd=job / "new", **options)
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
        self.channel, self.storage = distribution(root)
        self.settings = Path(home) / "update-settings.json"
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.cancel = threading.Event()
        self.phase, self.error = "idle", ""
        self.previous_failure = False
        self.release, self.job = None, None
        self.received = 0
        self.auto, self.mirrors = True, False
        if self.settings.exists():
            try:
                settings = json.loads(self.settings.read_bytes())
                self.auto = settings.get("auto") is True
                self.mirrors = settings.get("mirrors") is True
            except (OSError, ValueError, AttributeError):
                self.auto = False
        self.block = ""
        if (root / ".git").exists():
            self.block = "开发目录请通过 Git 更新"
        elif not marker or not (root / ".runtime/python.exe").is_file():
            self.block = "请从启动器打开管理器"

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
        folder = self.storage / ".updates"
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
                        channel="development" if (self.root / ".git").exists() else self.channel,
                        mirrors=self.mirrors, source=release.get("source", ""),
                        error=self.error, auto=self.auto, canInstall=not self.block, installBlock=self.block)

    def command(self, body):
        from safeio import atomic, encode
        with self.lock:
            cmd = body["cmd"]
            if cmd == "update_status":
                return self.status()
            if self.stop.is_set() or self.phase == "installing":
                raise ValueError("管理器正在退出")
            if cmd in ("update_auto", "update_mirrors"):
                enabled = body.get("enabled")
                if type(enabled) is not bool:
                    raise ValueError("更新选项无效")
                if cmd == "update_mirrors" and self.phase in ("checking", "downloading", "ready"):
                    raise ValueError("请先结束当前更新")
                auto = enabled if cmd == "update_auto" else self.auto
                mirrors = enabled if cmd == "update_mirrors" else self.mirrors
                self.settings.parent.mkdir(parents=True, exist_ok=True)
                private(self.settings.parent, True)
                atomic(self.settings, encode({"auto": auto, "mirrors": mirrors}), replace=True)
                if self.mirrors != mirrors:
                    self.release, self.phase, self.error = None, "idle", ""
                self.auto, self.mirrors = auto, mirrors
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
                release = check_latest(self.channel, self.mirrors, self.cancel)
            else:
                self.job = Path(tempfile.mkdtemp(prefix="stage-", dir=update_dir(self.storage)))
                (self.job / "downloading").touch()
                filename = "setup.exe" if self.channel == "installed" else "package.zip"
                download(release, self.job / filename, self.cancel, self._progress)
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
