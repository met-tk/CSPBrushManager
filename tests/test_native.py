"""The real request and backup paths, with a synthetic library and a mock desktop."""

from contextlib import nullcontext
import ctypes
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_layout import fixture, move, uid
import csp_native as native
import layout
import library
import native_execute
import safeio


def rename(key, name):
    return {"op": "rename", "id": uid(key), "name": name}


@unittest.skipUnless(os.name == "nt", "Windows process checks")
class InstanceBoundaryTest(unittest.TestCase):
    def test_single_visible_window_requires_two_matching_process_inventories(self):
        image = Path(__file__).resolve()
        window = native.CspWindow(101, 202, image, "CSP", native.MAIN, (0, 0, 800, 600))
        self.enterContext(patch.object(native, "_windows", return_value=[window]))
        user = MagicMock()
        user.IsIconic.return_value = user.IsHungAppWindow.return_value = False
        user.IsWindowEnabled.return_value = True
        self.enterContext(patch.object(ctypes.windll, "user32", user))
        snapshot = self.enterContext(patch.object(safeio, "_snapshot_pids", return_value={202}))
        owners = self.enterContext(patch.object(safeio, "_paint_window_pids", return_value={202}))
        self.assertEqual(native.current(expected_exe=image), window)
        for check in (snapshot, owners):
            for pids in (set(), {203}, {202, 203}):
                check.return_value = pids
                with self.subTest(pids=pids, check=check), self.assertRaises(native.NativeUnavailable):
                    native.current(expected_exe=image)
            check.side_effect = OSError("enumeration unavailable")
            with self.assertRaises(native.NativeUnavailable):
                native.current(expected_exe=image)
            check.side_effect, check.return_value = None, {202}

    def test_snapshot_collects_every_pid_and_rejects_incomplete_iteration(self):
        kernel = MagicMock()
        kernel.CreateToolhelp32Snapshot.return_value = 17
        self.enterContext(patch.object(ctypes, "WinDLL", return_value=kernel))
        error = self.enterContext(patch.object(ctypes, "get_last_error", return_value=18))
        records = iter([(202, "CLIPStudioPaint.exe"), (204, "other.exe"),
                        (203, "CLIP STUDIO PAINT.EXE")])

        def advance(handle, pointer):
            record = next(records, None)
            if not record:
                return False
            pointer._obj.pid, pointer._obj.name = record
            return True

        kernel.Process32FirstW.side_effect = kernel.Process32NextW.side_effect = advance
        self.assertEqual(safeio._snapshot_pids(), {202, 203})
        records = iter([(202, "CLIPStudioPaint.exe")])
        error.return_value = 5
        with self.assertRaises(OSError):
            safeio._snapshot_pids()
        self.assertEqual(kernel.CloseHandle.call_count, 2)


