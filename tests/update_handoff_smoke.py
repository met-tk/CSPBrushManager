r"""Exercise Windows exit, replacement and restart without a real browser, CSP or network.

    .\.runtime\python.exe -B -X utf8 tests\update_handoff_smoke.py

The old and new portable applications are built in .qa. A tiny test launcher
holds the same named mutex as the shipping launcher and records one restart.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_portable as package
import updater


LAUNCHER = r'''
using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
class TestLauncher {
    static int Main(string[] args) {
        if (args.Length == 0) {
            File.WriteAllText("restarted", File.ReadAllText("VERSION"));
            return 0;
        }
        using (var guard = new Mutex(true, @"Local\" + args[0])) {
            using (var p = Process.Start(@".runtime\python.exe", "-I -B -X utf8 test_handoff.py " + args[0])) {
                p.WaitForExit();
                return p.ExitCode;
            }
        }
    }
}
'''
SERVICE = r'''
import json, pathlib, sys, updater
job = pathlib.Path.cwd() / ".updates/stage-abcdefgh"
release = json.loads((job / "release.json").read_bytes())
updater.handoff(job, release, sys.argv[1])
'''


def test_in(base):
    root = base / "测试 portable"
    root.mkdir()
    entries = package.manifest()
    job = root / ".updates/stage-abcdefgh"
    job.mkdir(parents=True)
    exe = root / "CSPBrushManager.exe"
    (root / "Test.cs").write_text(LAUNCHER, encoding="utf-8")
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([str(compiler), "/nologo", "/target:exe", f"/out:{exe}", "Test.cs"],
                   cwd=root, check=True, timeout=45)
    archive = job / "package.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for name in entries:
            if name == exe.name:
                data = exe.read_bytes()
            else:
                data = package.source_path(name).read_bytes()
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            z.writestr(package.PREFIX + name, data)
    (root / "VERSION").write_text("0.0.1", encoding="ascii")
    (root / "data").mkdir()
    (root / "data/draft.json").write_bytes(b"untouched")
    (root / "test_handoff.py").write_text(SERVICE, encoding="utf-8")
    release = dict(version=updater.VERSION, size=archive.stat().st_size,
                   sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
    (job / "release.json").write_text(json.dumps(release), encoding="utf-8")
    marker = "CSPBrushManager_" + secrets.token_hex(4)
    subprocess.run([str(exe), marker], cwd=root, check=True, timeout=90)
    deadline = time.monotonic() + 30
    while not (root / "restarted").exists() and time.monotonic() < deadline:
        time.sleep(.1)
    time.sleep(.5)
    if not (job / "done").is_file() or (root / "restarted").read_text().strip() != updater.VERSION:
        raise RuntimeError("The staged launcher did not restart on the requested version")
    if (root / "data/draft.json").read_bytes() != b"untouched":
        raise RuntimeError("The test draft was changed")
    for name, digest in entries.items():
        if name != exe.name and package.digest((root / name).read_bytes()) != digest:
            raise RuntimeError("Installation verification failed: " + name)
    print("PASS Windows update handoff, full package replacement, preserved draft, automatic restart")


if __name__ == "__main__":
    qa = ROOT / ".qa"
    qa.mkdir(exist_ok=True)
    package.checked(qa, directory=True)
    with tempfile.TemporaryDirectory(prefix="handoff-", dir=qa) as temp:
        test_in(Path(temp))
