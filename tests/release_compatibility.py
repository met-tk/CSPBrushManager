r"""Validate the two artifacts and exercise old, trusted updater sources from local Git tags.

Run after tools\package_portable.py --release. Does not contact GitHub or run the installer.
"""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import package_portable as p
import updater as u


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
    qa = ROOT / ".qa"
    qa.mkdir(exist_ok=True)
    p.checked(qa, True)
    with tempfile.TemporaryDirectory(dir=qa) as work:
        legacy = Path(work) / "updater.py"
        for tag in ("v1.5.0", "v1.6.0", "v1.7.0", "v1.8.0", "v1.9.0", "v1.9.1", "v1.10.0", "v1.11.0", "v1.11.1", "v1.12.0", "v1.12.1"):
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
            if tag in ("v1.10.0", "v1.11.0", "v1.11.1", "v1.12.0", "v1.12.1"):
                installed = client["select_release"](feed, tag[1:], "installed")
                if installed["sha256"] != sums[p.SETUP_NAME]:
                    raise ValueError("Installed client did not select the new installer")
                client["verify_package"](p.DIST / p.SETUP_NAME, installed)
                print("PASS", tag, "->", p.VERSION, "installed")


if __name__ == "__main__":
    verify()