@unittest.skipUnless(os.name == "nt", "Windows request preflight")
class NativeBoundaryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix=".qa-native-", dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.assertEqual(self.base.parent, ROOT)
        self.db = self.base / "source" / "EditImageTool.todb"
        self.db.parent.mkdir()
        self.original = fixture()
        self.db.write_bytes(self.original)
        self.home = self.base / "manager"
        self.exe = self.base / "image.bin"
        self.exe.write_bytes(b"not executable")
        self.window = native.CspWindow(101, 202, self.exe, "CLIP STUDIO PAINT",
                                       native.MAIN, (0, 0, 800, 600))
        self.enterContext(patch.object(library, "PAINT", self.exe))
        self.enterContext(patch.object(library, "DB", self.db))
        self.enterContext(patch.object(library.stroke, "assemble", return_value={}))
        self.enterContext(patch.object(native, "TESTED_IMAGE", safeio.sha(self.exe.read_bytes())))
        self.current = self.enterContext(patch.object(native, "current", return_value=self.window))
        self.running = self.enterContext(patch.object(safeio, "running", return_value=True))
        self.install = self.enterContext(patch.object(safeio, "install", side_effect=AssertionError))
        self.enterContext(patch.object(native_execute, "exclusive", side_effect=nullcontext))
        self.enterContext(patch.object(ctypes.windll.user32, "SetThreadDpiAwarenessContext",
                                       return_value=1))
        # No import of the real input driver, even on unexpectedly successful validation.
        self.desktop = MagicMock()
        self.perform = self.desktop.return_value.__enter__.return_value.perform
        self.enterContext(patch.dict(sys.modules, {"native_desktop": SimpleNamespace(Desktop=self.desktop)}))
        self.lib = library.Library(path=self.db, home=self.home, cache=self.base / "no-cache",
                                   catalog=self.base / "no-catalog")
        self.command("load")
        self.ops = [rename(9, "改名后的笔"), move([8, 10], 5, 11)]
        self.command("edit", ops=self.ops, label="核对批次")
        self.draft_bytes = self.lib.dfile.read_bytes()
        self.perform.side_effect = self.csp_save

    def tearDown(self):
        self.install.assert_not_called()
        self.assertFalse((self.home / "backups").exists())

    def command(self, cmd, **args):
        return self.lib.command(dict(cmd=cmd, rev=self.lib.revision, **args))

    def prepare(self):
        result = self.command("native_plan")
        self.assertEqual(result["count"], 5)
        self.assertTrue(result["token"])
        self.assertEqual(self.db.read_bytes(), self.original)
        self.assertEqual(self.lib.dfile.read_bytes(), self.draft_bytes)
        self.assertFalse((self.home / "native").exists())
        self.desktop.assert_not_called()
        return dict(cmd="native_apply", rev=self.lib.revision, token=result["token"],
                    confirm="native_apply")

    def csp_save(self, step, idx, total):
        # This is the only simulated CSP writer. It can only target the private fixture.
        if self.db.resolve() != self.base / "source" / "EditImageTool.todb":
            raise ValueError("unexpected test target")
        value = layout.apply(self.db.read_bytes(), [step["op"]])
        self.db.write_bytes(value)
        return value

    def test_plan_fingerprints_targets_and_version(self):
        self.prepare()
        plan = self.lib.live_plan
        self.assertEqual(plan["original"], safeio.sha(self.original))
        self.assertEqual(plan["draft"], safeio.sha(self.draft_bytes))
        self.assertEqual(plan["window"], self.window)
        self.assertEqual(plan["steps"][1]["targets"][0]["key"], uid(5))
        prefix = []
        for step in plan["steps"]:
            self.assertEqual(step["before"], native.fingerprint(layout.project(self.original, prefix)))
            prefix.append(step["op"])
            self.assertEqual(step["after"], native.fingerprint(layout.project(self.original, prefix)))
        self.assertEqual(layout.project(self.original, prefix), layout.project(self.original, self.ops))
        self.exe.write_bytes(b"unverified version")
        with self.assertRaises(ValueError):
            self.command("native_plan")
        self.assertIsNone(self.lib.live_plan)

    def test_spoofed_or_expired_requests_never_reach_the_desktop(self):
        for variant in [{"confirm": None}, {"token": None}, {"token": "另一个令牌"},
                        {"token": "wrong"}, {"ops": self.ops}, {"rev": "stale"}, {"x": 123}]:
            with self.subTest(variant=variant):
                request = self.prepare()
                with self.assertRaises(ValueError):
                    self.lib.command({**request, **variant})
                with self.assertRaises(ValueError):
                    self.lib.command(request)
        request = self.prepare()
        self.lib.live_plan["expires"] = -1
        with self.assertRaises(ValueError):
            self.lib.command(request)
        self.desktop.assert_not_called()
        self.assertEqual(self.db.read_bytes(), self.original)

    def test_replacing_a_plan_invalidates_its_old_token(self):
        previous = self.prepare()
        current = self.prepare()
        self.assertNotEqual(current["token"], previous["token"])
        with self.assertRaises(ValueError):
            self.lib.command(previous)
        self.desktop.assert_not_called()

    def test_wrong_window_changed_image_and_stopped_process(self):
        for field, new in [("pid", 203), ("hwnd", 102), ("rect", (0, 0, 900, 600))]:
            request = self.prepare()
            self.current.return_value = replace(self.window, **{field: new})
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.lib.command(request)
            self.current.return_value = self.window
        request = self.prepare()
        self.running.return_value = False
        with self.assertRaises(ValueError):
            self.lib.command(request)
        self.running.return_value = True
        request = self.prepare()
        self.exe.write_bytes(b"new image")
        with self.assertRaises(ValueError):
            self.lib.command(request)
        self.desktop.assert_not_called()

    def test_direct_write_restore_and_alternate_profile_blocked(self):
        for cmd in ("commit", "restore"):
            with self.subTest(cmd=cmd), self.assertRaisesRegex(ValueError, "退出"):
                self.command(cmd, confirm=cmd)
        with patch.object(library, "DB", self.base / "different.todb"), self.assertRaises(ValueError):
            self.command("native_plan")
        self.assertEqual(self.db.read_bytes(), self.original)
        self.desktop.assert_not_called()

    def test_backup_verified_before_first_input_and_token_consumed(self):
        request = self.prepare()

        def save(step, idx, total):
            backups = list((self.home / "native").glob("*/EditImageTool.todb"))
            if len(backups) != 1 or backups[0].read_bytes() != self.original:
                raise ValueError("missing or damaged backup")
            return self.csp_save(step, idx, total)

        self.perform.side_effect = save
        result = self.lib.command(request)
        report = result["nativeResult"]
        self.assertTrue(report["complete"], report)
        self.assertEqual(report["verified"], 5)
        self.assertEqual(result["steps"], [])
        self.assertEqual(self.perform.call_count, 5)
        backup = Path(report["backup"])
        self.assertTrue(backup.resolve().is_relative_to(self.home / "native"))
        self.assertEqual(backup.read_bytes(), self.original)
        self.assertEqual(backup.with_name("draft.json").read_bytes(), self.draft_bytes)
        self.assertEqual(len(list(backup.parent.glob("verified-*.json"))), 5)
        self.assertTrue(json.loads(backup.with_name("result.json").read_bytes())["complete"])
        self.assertEqual(layout.parse(self.db.read_bytes()), layout.project(self.original, self.ops))
        with self.assertRaises(ValueError):
            self.lib.command(request)
        self.assertEqual(self.perform.call_count, 5)

    def test_interrupted_multi_move_retires_only_verified_prefix(self):
        request = self.prepare()
        actions = [s["op"] for s in self.lib.live_plan["steps"]]

        def stop(step, idx, total):
            if idx == 3:
                raise ValueError("Esc")
            return self.csp_save(step, idx, total)

        self.perform.side_effect = stop
        result = self.lib.command(request)
        report = result["nativeResult"]
        self.assertFalse(report["complete"])
        self.assertEqual(report["verified"], 2)
        self.assertEqual(self.perform.call_count, 3)
        self.assertEqual(layout.parse(self.db.read_bytes()), layout.project(self.original, actions[:2]))
        self.assertEqual(library.operations(result["steps"]), actions[2:])
        self.assertEqual(native.fingerprint(self.lib.view()),
                         native.fingerprint(layout.project(self.original, self.ops)))
        self.assertFalse(result["conflict"])
        self.assertIsNone(self.lib.live_plan)

    def test_failure_before_first_step_does_not_retry_or_discard(self):
        request = self.prepare()
        self.perform.side_effect = OSError("失去焦点")
        report = self.lib.command(request)["nativeResult"]
        self.assertEqual(report["verified"], 0)
        self.assertFalse(report["complete"])
        self.assertEqual(self.db.read_bytes(), self.original)
        self.assertEqual(self.lib.dfile.read_bytes(), self.draft_bytes)
        self.perform.assert_called_once()
        self.assertIsNone(self.lib.live_plan)

    def test_incorrect_save_fingerprint_rejects_whole_batch(self):
        request = self.prepare()
        self.perform.side_effect = None
        self.perform.return_value = self.original
        result = self.lib.command(request)
        self.assertEqual(result["nativeResult"]["verified"], 0)
        self.assertFalse(result["nativeResult"]["complete"])
        self.assertEqual(self.lib.dfile.read_bytes(), self.draft_bytes)
        self.perform.assert_called_once()

    def test_failed_final_verification_cannot_be_retired_by_a_refresh(self):
        request = self.prepare()
        wrong = layout.apply(fixture("UPDATE Node SET NodeLock=0 WHERE _PW_ID=9"), self.ops)

        def alter_lock(step, idx, total):
            if idx < total:
                return self.csp_save(step, idx, total)
            self.db.write_bytes(wrong)
            return wrong

        self.perform.side_effect = alter_lock
        result = self.lib.command(request)
        self.assertFalse(result["nativeResult"]["complete"])
        self.assertEqual(result["nativeResult"]["verified"], 4)
        for state in (result, self.command("refresh")):
            self.assertTrue(state["conflict"])
            self.assertEqual(library.operations(state["steps"]), self.ops)
        self.assertEqual(self.lib.dfile.read_bytes(), self.draft_bytes)
        self.assertFalse((self.home / "matched").exists())

    def test_partial_rename_requires_an_unchanged_variant(self):
        self.command("discard")
        names = [rename(9, "新名甲"), rename(8, "新名乙")]
        self.command("edit", label="两支", ops=names)
        draft = self.lib.dfile.read_bytes()
        changed = fixture("UPDATE Node SET NodeVariantID=111 WHERE _PW_ID=11")
        self.db.write_bytes(layout.apply(changed, names[:1]))
        conflict = self.command("refresh")
        self.assertTrue(conflict["conflict"])
        self.assertEqual(self.lib.dfile.read_bytes(), draft)
        self.db.write_bytes(layout.apply(self.original, names[:1]))
        matched = self.command("refresh")
        self.assertFalse(matched["conflict"])
        self.assertEqual(library.operations(matched["steps"]), names[1:])

    def test_legacy_draft_reopens_without_rewrite_or_weak_reconciliation(self):
        draft = json.loads(self.draft_bytes)
        draft["base"] = library._legacy_shape(layout.parse(self.original))
        draft["steps"][0]["result"] = library._legacy_shape(layout.project(self.original, self.ops))
        old = safeio.encode(draft)
        self.lib.dfile.write_bytes(old)
        state = self.command("refresh")
        self.assertFalse(state["conflict"])
        self.assertEqual(library.operations(state["steps"]), self.ops)
        self.assertEqual(self.lib.dfile.read_bytes(), old)
        changed = fixture("UPDATE Node SET NodeLock=0 WHERE _PW_ID=9")
        self.db.write_bytes(layout.apply(changed, self.ops))
        self.assertTrue(self.command("refresh")["conflict"])
        self.assertEqual(self.lib.dfile.read_bytes(), old)

    def test_external_layout_change_after_verified_prefix_keeps_original_draft(self):
        request = self.prepare()

        def external(step, idx, total):
            if idx == 2:
                self.db.write_bytes(layout.apply(self.db.read_bytes(), [rename(11, "外部改动")]))
                raise ValueError("conflict")
            return self.csp_save(step, idx, total)

        self.perform.side_effect = external
        result = self.lib.command(request)
        self.assertFalse(result["nativeResult"]["complete"])
        self.assertTrue(result["conflict"])
        self.assertEqual(self.lib.dfile.read_bytes(), self.draft_bytes)
        self.assertEqual(self.perform.call_count, 2)

    def test_snapshot_failure_or_late_data_change_aborts_before_desktop(self):
        request = self.prepare()
        with patch.object(safeio, "atomic", side_effect=OSError("backup refused")), self.assertRaises(OSError):
            self.lib.command(request)
        self.assertEqual(self.db.read_bytes(), self.original)
        self.desktop.assert_not_called()
        plan = native.prepare(self.lib, self.exe)
        self.db.write_bytes(layout.apply(self.original, [rename(8, "external")]))
        with self.assertRaises(ValueError):
            native_execute.run(self.lib, plan)
        self.db.write_bytes(self.original)
        self.lib.dfile.write_bytes(self.draft_bytes + b" ")
        with self.assertRaises(ValueError):
            native_execute.run(self.lib, plan)
        self.desktop.assert_not_called()

    def test_foreign_draft_change_during_session_survives(self):
        request = self.prepare()
        foreign = self.draft_bytes + b" "

        def changing(step, idx, total):
            result = self.csp_save(step, idx, total)
            self.lib.dfile.write_bytes(foreign)
            return result

        self.perform.side_effect = changing
        with self.assertRaisesRegex(ValueError, "请勿重复执行"):
            self.lib.command(request)
        self.assertEqual(self.lib.dfile.read_bytes(), foreign)
        self.perform.assert_called_once()
        self.assertIsNone(self.lib.live_plan)


if __name__ == "__main__":
    unittest.main()
