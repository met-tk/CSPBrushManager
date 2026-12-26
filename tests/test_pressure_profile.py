"""Read only synthetic CSP profiles in a private project directory."""
from contextlib import closing
import sqlite3
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import library


def curve(*points):
    return struct.pack(">III", 12, len(points), 16) + b"".join(
        struct.pack(">dd", x, y) for x, y in points)


def fixture(graph=None, initialized=0, version=1, copies=1):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE Pressure(_PW_ID INTEGER PRIMARY KEY AUTOINCREMENT,"
                   "Version INTEGER, PressureGraphInitialized INTEGER, PressureGraph)")
        db.executemany("INSERT INTO Pressure VALUES(NULL, ?, ?, ?)",
                       [(version, initialized, graph)] * copies)
        return db.serialize()


class PressureProfileTest(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory(dir=library.ROOT, prefix=".qa-pressure-")
        self.addCleanup(sandbox.cleanup)
        self.folder = Path(sandbox.name)
        self.path = self.folder / "AdjustPressure.prgr"
        self.lib = library.Library(path=self.folder / "EditImageTool.todb", home=self.folder / "data")

    def request(self, **kwargs):
        return self.lib.command(dict(cmd="paint_settings", **kwargs))

    def linear(self, status):
        self.assertEqual(self.request(), dict(points=[[0, 0], [1, 1]], status=status, brush=None,
                                              source="csp" if status == "default" else "linear"))

    def test_default_then_custom_then_reset_without_refresh_or_draft_writes(self):
        self.linear("missing")
        self.path.write_bytes(fixture())
        before = self.path.read_bytes()
        with patch.object(self.lib, "refresh", side_effect=AssertionError):
            self.linear("default")
            self.assertEqual(self.path.read_bytes(), before)
            points = [[0, 0], [.3, .7], [1, 1]]
            data = fixture(curve(*points), 1)
            self.path.write_bytes(data)
            self.assertEqual(self.request(), dict(points=points, status="synced", source="csp", brush=None))
            self.assertEqual(self.path.read_bytes(), data)
            self.path.write_bytes(before)
            self.linear("default")
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_incomplete_saves_never_query_live_sqlite(self):
        self.path.write_bytes(fixture())
        for extension in ("-journal", "-wal", "-shm"):
            sidecar = Path(str(self.path) + extension)
            sidecar.touch()
            with patch.object(library, "memory", side_effect=AssertionError):
                self.linear("busy")
            sidecar.unlink()
            self.linear("default")

    def test_unknown_configuration_and_invalid_control_points(self):
        points = curve((0, 0), (1, 1))
        for data in (b"unknown", b"SQLite format 3\0xx\1\1" + bytes(96),
                     fixture(None, 1), fixture(points, 0), fixture(points, 1, version=2),
                     fixture(copies=0), fixture(copies=2), fixture("unknown", 1),
                     fixture(points[:-1], 1), fixture(curve((0, 0), (.5, float("nan")), (1, 1)), 1),
                     fixture(curve((0, 0), (.5, .2), (.4, .8), (1, 1)), 1)):
            with self.subTest(size=len(data)):
                self.path.write_bytes(data)
                self.linear("unsupported")
        self.path.write_bytes(bytes(1024 * 1024 + 1))
        with patch.object(library.io, "read_stable", side_effect=AssertionError):
            self.linear("unsupported")

    def test_brush_metadata_bound_to_current_library(self):
        self.path.write_bytes(fixture())
        self.lib.revision = "active"
        self.lib.params = {"brush": {}}
        with patch.object(library.stroke, "paint_settings", return_value={"size": 42}) as decode:
            for uid in ("group", "../other", None, 1, {}, ["brush"]):
                self.assertIsNone(self.request(uid=uid, rev="active")["brush"])
            self.assertIsNone(self.request(uid="brush", rev="old")["brush"])
            decode.assert_not_called()
            response = self.request(uid="brush", rev="active")
            self.assertEqual(response["brush"], {"size": 42})
            self.assertEqual(response["status"], "default")
            decode.assert_called_once_with(self.lib.params, "brush")
