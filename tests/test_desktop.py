"""Synthetic panel pixels and a closed input recorder. No live desktop imports."""

import ctypes
from ctypes import wintypes
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np


class Stop(ValueError):
    pass


def load_controller():
    # Load a private copy with only the C types needed to define its structures.
    # It cannot open a DLL, capture a screen, look up a CSP window or read a file.
    path = Path(__file__).resolve().parents[1] / "native_desktop.py"
    spec = importlib.util.spec_from_file_location("_isolated_desktop", path)
    driver = importlib.util.module_from_spec(spec)
    types = SimpleNamespace(wintypes=wintypes, Structure=ctypes.Structure,
                            c_size_t=ctypes.c_size_t, c_uint64=ctypes.c_uint64,
                            byref=ctypes.byref, sizeof=ctypes.sizeof)
    with patch.dict(sys.modules, {
        spec.name: driver,
        "ctypes": types,
        "PIL": SimpleNamespace(ImageGrab=SimpleNamespace()),
        "csp_native": SimpleNamespace(MAIN="mock", NativeUnavailable=Stop),
        "layout": SimpleNamespace(),
        "safeio": SimpleNamespace(),
    }):
        spec.loader.exec_module(driver)
    driver.time = SimpleNamespace(sleep=lambda _: None)
    return driver


desktop = load_controller()
SELECTED = (65, 78, 101)
RED = (235, 70, 55)


def panel():
    return np.full((167, 471, 3), 36, dtype=np.uint8)


def feedback(cross):
    if cross:
        a = np.zeros((81, 271, 3), dtype=np.uint8)
        a[22:59, 90:181] = RED
        a[24:57, 92:179] = 0
    else:
        a = np.zeros((31, 201, 3), dtype=np.uint8)
        a[15, 65:135] = RED
    return a


class PanelTests(unittest.TestCase):
    def test_row_and_group_at_negative_screen_coordinates(self):
        a = panel()
        a[56:111, 85:386] = SELECTED
        a[79:86, 125:305] = 225  # A stroke briefly masks the center band.
        self.assertEqual(desktop.selected_box(a, -400, 300, "row"),
                         desktop.Point(-400, 300, 273, 327, -550, -250))
        a = panel()
        a[66:101, 190:281] = SELECTED
        self.assertEqual(desktop.selected_box(a, 320, -50, "group"),
                         desktop.Point(320, -50, -67, -33, 275, 365))
        with self.assertRaises(Stop):
            desktop.selected_box(a, 320, -50, "row")

    def test_ambiguous_or_off_center_highlights_are_rejected(self):
        for start, end, left, right in [(0, 0, 0, 0), (24, 55, 85, 386),
                                        (77, 90, 85, 386), (10, 157, 85, 386),
                                        (60, 107, 230, 380), (60, 107, 205, 266)]:
            a = panel()
            a[start:end, left:right] = SELECTED
            with self.subTest(box=(start, end, left, right)), self.assertRaises(Stop):
                desktop.selected_box(a, 400, 300, "row")

    def test_landmark_accepts_deselection_but_not_different_text_or_empty_background(self):
        a = np.full((32, 90, 3), SELECTED, dtype=np.uint8)
        b = np.full_like(a, 36)
        for image in (a, b):
            image[9:22, 20:24] = 180
            image[9:12, 20:37] = 180
        b[11, 22] = 36
        before, after = desktop.landmark(a), desktop.landmark(b)
        self.assertTrue(desktop.same_landmark(before, after))
        self.assertFalse(desktop.same_landmark(before, np.roll(after, 25, axis=1)))
        self.assertFalse(desktop.same_landmark(before, after[:, :-1]))
        for count in (0, 34):
            faint = np.arange(100) < count
            self.assertFalse(desktop.same_landmark(faint, faint))

    def test_row_feedback_requires_a_long_centered_red_line(self):
        line = feedback(False)
        self.assertTrue(desktop.drop_feedback(line, False))
        self.assertFalse(desktop.drop_feedback(np.roll(line, 9, axis=0), False))
        line[15, 65:80] = 0
        self.assertFalse(desktop.drop_feedback(line, False))
        line[15, :] = (230, 210, 200)
        self.assertFalse(desktop.drop_feedback(line, False))

    def test_group_feedback_requires_top_bottom_and_side(self):
        frame = feedback(True)
        self.assertTrue(desktop.drop_feedback(frame, True))
        for region in (np.s_[:25], np.s_[56:], np.s_[24:57]):
            broken = frame.copy()
            broken[region] = 0
            self.assertFalse(desktop.drop_feedback(broken, True))


class Recorder:
    """Only the mock CSP owns HWND 1. HWND 2 represents another application."""
    def __init__(self, point):
        self.xy = (point.x, point.y)
        self.foreground = 1
        self.down = False
        self.events = []
        self.positions = []
        self.lose_focus_at = None

    def GetForegroundWindow(self):
        return self.foreground

    def WindowFromPoint(self, point):
        return 1

    def GetAsyncKeyState(self, key):
        return 0x8000 if key == 1 and self.down else 0

    def SetCursorPos(self, x, y):
        self.xy = (x, y)
        self.positions.append(self.xy)
        if len(self.positions) == self.lose_focus_at:
            self.foreground = 2
        return True

    def mouse_event(self, flags, *args):
        self.events.append(("mouse", flags))
        self.down = flags == 2

    def UnregisterHotKey(self, hwnd, key):
        self.events.append(("unregister", key))
        return True

    def keybd_event(self, key, scan, flags, extra):
        self.events.append(("key", key, flags))

    def PostMessageW(self, hwnd, msg, wparam, lparam):
        self.events.append(("message", hwnd, msg, wparam, lparam))
        return True


