r"""Verify application files or build the portable ZIP, SHA256SUMS and update feed."""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from updater import APPLICATION, REPOSITORY, VERSION, select_release, verify_package

DIST = ROOT / "dist"
ZIP_NAME = f"CSPBrushManager-{VERSION}-portable.zip"
SUMS_NAME = f"CSPBrushManager-{VERSION}-SHA256SUMS.txt"
FEED_NAME = "CSPBrushManager-updates.json"
PREFIX = "CSPBrushManager/"
# Python 3.12.14, NumPy 2.3.5 and Pillow 13.0.0 with their notices. This fingerprint
# covers all 1,097 names and contents, checked against the prior portable release.
# Review a changed runtime separately before updating either constant.
RUNTIME_COUNT = 1097
RUNTIME_SHA = "bf50d48297a7b7a4f9ac4d6d152f568193ddd2da359eff33e1ec82581e1f616a"


def checked(path: Path, directory: bool = False) -> None:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Refusing linked input or output: {path}")
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"Expected a directory: {path}")
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError(f"Expected a private regular file: {path}")


def runtime_files(directory: Path):
    checked(directory, directory=True)
    for item in directory.iterdir():
        if item.name.casefold() == "__pycache__" or item.suffix.lower() in (".pyc", ".pyo"):
            continue
        if stat.S_ISDIR(item.lstat().st_mode):
            yield from runtime_files(item)
        else:
            checked(item)
            yield item.relative_to(ROOT).as_posix()


def digest(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def launcher_version(exe: Path) -> str:
    # Read the fixed PE version resource without starting the launcher.
    api = ctypes.WinDLL("version", use_last_error=True)
    size = api.GetFileVersionInfoSizeW(str(exe), None)
    if not size:
        raise ctypes.WinError(ctypes.get_last_error())
    buf = ctypes.create_string_buffer(size)
    info = ctypes.POINTER(ctypes.c_uint32)()
    length = ctypes.c_uint()
    if not api.GetFileVersionInfoW(str(exe), 0, size, buf) or not api.VerQueryValueW(
            buf, "\\", ctypes.byref(info), ctypes.byref(length)):
        raise ctypes.WinError(ctypes.get_last_error())
    if length.value < 16 or info[0] != 0xFEEF04BD:
        raise ValueError("Missing launcher version resource")
    return f"{info[2] >> 16}.{info[2] & 65535}.{info[3] >> 16}.{info[3] & 65535}"


def manifest() -> dict[str, bytes]:
    checked(ROOT, directory=True)
    checked(ROOT / "ui", directory=True)
    entries = {}
    for name in APPLICATION:
        path = ROOT / name
        checked(path)
        data = path.read_bytes()
        if not data:
            raise ValueError(f"Empty application file: {name}")
        if name.endswith(".py"):
            compile(data, name, "exec")
        if name == "CSPBrushManager.exe" and launcher_version(path) != VERSION + ".0":
            raise ValueError("Stale launcher. Run build-launcher.ps1 before packaging.")
        if name == "VERSION" and data.decode("ascii").strip() != VERSION:
            raise ValueError("VERSION changed during packaging")
        entries[name] = digest(data)

    names = sorted(runtime_files(ROOT / ".runtime"))
    if len(names) != RUNTIME_COUNT:
        raise ValueError("Unexpected .runtime file set. Check for added files or missing dependencies.")
    fingerprint = hashlib.sha256()
    for name in names:
        entries[name] = digest((ROOT / name).read_bytes())
        fingerprint.update(name.encode("utf-8") + b"\0" + entries[name])
    if fingerprint.hexdigest() != RUNTIME_SHA:
        raise ValueError("Runtime paths or contents differ from the verified portable runtime.")
    return entries


def write_zip(path: Path, entries: dict[str, bytes]) -> str:
    with path.open("x+b") as stream:
        with zipfile.ZipFile(stream, "w") as archive:
            for name, expected in entries.items():
                source = ROOT / name
                checked(source)
                data = source.read_bytes()
                if digest(data) != expected:
                    raise ValueError(f"Source changed during packaging: {name}")
                # Stable timestamps, permissions, ordering and compression across builds.
                member = zipfile.ZipInfo(PREFIX + name)
                member.create_system = 0
                member.external_attr = 0x20
                archive.writestr(member, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        stream.flush()
        os.fsync(stream.fileno())
        with zipfile.ZipFile(stream, "r") as archive:
            if archive.namelist() != [PREFIX + name for name in entries]:
                raise ValueError("Archive manifest mismatch")
            for name, expected in entries.items():
                if digest(archive.read(PREFIX + name)) != expected:
                    raise ValueError(f"Archive verification failed: {name}")
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest()


def release_feed(candidate: Path, checksum: str, notes: str) -> dict:
    tag = f"v{VERSION}"
    releases = f"https://github.com/{REPOSITORY}/releases"
    feed = {
        "tag_name": tag, "html_url": f"{releases}/tag/{tag}",
        "draft": False, "prerelease": False, "body": notes,
        "assets": [{
            "name": ZIP_NAME, "state": "uploaded", "size": candidate.stat().st_size,
            "digest": f"sha256:{checksum}",
            "browser_download_url": f"{releases}/download/{tag}/{ZIP_NAME}",
        }],
    }
    selected = select_release(feed, current="0.0.0")
    if not selected or selected["version"] != VERSION or selected["sha256"] != checksum:
        raise ValueError("Updater rejected release manifest")
    verify_package(candidate, selected)
    return feed


def build(entries: dict[str, bytes], notes: str = "") -> None:
    DIST.mkdir(exist_ok=True)
    checked(DIST, directory=True)
    with tempfile.TemporaryDirectory(prefix=".portable-", dir=DIST) as stage:
        folder = Path(stage)
        candidate = folder / ZIP_NAME
        checksum = write_zip(candidate, entries)
        size = candidate.stat().st_size
        feed = release_feed(candidate, checksum, notes)
        (folder / SUMS_NAME).write_bytes(f"{checksum}  {ZIP_NAME}\n".encode("ascii"))
        (folder / FEED_NAME).write_bytes((json.dumps(feed, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        outputs = (ZIP_NAME, SUMS_NAME, FEED_NAME)
        for name in outputs:
            if os.path.lexists(DIST / name):
                checked(DIST / name)
        for name in outputs:
            os.replace(folder / name, DIST / name)
            print(DIST / name)
        print(f"{len(entries)} verified files, {size} bytes\nSHA-256 {checksum}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="Check sources only (default)")
    actions.add_argument("--archive", action="store_true", help="Explicitly build a release ZIP")
    parser.add_argument("--notes", type=Path, help="UTF-8 release notes for the update feed")
    args = parser.parse_args()
    if args.notes and not args.archive:
        parser.error("--notes requires --archive")
    sources = manifest()
    if args.archive:
        build(sources, args.notes.read_text("utf-8-sig").strip() if args.notes else "")
    else:
        print(f"Source manifest verified: {len(sources)} files")
