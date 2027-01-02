"""Exercise the portable publisher with a tiny synthetic application tree."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import package_portable as package


class PortableReleaseTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory(dir=package.ROOT))
        self.root = root = Path(scratch)
        self.dist = root / "dist"
        self.runtime = {
            ".runtime/python.exe": b"python", ".runtime/python312.dll": b"dll",
            ".runtime/python312._pth": b"..",
        }
        for name, data in {
            **dict.fromkeys(package.APPLICATION, b"# stub"),
            **dict.fromkeys(package.BUNDLED.values(), b"# module"),
            **self.runtime,
            "CSPBrushManager.exe": b"launcher", "VERSION": package.VERSION.encode("ascii"),
            "ui/index.html": b"<main></main>",
            "data/draft.json": b"private", ".browser/Preferences": b"private",
            "lab/brush.todb": b"private", "ui/other.png": b"private",
        }.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        fingerprint = hashlib.sha256()
        for name, data in sorted(self.runtime.items()):
            fingerprint.update(name.encode("utf-8") + b"\0" + package.digest(data))
        self.enterContext(patch.multiple(
            package, ROOT=root, DIST=self.dist, RUNTIME_COUNT=len(self.runtime), RUNTIME_SHA=fingerprint.hexdigest()))
        self.version = self.enterContext(patch.object(package, "launcher_version", return_value=package.VERSION + ".0"))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_only_verified_inputs_and_repeatable_checksums(self):
        entries = package.manifest()
        package.build(entries, "版本说明")
        path = self.dist / package.ZIP_NAME
        first = path.read_bytes()
        with zipfile.ZipFile(path) as archive:
            expected = [*package.APPLICATION, *package.BUNDLED, *sorted(self.runtime)]
            self.assertEqual(archive.namelist(), [package.PREFIX + name for name in expected])
            self.assertFalse(any(archive.read(name) == b"private" for name in archive.namelist()))
        checksum = hashlib.sha256(first).hexdigest()
        feed = json.loads((self.dist / package.FEED_NAME).read_bytes())
        selected = package.select_release(feed, current="0.0.0")
        self.assertEqual((selected["size"], selected["sha256"], selected["notes"]),
                         (len(first), checksum, "版本说明"))
        self.assertEqual((self.dist / package.SUMS_NAME).read_bytes(),
                         f"{checksum}  {package.ZIP_NAME}\n".encode("ascii"))
        package.build(entries)
        self.assertEqual(first, path.read_bytes())

    def test_locked_feed_restores_all_published_artifacts(self):
        entries = package.manifest()
        package.build(entries, "old")
        before = {p.name: p.read_bytes() for p in self.dist.iterdir()}
        (self.root / "README.md").write_bytes(b"new contents")
        real = os.replace
        def locked(source, target):
            if target.name == package.FEED_NAME:
                raise PermissionError("locked feed")
            real(source, target)
        with patch.object(package.os, "replace", side_effect=locked), self.assertRaises(PermissionError):
            package.build(package.manifest(), "new")
        self.assertEqual({p.name: p.read_bytes() for p in self.dist.iterdir()}, before)

    def test_portable_only_build_cannot_drop_existing_setup_from_feed(self):
        entries = package.manifest()
        self.dist.mkdir()
        (self.dist / package.SETUP_NAME).write_bytes(b"prior setup")
        with self.assertRaisesRegex(ValueError, "--release"):
            package.build(entries)
        self.assertEqual([p.name for p in self.dist.iterdir()], [package.SETUP_NAME])

    def test_stale_launcher_or_changed_runtime_blocks_release(self):
        self.version.return_value = "0.0.0.0"
        with self.assertRaisesRegex(ValueError, "Stale launcher"):
            package.manifest()
        self.version.return_value = package.VERSION + ".0"
        (self.root / ".runtime/python.exe").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "verified portable runtime"):
            package.manifest()

    def test_changed_source_does_not_overwrite_previous_release(self):
        entries = package.manifest()
        package.build(entries)
        before = {p.name: p.read_bytes() for p in self.dist.iterdir()}
        (self.root / "ui/index.html").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Source changed"):
            package.build(entries)
        self.assertEqual({p.name: p.read_bytes() for p in self.dist.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