class DragTests(unittest.TestCase):
    def setUp(self):
        self.src = desktop.Point(240, 300, 273, 327, 90, 390)
        self.group = desktop.Point(160, 100, 83, 117, 115, 205)
        self.row = desktop.Point(240, 356, 329, 383, 90, 390)
        self.step = dict(op=dict(op="move", ids=["source"], parent="dest", before=None),
                         targets=[dict(kind="group", key="dest"), dict(kind="row", key="source")],
                         before="initial", after="final")
        self.tree = dict(nodes=[dict(id=k, parent="dest", hidden=False) for k in ("source", "other")])
        self.driver = d = desktop.Desktop.__new__(desktop.Desktop)
        self.rec = d.u = Recorder(self.src)
        d.w = SimpleNamespace(pid=101, hwnd=1)
        d.hotkeys = [27, 119]
        d.cursor = lambda: self.rec.xy
        d.owner = lambda h: 101 if h == 1 else 202
        d.pump = Mock()
        d.identity = Mock()
        d.check_draft = Mock()
        d.cancel_drag = Mock(wraps=d.cancel_drag)
        self.frames = self.enterContext(patch.object(desktop.ImageGrab, "grab", create=True))

    def drag(self, dest=None):
        self.driver.drag(self.src, dest or self.group, self.tree, self.step)

    def assert_aborted(self, focused=True):
        self.driver.cancel_drag.assert_called_once_with(self.src)
        self.assertFalse(self.rec.down)
        expected = [("mouse", 2)]
        if focused:
            expected.extend([("unregister", 27), ("key", 27, 0), ("key", 27, 2)])
            self.assertEqual(self.rec.xy, (self.src.x, self.src.y))
        elif self.rec.foreground != 1:
            expected.append(("message", 1, 0x001F, 0, 0))  # WM_CANCELMODE only to CSP
        self.assertEqual(self.rec.events, expected + [("mouse", 4)])

    def test_lost_focus_aborts_without_sending_escape_to_other_window(self):
        self.frames.side_effect = [np.zeros_like(feedback(True))]
        self.rec.lose_focus_at = 6
        with self.assertRaisesRegex(Stop, "失去焦点"):
            self.drag()
        self.assertEqual(len(self.rec.positions), 6)
        self.assert_aborted(focused=False)

    def test_missing_frame_sends_escape_and_releases_mouse(self):
        self.frames.return_value = np.zeros_like(feedback(True))
        with self.assertRaisesRegex(Stop, "边框"):
            self.drag()
        self.assert_aborted()

    def test_missing_row_insertion_line_also_aborts(self):
        self.step["targets"][0] = dict(kind="row", key="other")
        self.frames.return_value = np.zeros_like(feedback(False))
        with self.assertRaisesRegex(Stop, "插入线"):
            self.drag(self.row)
        self.assert_aborted()

    def test_preexisting_indicator_or_shifted_row_stops_before_mouse_down(self):
        self.frames.return_value = feedback(True)
        with self.assertRaisesRegex(Stop, "已有"):
            self.drag()
        self.step["targets"][0] = dict(kind="row", key="other")
        with self.assertRaisesRegex(Stop, "两行"):
            self.drag(self.group)
        self.assertEqual(self.rec.events, [])
        self.driver.cancel_drag.assert_not_called()

    def test_draft_changed_after_frame_appeared_cancels_drop(self):
        self.frames.side_effect = [np.zeros_like(feedback(True)), feedback(True)]
        self.driver.check_draft.side_effect = Stop("草稿已更改")
        with self.assertRaisesRegex(Stop, "草稿"):
            self.drag()
        self.assert_aborted()

    def test_mouse_release_survives_a_cancellation_failure(self):
        self.frames.return_value = np.zeros_like(feedback(True))
        self.driver.cancel_drag.side_effect = OSError("cancellation interrupted")
        with self.assertRaises(OSError):
            self.drag()
        self.assert_aborted(focused=False)

    def test_new_verified_frame_allows_one_drop_without_escape(self):
        self.frames.side_effect = [np.zeros_like(feedback(True)), feedback(True)]
        self.drag()
        self.driver.check_draft.assert_called_once()
        self.driver.cancel_drag.assert_not_called()
        self.assertFalse(self.rec.down)
        self.assertEqual(self.rec.events, [("mouse", 2), ("mouse", 4)])
        self.assertEqual(self.rec.xy, (self.group.x, self.group.y))

    def test_target_changed_between_confirmations_stops_before_drag(self):
        d = self.driver
        d.db = "synthetic"
        self.enterContext(patch.object(desktop.safeio, "read_stable", create=True, return_value=b"snapshot"))
        d.sync = Mock(return_value=(b"snapshot", self.tree))
        d.check_window = Mock()
        d.sample = Mock(side_effect=[self.group, self.src])
        d.drag = Mock()

        def locate(target, title):
            p = self.group if target["kind"] == "group" else self.src
            self.rec.xy = p.x, p.y
            return p

        d.locate = locate
        initial = np.full((29, 85, 3), 36, dtype=np.uint8)
        initial[8:22, 12:17] = 200
        self.frames.side_effect = [initial, np.roll(initial, 32, axis=1)]
        with self.assertRaisesRegex(Stop, "目标文字"):
            d.perform(self.step, 1, 1)
        d.drag.assert_not_called()
        self.assertEqual(self.rec.events, [])


if __name__ == "__main__":
    unittest.main()
