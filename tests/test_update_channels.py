"""No network or installed copy needed to exercise channel and mirror selection."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.request

import updater as u


def asset(version, name, payload):
    return dict(name=name, state="uploaded", size=len(payload),
                browser_download_url=f"{u.RELEASES}/download/v{version}/{name}",
                digest="sha256:" + hashlib.sha256(payload).hexdigest())


def feed(version="999.5.1"):
    return dict(tag_name="v" + version, html_url=f"{u.RELEASES}/tag/v{version}",
                draft=False, prerelease=False, body="更新",
                assets=[asset(version, u.package_name(version, channel), payload)
                        for channel, payload in (("portable", b"zip"), ("installed", b"installer"))])


class ChannelTests(unittest.TestCase):
    def setUp(self):
        self.nodes = self.enterContext(patch.object(u, "dynamic_nodes", return_value=[]))

    def test_semver_and_fixed_channel_for_list_and_legacy_feed(self):
        all_versions = [dict(feed("999.99.0"), prerelease=True), feed("999.2.0"),
                        dict(feed("999.77.0"), draft=True), feed("999.10.0")]
        for channel, suffix in (("portable", "-portable.zip"), ("installed", "-setup-win-x64.exe")):
            for info in (all_versions, all_versions[-1]):
                result = u.select_release(info, channel=channel)
                self.assertEqual(result["version"], "999.10.0")
                self.assertTrue(result["url"].endswith("999.10.0" + suffix))
                self.assertEqual(result["channel"], channel)
        self.assertIsNone(u.select_release(all_versions, current="999.10.0", channel="installed"))
        self.assertIsNone(u.select_release([all_versions[0]]))

    def test_no_cross_install_or_fallback_to_older_version(self):
        info = feed()
        info["assets"].pop()
        for payload in (info, [feed("999.2.0"), info], [info, info]):
            with self.assertRaises(ValueError):
                u.select_release(payload, channel="installed")
        for patch_in in (dict(state="new"), dict(size=0), dict(digest="sha256:" + "G" * 64),
                         dict(browser_download_url="https://github.com/met-tk/Jot/releases/test.exe")):
            info = feed()
            info["assets"][1].update(patch_in)
            with self.assertRaises(ValueError):
                u.select_release(info, channel="installed")

    def test_official_missing_digest_uses_exact_sum_only(self):
        info = feed()
        file = info["assets"][1]
        checksum = file.pop("digest")[7:]
        for target, valid in ((file["name"], True), ("other.exe", False), (file["name"] + ".bak", False)):
            sums = f"{checksum}  {target}\n".encode()
            info["assets"][2:] = [asset("999.5.1", "CSPBrushManager-999.5.1-SHA256SUMS.txt", sums)]
            with patch.object(u, "request", side_effect=[io.BytesIO(json.dumps(info).encode()), io.BytesIO(sums)]):
                if valid:
                    self.assertEqual(u.check_latest("installed")["sha256"], checksum)
                else:
                    with self.assertRaises(ValueError):
                        u.check_latest("installed")
        with patch.object(u, "request", side_effect=[io.BytesIO(json.dumps(info).encode()), OSError()]) as fetch:
            with self.assertRaises(ValueError):
                u.check_latest("installed", mirrors=True)
            self.assertEqual(fetch.call_count, 2)

    def test_mirrors_require_opt_in_and_official_unavailability(self):
        with patch.object(u, "request", side_effect=OSError()) as fetch:
            with self.assertRaises(OSError):
                u.check_latest("installed")
            self.assertEqual([item.args[0] for item in fetch.call_args_list], [u.API, u.MANIFEST])
        with patch.object(u, "request", return_value=io.BytesIO(b"{}")) as fetch:
            with self.assertRaises(ValueError):
                u.check_latest("installed", mirrors=True)
            self.assertEqual(fetch.call_count, 1)

    def test_two_distinct_origins_must_match_channel_size_and_hash(self):
        first, second = u.MIRRORS[-2:]
        def fetch(url):
            if url in (u.API, u.MANIFEST):
                raise OSError()
            self.assertIn(url, [base + "/" + u.MANIFEST for base in (first, second)])
            return io.BytesIO(json.dumps(feed()).encode())
        with patch.object(u, "MIRRORS", (first, second)), patch.object(u, "request", side_effect=fetch):
            release = u.check_latest("installed", mirrors=True)
        self.assertEqual(release["source"], "mirrors")
        self.assertEqual(set(release["mirror_bases"]), {first, second})
        self.assertEqual(release["channel"], "installed")
        for changes in (dict(size=2), dict(digest="sha256:" + "0" * 64)):
            other = feed()
            other["assets"][1].update(changes)
            with patch.object(u, "MIRRORS", (first, second)), patch.object(
                    u, "request", side_effect=[io.BytesIO(json.dumps(item).encode()) for item in (other, feed())]):
                with self.assertRaisesRegex(ValueError, "交叉"):
                    u.mirror_consensus("installed", None)

    def test_stale_mirrors_and_same_domain_are_not_two_votes(self):
        def data(version):
            return io.BytesIO(json.dumps(feed(version)).encode())
        for bases, versions in [(("https://a.test.example", "https://b.test.example"), ("999.1.1", "999.1.1")),
                                (u.MIRRORS[:2], ("0.5.0", "0.6.0"))]:
            with patch.object(u, "MIRRORS", bases), patch.object(u, "request", side_effect=list(map(data, versions))):
                with self.assertRaisesRegex(ValueError, "交叉"):
                    u.mirror_consensus("portable", None)

    def test_dynamic_nodes_can_only_confirm_an_existing_fixed_vote(self):
        self.nodes.return_value = ["extra.one.example", "extra.two.example"]
        fixed = u.select_release(feed(), channel="installed")
        other = u.select_release(feed("999.9.9"), channel="installed")
        with patch.object(u, "MIRRORS", (u.MIRRORS[-1],)), patch.object(
                u, "read_feed", return_value=fixed), patch.object(u, "corroborate", return_value=other):
            with self.assertRaisesRegex(ValueError, "交叉"):
                u.mirror_consensus("installed", None)
        with patch.object(u, "MIRRORS", (u.MIRRORS[-1],)), patch.object(
                u, "read_feed", return_value=fixed), patch.object(u, "corroborate", return_value=fixed):
            match = u.mirror_consensus("installed", None)
            self.assertEqual(match["mirror_bases"], u.MIRRORS)
        self.nodes.reset_mock()
        with patch.object(u, "read_feed", side_effect=OSError()):
            with self.assertRaisesRegex(ValueError, "交叉"):
                u.mirror_consensus("installed", None)
            self.nodes.assert_not_called()

    def test_node_filter_and_public_network_boundary(self):
        def node(host, ms=50):
            return dict(domain=host, category="universal_proxy", verified=True, capabilities=["release"],
                        latency_ms=ms)
        raw = [node(value) for value in ("localhost", "10.0.0.1", "github.com", "example.local",
                "foo.lan", "bar.internal", "site.invalid:81", "me@fake.example", "test.com/path",
                "https://bad.example", "github.ihnic.com", "mirror.jsoup.org", "abc.github.com")]
        raw += [dict(node("unverified.net"), verified=False), dict(node("other.net"), capabilities=["raw"]),
                node("fast.jsoup.org", 20), node("a.files.co.uk", 25), node("b.files.co.uk", 35)]
        self.assertEqual(u.mirror_nodes(dict(nodes=raw)), ["fast.jsoup.org", "a.files.co.uk"])
        self.assertEqual(u.mirror_nodes({}), [])
        for address in ("127.0.0.1", "192.168.10.7", "::1", "fd00::1", "169.254.0.1",
                        "224.0.0.1", "0.0.0.0", "::ffff:8.8.8.8"):
            self.assertFalse(u.public_address(address))
        with patch.object(u.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("10.0.0.4", 443))]), \
                patch.object(u.socket, "socket") as connect:
            with self.assertRaises(ValueError):
                u.corroborate("private.example", "installed")
            connect.assert_not_called()

    def test_mirror_redirect_does_not_grant_cross_origin_access(self):
        request = urllib.request.Request(u.MIRRORS[0] + "/" + u.MANIFEST)
        for url in (u.MIRRORS[1] + "/" + u.MANIFEST, u.MIRRORS[0] + "/outside",
                    "http://127.0.0.1/x", "https://user@github.com/" + u.MANIFEST):
            with self.assertRaises(ValueError):
                u.TrustedRedirect().redirect_request(request, None, 302, "", {}, url)

    def test_download_restarts_only_after_transport_failure(self):
        release = u.select_release(feed(), channel="installed")
        release.update(mirrors=True, mirror_bases=[u.MIRRORS[-1], "https://not-allowed.example"])
        with tempfile.TemporaryDirectory(dir=u.ROOT) as tmp, patch.object(u, "verify_setup") as verify:
            target = Path(tmp) / "file.exe"
            with patch.object(u, "request", side_effect=[OSError(), io.BytesIO(b"installer")]) as fetch:
                progress = []
                u.download(release, target, threading.Event(), progress.append)
                self.assertEqual(progress, [0, len(b"installer")])
                self.assertEqual(fetch.call_args_list[-1].args[0], u.MIRRORS[-1] + "/" + release["url"])
                verify.assert_called_once()
            with patch.object(u, "request", return_value=io.BytesIO(b"wronghash")) as fetch:
                with self.assertRaisesRegex(ValueError, "校验失败"):
                    u.download(release, Path(tmp) / "bad.exe", threading.Event(), progress.append)
                self.assertEqual(fetch.call_count, 1)

    def test_cancelled_check_never_contacts_server(self):
        cancel = threading.Event()
        cancel.set()
        with patch.object(u, "request") as fetch, self.assertRaises(InterruptedError):
            u.check_latest("installed", True, cancel)
        fetch.assert_not_called()


class DistributionTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory(dir=u.ROOT))
        self.base = Path(tmp)
        self.root = self.base / "Programs/CSPBrushManager"
        self.storage = self.base / "CSPBrushManager"
        self.enterContext(patch.object(u, "install_paths", return_value=(self.root, self.storage)))
        (self.root / ".runtime").mkdir(parents=True)
        (self.root / ".runtime/python.exe").touch()
        (self.root / "Uninstall.exe").touch()
        self.record = self.root / "installed.json"
        self.marker = dict(installed=True, version=u.VERSION, appId=u.APP_ID)
        self.record.write_text(json.dumps(self.marker))

    def test_missing_invalid_or_relocated_markers_block_portable_fallback(self):
        self.assertEqual(u.distribution(self.root), ("installed", self.storage))
        self.assertEqual(u.distribution(self.base), ("portable", self.base))
        self.record.unlink()
        with self.assertRaises(ValueError):
            u.distribution(self.root)
        for change in (dict(appId="different"), dict(version="0.0.0"), dict(installed=False)):
            self.record.write_text(json.dumps({**self.marker, **change}))
            with self.assertRaises(ValueError):
                u.distribution(self.root)
        (self.base / "installed.json").write_text(json.dumps(self.marker))
        with self.assertRaises(ValueError):
            u.distribution(self.base)

    def test_settings_persist_outside_program_and_invalidate_mirror_release(self):
        manager = u.Manager(self.storage / "data", "launcher", self.root)
        self.assertEqual(manager.status()["channel"], "installed")
        self.assertFalse(manager.status()["mirrors"])
        manager.command(dict(cmd="update_auto", enabled=False))
        manager.command(dict(cmd="update_mirrors", enabled=True))
        second = u.Manager(self.storage / "data", "launcher", self.root)
        self.assertTrue(second.mirrors)
        self.assertFalse(second.auto)
        self.assertFalse((self.root / "data").exists())
        second.phase, second.release = "available", u.select_release(feed(), channel="installed")
        second.command(dict(cmd="update_mirrors", enabled=False))
        self.assertEqual(second.phase, "idle")
        self.assertIsNone(second.release)
        for phase in ("checking", "downloading", "ready"):
            second.phase = phase
            with self.assertRaises(ValueError):
                second.command(dict(cmd="update_mirrors", enabled=True))

    def test_installed_download_and_cleanup_stay_outside_application(self):
        self.storage.mkdir()
        manager = u.Manager(self.storage / "data", "launcher", self.root)
        manager.release = u.select_release(feed(), channel="installed")
        with patch.object(u, "download") as download:
            manager._run("downloading")
            self.assertEqual(manager.phase, "ready")
            self.assertEqual(download.call_args.args[1], manager.job / "setup.exe")
            self.assertEqual(manager.job.parent, self.storage / ".updates")
            self.assertFalse((self.root / ".updates").exists())
            (manager.job / "done").touch()
            u.Manager(self.storage / "data", "launcher", self.root)._previous_attempts()
            self.assertFalse(manager.job.exists())


if __name__ == "__main__":
    unittest.main()
