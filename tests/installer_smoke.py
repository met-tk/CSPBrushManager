r"""Offline Windows lifecycle and real two-process update test, entirely inside .qa.

    .\.runtime\python.exe -B -X utf8 tests\installer_smoke.py

Compile the shipping UI/engine/IPC with a file-backed mock instead of WindowsShell.
There is no registry, desktop, user profile, CSP or network access by the test adapter.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import package_portable as package
import updater


LAUNCHER = r'''
using System;
using System.Diagnostics;
using System.IO;
using System.Threading;

class LauncherTest
{
    static int Main()
    {
        string marker = Distribution.MarkerFor(Directory.GetCurrentDirectory());
        using (var app = new Mutex(true, @"Local\" + marker))
        using (var child = Process.Start(new ProcessStartInfo(@".runtime\python.exe",
            "-I -B -X utf8 handoff_test.py " + marker) { UseShellExecute = false }))
        {
            child.WaitForExit();
            return child.ExitCode;
        }
    }
}
'''

SERVICE = r'''
import json, os, pathlib, subprocess, sys, updater
base = pathlib.Path(os.environ["CSP_SETUP_TEST_HOME"])
storage = base / "CSPBrushManager"
updater.install_paths = lambda: (base / "Programs/CSPBrushManager", storage)
job = storage / ".updates/stage-abcdefgh"
release = json.loads((job / "release.json").read_bytes())
if os.environ.get("CSP_SETUP_ABORT"):
    child = subprocess.Popen([str(job / "setup.exe"), "--update", release["version"], str(os.getppid()), sys.argv[1]],
                             cwd=job, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    if child.stdout.readline().strip() != b"ready":
        raise RuntimeError("No ready acknowledgement")
    child.stdin.close()
    if child.wait(timeout=15) != 1:
        raise RuntimeError("The updater should stop without explicit approval")
elif os.environ.get("CSP_SETUP_FAIL"):
    updater.handoff(job, release, sys.argv[1])
else:
    import io, time
    # Only the network is substituted. Actual client selection, stream, size/hash/PE
    # checks, settings, random job directory and confirmed install run end-to-end.
    name = updater.package_name(release["version"], "installed")
    tag = "v" + release["version"]
    asset_url = updater.RELEASES + "/download/" + tag + "/" + name
    info = dict(tag_name=tag, html_url=updater.RELEASES + "/tag/" + tag, draft=False, prerelease=False,
                assets=[dict(name=name, state="uploaded", size=release["size"], digest="sha256:" + release["sha256"],
                             browser_download_url=asset_url)])
    def receive(url):
        if url == updater.API:
            return io.BytesIO(json.dumps([info]).encode())
        if url == asset_url:
            return (job / "setup.exe").open("rb")
        raise RuntimeError("Unexpected network request")
    updater.request = receive
    manager = updater.Manager(storage / "data", sys.argv[1])
    def perform(command, expected):
        manager.command(dict(cmd=command, version=release["version"]))
        deadline = time.monotonic() + 30
        while manager.status()["phase"] in ("checking", "downloading") and time.monotonic() < deadline:
            time.sleep(.05)
        if manager.status()["phase"] != expected or manager.status()["channel"] != "installed":
            raise RuntimeError(manager.status())
    perform("update_check", "available")
    perform("update_download", "ready")
    (base / "confirmed-job.txt").write_text(manager.job.name, encoding="ascii")
    perform("update_install", "installing")
    manager.shutdown()
'''


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def file_hash(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def test_in(work):
    home = work / "用户 local"
    home.mkdir()
    (home / "sandbox-only").touch()
    stage = work / "build"
    stage.mkdir()
    root = home / "Programs/CSPBrushManager"
    storage = home / "CSPBrushManager"
    exe = root / "CSPBrushManager.exe"
    data = storage / "data"
    data.mkdir(parents=True)
    for name in ("draft.json", "backups/test.todb", "update-settings.json", "../.browser/Preferences"):
        path = data / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"private")
    env = dict(os.environ, CSP_SETUP_TEST_HOME=str(home), TEMP=str(work), TMP=str(work))
    env.pop("CSP_SETUP_FAIL", None)
    entries = package.manifest()
    package.write_zip(stage / package.ZIP_NAME, entries)
    setup = package.build_installer(stage, entries, sandbox=home)
    setup_sha = file_hash(setup)
    shortcut, menu = home / "desktop.lnk", home / "menu.lnk"
    register = home / "registration.txt"

    def invoke(mode, program=setup, *, fail=False, expect=0):
        child_env = dict(env, CSP_SETUP_FAIL="registration" if fail else "")
        run = subprocess.run([str(program), "--scenario", mode], env=child_env, cwd=work, timeout=100,
                             capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        require(run.returncode == expect, f"{mode} returned {run.returncode}: {run.stderr[-700:]!r}")

    def run_interactive(program, result):
        # Test-only entry uses the actual controls, STA worker and self-copy bootstrap.
        subprocess.run([str(program)], cwd=work, env=env, timeout=90, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 75
        outcome = home / (result + ".txt")
        while not outcome.is_file() and time.monotonic() < deadline:
            time.sleep(.15)
        time.sleep(.35)
        require(outcome.is_file() and outcome.read_text() == "success", "UI flow failed: " + result)
        shutil.copyfile(home / (result + ".png"), ROOT / (".qa/" + result + "-preview.png"))

    def original_data():
        for name in ("draft.json", "backups/test.todb", "update-settings.json", "../.browser/Preferences"):
            require((data / name).read_bytes() == b"private", "User data changed: " + name)

    def verify_tree():
        for name, expected in entries.items():
            require(bytes.fromhex(file_hash(root / name)) == expected, "Installed file mismatch: " + name)
        require(json.loads((root / "installed.json").read_bytes()) == {
            "appId": updater.APP_ID, "installed": True, "version": updater.VERSION}, "Invalid marker")
        require("DisplayVersion=" + updater.VERSION in register.read_text(), "Registration mismatch")
        require("UninstallString=" + '"' + str(root / "Uninstall.exe") + '"' in register.read_text(),
                "Invalid uninstaller registration")
        require(menu.read_bytes()[:4] == b"L\0\0\0", "Expected a real Windows shell link")
        invoke("links")
        original_data()

    def old_version(version):
        marker = root / "installed.json"
        record = json.loads(marker.read_bytes())
        record["version"] = version
        marker.write_text(json.dumps(record, separators=(",", ":")), encoding="utf-8")
        (root / "VERSION").write_text(version, encoding="ascii")

    invoke("render")
    shutil.copyfile(home / "render.png", ROOT / ".qa/setup-preview.png")
    root.mkdir(parents=True)
    note = root / "personal.txt"
    note.write_bytes(b"do not remove")
    invoke("install", expect=1)
    require(list(root.iterdir()) == [note], "Unmanaged directory changed")
    note.unlink()
    invoke("install", fail=True, expect=1)
    require(not register.exists() and not menu.exists() and not shortcut.exists(), "First install rollback failed")
    require(not root.exists() or not list(root.iterdir()), "Residual application after rollback")
    run_interactive(setup, "installed")
    verify_tree()
    require(shortcut.is_file(), "Optional desktop shortcut missing")
    print("PASS initial install, registration, shortcut, first-install rollback and foreign directory refusal", flush=True)

    note.write_bytes(b"do not remove")
    extra = root / "ui/personal.css"
    extra.write_bytes(b"mine")
    (root / "server.py").write_bytes(b"broken")
    initial = register.read_bytes()
    invoke("minimal", fail=True, expect=1)
    require(register.read_bytes() == initial and shortcut.exists(), "Rollback did not restore integration")
    require((root / "server.py").read_bytes() == b"broken", "Rollback lost original program")
    invoke("minimal")
    require(not shortcut.exists(), "Optional shortcut not removed")
    # A junction or linked parent must not be followed even during cleanup.
    external = work / "outside"
    (external / "empty").mkdir(parents=True)
    linked = root / ".runtime/foreign"
    try:
        linked.symlink_to(external, target_is_directory=True)
    except OSError:
        print("SKIP directory symlink creation is not available", flush=True)
    else:
        index = root / "installed.files"
        original = index.read_bytes()
        try:
            index.write_bytes(original + b"0" * 64 + b"  .runtime/foreign/empty/file.txt\n")
            invoke("minimal", expect=1)
            require((external / "empty").is_dir(), "Cleanup crossed a directory link")
        finally:
            linked.unlink()
            index.write_bytes(original)
    verify_tree()
    old_version("99.0.0")
    invoke("install", expect=1)
    require((root / "VERSION").read_text() == "99.0.0", "Downgrade was accepted")
    old_version("0.0.1")
    invoke("install")
    verify_tree()
    print("PASS failed upgrade rollback, same-version repair, downgrade refusal and manual upgrade", flush=True)

    # Simulate an installed launcher with the real marker, correct absolute executable,
    # parent handle and OS mutex. The new setup runs from outside the installation.
    job = storage / ".updates/stage-abcdefgh"
    job.mkdir(parents=True)
    downloaded = job / "setup.exe"
    shutil.copyfile(setup, downloaded)
    release = dict(version=updater.VERSION, size=setup.stat().st_size, channel="installed", sha256=setup_sha)
    (job / "release.json").write_text(json.dumps(release), encoding="utf-8")
    updater.verify_package(downloaded, release)
    with updater.locked_setup(downloaded, release):
        try:
            with downloaded.open("r+b"):
                raise RuntimeError("Setup was writeable during handoff")
        except PermissionError:
            pass
    invalid = subprocess.run([str(downloaded), "--update", updater.VERSION, str(os.getpid()), "bad-marker"],
                             env=env, cwd=job, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    require(invalid.returncode == 2 and not (home / "restarts.txt").exists(), "Invalid handoff accepted")

    (work / "TestLauncher.cs").write_text(LAUNCHER, encoding="utf-8")
    compiler = Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    subprocess.run([str(compiler), "/nologo", "/target:exe", "/platform:x64", "/codepage:65001",
                    "/out:" + str(exe), str(work / "TestLauncher.cs"), str(ROOT / "installer/Distribution.cs")],
                   cwd=work, check=True, timeout=45)
    (root / "handoff_test.py").write_text(SERVICE, encoding="utf-8")
    old_version("0.0.1")
    def exercise(**changes):
        subprocess.run([str(exe)], cwd=root, env=dict(env, **changes), check=True, timeout=95,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        if changes.get("CSP_SETUP_ABORT"):
            return
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline and not (home / "restarts.txt").exists():
            time.sleep(.1)
        time.sleep(.4)

    old_exe = file_hash(exe)
    exercise(CSP_SETUP_ABORT="1")
    require(file_hash(exe) == old_exe and not (home / "restarts.txt").exists(), "Unapproved update was applied")
    require(not (job / "done").exists() and not (job / "failed").exists(), "Unapproved attempt was committed")
    exercise(CSP_SETUP_FAIL="registration")
    require((job / "failed").exists() and not (job / "done").exists(), "Update failure went unreported")
    require((home / "restarts.txt").read_text().splitlines() == ["0.0.1"], "Rollback did not reopen old version")
    require(file_hash(exe) == old_exe, "Failed upgrade did not restore the old launcher")
    original_data()
    (job / "failed").unlink()
    (home / "restarts.txt").unlink()
    print("PASS no-approval abort, failed silent upgrade rollback and exactly one old-version restart", flush=True)
    exercise()
    job = storage / ".updates" / (home / "confirmed-job.txt").read_text("ascii")
    require(job.name.startswith("stage-") and job.name != "stage-abcdefgh", "Expected an independent update job")
    require((job / "done").exists() and not (job / "failed").exists(), "Silent upgrade failed")
    require((home / "restarts.txt").read_text().splitlines() == [updater.VERSION], "Expected exactly one restart")
    require(shortcut.exists(), "Silent update changed desktop preference")
    verify_tree()
    print("PASS installed handoff, write lock, parent/mutex wait, silent upgrade and single restart", flush=True)

    uninstaller = work / "Uninstall.exe"
    shutil.copyfile(root / "Uninstall.exe", uninstaller)
    invoke("remove-view", uninstaller)
    shutil.copyfile(home / "remove-view.png", ROOT / ".qa/uninstall-preview.png")
    invoke("remove", uninstaller, fail=True, expect=1)
    verify_tree()
    shortcut.write_text(str(work / "AnotherApp.exe"))
    run_interactive(root / "Uninstall.exe", "removed")
    require(not register.exists() and not menu.exists() and not exe.exists(), "Incomplete removal")
    require(shortcut.read_text() == str(work / "AnotherApp.exe"), "Unrelated shortcut removed")
    require(note.read_bytes() == b"do not remove" and extra.read_bytes() == b"mine", "Unknown files removed")
    require(not (root / ".runtime").exists(), "Managed runtime left behind")
    require(not list(root.parent.glob(".csp-*")), "Transaction directory left behind")
    original_data()
    print("PASS uninstall rollback, ownership rules and preserved data, browser profile and unknown files")


if __name__ == "__main__":
    qa = ROOT / ".qa"
    qa.mkdir(exist_ok=True)
    package.checked(qa, directory=True)
    with tempfile.TemporaryDirectory(prefix="setup-", dir=qa) as temp:
        test_in(Path(temp))
