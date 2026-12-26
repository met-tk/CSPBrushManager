"""Offline checks for the CSP-native safety boundary.

These tests only use the synthetic SQLite snapshot from ``test_layout``.  They
do not enumerate windows, send input, or open the installed CSP database.
"""

import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_layout import fixture, uid

import csp_native


class NativeValidationTest(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.rename = {"op": "rename", "id": uid(9), "name": "实时名称"}
        self.move = {"op": "move", "ids": [uid(10)], "parent": uid(5), "before": uid(11)}

    def test_valid_ops_are_projected_in_memory(self):
        result = csp_native.validate_ops(self.data, [self.rename, self.move])
        by_id = {node["id"]: node for node in result["nodes"]}
        self.assertEqual(by_id[uid(9)]["name"], "实时名称")
        self.assertEqual(by_id[uid(10)]["parent"], uid(5))

    def test_rejects_group_creation_and_unknown_operations(self):
        for operation in (
            {"op": "group", "id": uid(13), "parent": uid(2), "name": "新组"},
            {"op": "delete", "id": uid(9)},
        ):
            with self.subTest(operation=operation), self.assertRaises(csp_native.NativeUnavailable):
                csp_native.validate_ops(self.data, [operation])

    def test_rejects_empty_and_invalid_batches(self):
        for operations in ([], None, [{"op": "move", "ids": []}], [{"op": "rename"}]):
            with self.subTest(operations=operations), self.assertRaises(csp_native.NativeUnavailable):
                csp_native.validate_ops(self.data, operations)

    def test_preflight_reads_only_and_checks_layout(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            db = Path(folder) / "EditImageTool.todb"
            db.write_bytes(self.data)
            window = csp_native.CspWindow(1, 2, Path("C:/CSP/CLIPStudioPaint.exe"),
                                          "CLIP STUDIO PAINT", "test", (0, 0, 800, 600))
            with patch.object(csp_native.safeio, "running", return_value=True), \
                    patch.object(csp_native, "current", return_value=window), \
                    patch.object(csp_native.safeio, "read_stable", return_value=self.data) as read:
                returned, preview = csp_native.preflight(
                    data=self.data, ops=[self.rename], db=db,
                    expected_layout=csp_native._layout_key(self.data))
            self.assertEqual(returned, window)
            self.assertEqual(preview, csp_native.layout.project(self.data, [self.rename]))
            read.assert_called_once_with(db)
            self.assertEqual(db.read_bytes(), self.data)

    def test_preflight_rejects_changed_layout_before_projection(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            db = Path(folder) / "EditImageTool.todb"
            db.write_bytes(self.data)
            window = csp_native.CspWindow(1, 2, Path("C:/CSP/CLIPStudioPaint.exe"),
                                          "CLIP STUDIO PAINT", "test", (0, 0, 800, 600))
            other = csp_native.layout.apply(self.data, [self.rename])
            with patch.object(csp_native.safeio, "running", return_value=True), \
                    patch.object(csp_native, "current", return_value=window), \
                    patch.object(csp_native.safeio, "read_stable", return_value=other):
                with self.assertRaisesRegex(csp_native.NativeUnavailable, "不同布局"):
                    csp_native.preflight(data=self.data, ops=[self.move], db=db,
                                         expected_layout=csp_native._layout_key(self.data))
            self.assertEqual(db.read_bytes(), self.data)


if __name__ == "__main__":
    unittest.main()
