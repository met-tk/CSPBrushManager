r"""Validate the two artifacts and exercise old, trusted updater sources from local Git tags.

Run after tools\package_portable.py --release. Does not contact GitHub or run the installer.
"""
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import package_portable as p
import updater as u


def verify_icons():
    with zipfile.ZipFile(p.DIST / p.ZIP_NAME) as archive:
        launcher = archive.read(p.PREFIX + "CSPBrushManager.exe")
        if archive.read(p.PREFIX + "ui/mark.svg") != (ROOT / "ui/mark.svg").read_bytes():
            raise ValueError("The portable package contains a stale icon")
    setup = (p.DIST / p.SETUP_NAME).read_bytes()
    # The compiler embeds each ICO frame as PNG data in the PE resources.
    # Setup also carries the complete uninstaller as an uncompressed resource.
    sizes = set()
    signature = b"\x89PNG\r\n\x1a\n"
    end = b"\0\0\0\0IEND\xaeB\x60\x82"
    offset = 0
    while (start := launcher.find(signature, offset)) != -1:
        offset = launcher.index(end, start) + len(end)
        frame = launcher[start:offset]
        with Image.open(io.BytesIO(frame)) as image:
            size = image.width
            alpha = image.getchannel("A")
            if (image.height != size or alpha.histogram()[0] < size * size // 4 or
                    alpha.getpixel((5 * size // 16, 5 * size // 16)) or alpha.getextrema()[1] != 255):
                raise ValueError(f"Invalid transparency in {size}px application icon")
            if setup.count(frame) < 2:
                raise ValueError(f"Setup or uninstaller is missing the {size}px application icon")
            sizes.add(size)
    if sizes != {16, 20, 24, 32, 40, 48, 64, 96, 128, 256}:
        raise ValueError(f"Unexpected application icon sizes: {sizes}")
    print("PASS transparent application, setup and uninstaller icons, 16–256 px")


def verify():
    feed = json.loads((p.DIST / p.FEED_NAME).read_bytes())
    expected = {p.ZIP_NAME, p.SETUP_NAME, p.SUMS_NAME}
    assets = feed["assets"]
    if len(assets) != len(expected) or {item["name"] for item in assets} != expected:
        raise ValueError("Expected both packages and one checksum file")
    sums = {}
    for item in assets:
        name = item["name"]
        path = p.DIST / name
        p.checked(path)
        with path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if item["digest"] != "sha256:" + checksum or item["size"] != path.stat().st_size:
            raise ValueError("Feed disagrees with " + name)
        if name != p.SUMS_NAME:
            sums[name] = checksum
    if (p.DIST / p.SUMS_NAME).read_bytes() != "".join(
            f"{value}  {name}\n" for name, value in sums.items()).encode("ascii"):
        raise ValueError("SHA256SUMS disagrees with local artifacts")
    for channel in ("portable", "installed"):
        candidate = u.select_release([feed], "0.0.0", channel)
        if candidate["version"] != p.VERSION:
            raise ValueError("Incorrect release version")
        u.verify_package(p.DIST / u.package_name(p.VERSION, channel), candidate)
    print("PASS installer identity, portable archive, update feed and SHA256SUMS")
    verify_icons()
    qa = ROOT / ".qa"
    qa.mkdir(exist_ok=True)
    p.checked(qa, True)
    with tempfile.TemporaryDirectory(dir=qa) as work:
        legacy = Path(work) / "updater.py"
        for tag in ("v1.5.0", "v1.6.0", "v1.7.0", "v1.8.0", "v1.9.0", "v1.9.1", "v1.10.0", "v1.11.0", "v1.11.1", "v1.12.0", "v1.12.1", "v1.12.2", "v1.12.3"):
            prefix = "refs/tags/" + tag + ":"
            for name in ("updater.py", "VERSION"):
                code = subprocess.check_output(["git", "show", prefix + name], cwd=ROOT)
                (Path(work) / name).write_bytes(code)
            client = runpy.run_path(str(legacy))
            selected = client["select_release"](feed)
            if selected["version"] != p.VERSION or selected["sha256"] != sums[p.ZIP_NAME]:
                raise ValueError(tag + " client selected an unexpected artifact")
            client["verify_package"](p.DIST / p.ZIP_NAME, selected)
            print("PASS", tag, "->", p.VERSION, "portable")
            if tag in ("v1.10.0", "v1.11.0", "v1.11.1", "v1.12.0", "v1.12.1", "v1.12.2", "v1.12.3"):
                installed = client["select_release"](feed, tag[1:], "installed")
                if installed["sha256"] != sums[p.SETUP_NAME]:
                    raise ValueError("Installed client did not select the new installer")
                client["verify_package"](p.DIST / p.SETUP_NAME, installed)
                print("PASS", tag, "->", p.VERSION, "installed")


if __name__ == "__main__":
    verify()
