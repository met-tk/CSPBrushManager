"""Offline update checks. All writes stay in a disposable project directory."""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zipfile

import updater as u


def release_payload(version="1.10.0", data=b"portable"):
    name = f"CSPBrushManager-{version}-portable.zip"
    asset = dict(name=name, state="uploaded", size=len(data),
                 digest="sha256:" + hashlib.sha256(data).hexdigest(),
                 browser_download_url=f"{u.RELEASES}/download/v{version}/{name}")
    return dict(tag_name="v" + version, html_url=f"{u.RELEASES}/tag/v{version}",
                draft=False, prerelease=False, assets=[asset], body="Changes\n## 下载\nURL")


def package(extra=(), version="1.10.0"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in [*u.APPLICATION, ".runtime/python.exe", ".runtime/python312.dll",
                     ".runtime/python312._pth", *extra]:
            z.writestr("CSPBrushManager/" + name, version if name == "VERSION" else name)
    return buf.getvalue()


class Releases(unittest.TestCase):
    def test_numeric_comparison_and_notes(self):
        self.assertEqual(u.select_release(release_payload(), "1.9.9")["notes"], "Changes")
        for version in ("1.10.0", "2.0.0"):
            self.assertIsNone(u.select_release(release_payload(), version))
        for version in ("1.0.01", "v1.0.1", "1.0", "2.0.0-rc", "../1"):
            with self.assertRaises(ValueError):
                u.select_release(release_payload(version))

    def test_insist_on_one_uploaded_verified_official_stable_asset(self):
        release = release_payload()
        for change in (dict(draft=True), dict(prerelease=True), dict(html_url="https://example.org"),
                       dict(assets=[]), dict(assets=release["assets"] * 2), dict(assets=None)):
            with self.assertRaises(ValueError):
                u.select_release({**release, **change}, "1.0.0")
        for change in (dict(name="other.zip"), dict(digest=""), dict(size=True), dict(size=u.MAX_PACKAGE+1),
                       dict(state="new"), dict(browser_download_url="https://example.org/malicious.zip")):
            with self.assertRaises(ValueError):
                u.select_release({**release, "assets": [{**release["assets"][0], **change}]}, "1.0.0")

    def test_redirect_origin(self):
        for url in ("http://release-assets.githubusercontent.com/file", "https://evil.example/file",
                    "https://github.com/anyone/files", "https://evil@objects.githubusercontent.com/test"):
            with self.assertRaises(ValueError):
                u.TrustedRedirect().redirect_request(None, None, 302, "", {}, url)

    def test_official_fallback_on_unreachable_api(self):
        data = io.BytesIO(json.dumps(release_payload("999.1.0")).encode())
        with patch.object(u, "request", side_effect=[OSError(), data]) as fetch:
            self.assertEqual(u.check_latest()["version"], "999.1.0")
            self.assertEqual([c.args[0] for c in fetch.call_args_list], [u.API, u.MANIFEST])

    def test_invalid_metadata_is_not_downgraded_to_alternate_source(self):
        with patch.object(u, "request", return_value=io.BytesIO(b"{}")) as fetch:
            with self.assertRaises(ValueError):
                u.check_latest()
            self.assertEqual(fetch.call_count, 1)


class PortableUpdate(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.TemporaryDirectory(prefix=".qa-update-", dir=u.ROOT)
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name)
        self.zip = self.root / "package.zip"

    def candidate(self, data):
        self.zip.write_bytes(data)
        return u.select_release(release_payload(data=data), "1.0.0")

    def test_package_is_bound_to_size_digest_and_version(self):
        release = self.candidate(package())
        u.verify_package(self.zip, release, self.root / "staged")
        self.assertTrue((self.root / "staged/.runtime/python.exe").exists())
        for change in (dict(size=0), dict(version="1.9.0"), dict(sha256="0" * 64)):
            with self.assertRaises(ValueError):
                u.verify_package(self.zip, {**release, **change})

    def test_invalid_archives_write_nothing(self):
        for item in ("../file", ".runtime/../../user", ".runtime/a\\b", ".runtime/File:stream",
                     ".runtime/CON.txt", ".runtime/pyTHON.exe", ".runtime/path./lib",
                     "ui/other.js", "data/draft.json", ".browser/profile"):
            with self.subTest(path=item):
                # The Windows ZIP writer normally normalizes backslashes for us.
                data = package([item]).replace(b".runtime/a/b", b".runtime/a\\b")
                release = self.candidate(data)
                with self.assertRaises(ValueError):
                    u.verify_package(self.zip, release, self.root / "staged")
                self.assertFalse((self.root / "staged").exists())

    def test_cancellation_oversize_and_corrupt_stream(self):
        release = self.candidate(package())
        token = threading.Event()
        token.set()
        for error, data in ((InterruptedError, b"anything"), (ValueError, b"x" * (release["size"]+1)),
                            (ValueError, b"bad")):
            with patch.object(u, "request", return_value=io.BytesIO(data)), self.assertRaises(error):
                u.download(release, self.root / f"stream{len(data)}", token, lambda n: None)
            token.clear()

    def stage(self):
        job = self.root / ".updates/stage-abcdefgh"
        for folder in (self.root, job / "new"):
            (folder / "ui").mkdir(parents=True)
            for name in u.APPLICATION:
                (folder / name).write_bytes(b"old" if folder == self.root else b"new")
        for folder in (self.root / ".runtime", job / "runtime"):
            folder.mkdir()
            (folder / "python.exe").write_bytes(b"old" if folder.name == ".runtime" else b"new")
        for file in ("data/draft.json", ".browser/profile", "user.txt", "ui/custom.css"):
            (self.root / file).parent.mkdir(exist_ok=True)
            (self.root / file).write_bytes(b"user")
        return job

    def assert_installation(self, value):
        for name in (*u.APPLICATION, ".runtime/python.exe"):
            self.assertEqual((self.root / name).read_bytes(), value)
        for name in ("data/draft.json", ".browser/profile", "user.txt", "ui/custom.css"):
            self.assertEqual((self.root / name).read_bytes(), b"user")

    def test_swap_preserves_profiles_and_drafts(self):
        u.swap_files(self.root, self.stage())
        self.assert_installation(b"new")

    def test_failed_swap_rolls_back_files_and_runtime(self):
        job = self.stage()
        replace = os.replace
        def fail_one(source, target):
            if source == job / "new/ui/app.js":
                raise PermissionError("locked")
            return replace(source, target)
        with patch.object(os, "replace", side_effect=fail_one), self.assertRaises(PermissionError):
            u.swap_files(self.root, job)
        self.assert_installation(b"old")

    def test_source_checkout_and_console_are_protected(self):
        self.stage()
        self.assertFalse(u.Manager(self.root / "data", None, self.root).status()["canInstall"])
        (self.root / ".git").mkdir()
        manager = u.Manager(self.root / "data", "marker", self.root)
        self.assertFalse(manager.status()["canInstall"])
        with self.assertRaises(ValueError):
            manager.command(dict(cmd="update_install"))

    def test_cleanup_only_retired_or_interrupted_jobs(self):
        self.stage()
        manager = u.Manager(self.root / "data", "marker", self.root)
        jobs = self.root / ".updates"
        for number, name in enumerate(("done", "downloading", "failed", "other")):
            job = jobs / f"stage-{number:08d}"
            job.mkdir()
            (job / name).touch()
        manager._previous_attempts()
        self.assertEqual(manager.status()["phase"], "error")
        self.assertFalse((jobs / "stage-00000000").exists())
        self.assertFalse((jobs / "stage-00000001").exists())
        self.assertTrue((jobs / "stage-00000002/reported").exists())
        self.assertTrue((jobs / "stage-00000003/other").exists())
        self.assertTrue((jobs / "stage-abcdefgh/new").exists())

    def test_loopback_server_retries_webview_blocked_ports(self):
        from library import Library
        from server import LocalHTTP, ThreadingHTTPServer
        assigned = iter([6665, 6666, 10080, 51320])
        attempts = []
        original = ThreadingHTTPServer.server_bind

        def bind(service):
            original(service)
            service.server_port = next(assigned)
            attempts.append(service.socket)

        with patch.object(ThreadingHTTPServer, "server_bind", bind):
            with LocalHTTP(Library(home=self.root / "data")) as service:
                self.assertEqual(service.host, "127.0.0.1:51320")
                self.assertTrue(all(s.fileno() == -1 for s in attempts[:-1]))
                self.assertGreaterEqual(attempts[-1].fileno(), 0)
        self.assertTrue(all(s.fileno() == -1 for s in attempts))

    def test_snapshot_or_restore_pending_blocks_installation(self):
        from library import Library
        from server import LocalHTTP
        lib = Library(home=self.root / "data")
        with LocalHTTP(lib) as service:
            with patch.object(lib.snapshots, "busy", return_value=True), self.assertRaisesRegex(ValueError, "备份"):
                service.command(dict(cmd="update_install", version="2.0.0"))
            lib.home.mkdir(exist_ok=True)
            (lib.home / "restore-pending.json").touch()
            with self.assertRaisesRegex(ValueError, "恢复"):
                service.command(dict(cmd="update_install", version="2.0.0"))
            self.assertEqual(service.command(dict(cmd="update_status"))["current"], u.VERSION)

    def test_download_requires_explicit_matching_install(self):
        self.stage()
        manager = u.Manager(self.root / "data", "marker", self.root)
        def await_phase(expected):
            deadline = time.monotonic() + 4
            while manager.status()["phase"] != expected and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertEqual(manager.status()["phase"], expected, manager.status())
        data = package()
        release = self.candidate(data)
        with patch.object(u, "check_latest", return_value=release), patch.object(u, "handoff") as apply:
            manager.command(dict(cmd="update_auto", enabled=False))
            self.assertFalse(u.Manager(self.root / "data", "marker", self.root).status()["auto"])
            manager.command(dict(cmd="update_check"))
            await_phase("available")
            with patch.object(u, "request", return_value=io.BytesIO(data)):
                manager.command(dict(cmd="update_download"))
                await_phase("ready")
            for version in (None, "", "9.9.9"):
                with self.assertRaises(ValueError):
                    manager.command(dict(cmd="update_install", version=version))
            apply.assert_not_called()
            manager.command(dict(cmd="update_install", version="1.10.0"))
            await_phase("installing")
            apply.assert_called_once()


if __name__ == "__main__":
    unittest.main()
