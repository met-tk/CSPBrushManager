"""Windows integration checks. Only a private copy under .qa/safe is ever a target."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import layout
import safeio as io

SOURCE = (Path(os.environ.get("APPDATA", "")) / "CELSYSUserData" / "CELSYS"
          / "CLIPStudioPaintVer1_5_0" / "Tool" / "EditImageTool.todb")
QA = ROOT / ".qa" / "safe"


@unittest.skipUnless(os.name == "nt", "Windows process API required")
class Detection(unittest.TestCase):
    def test_probe_does_not_create_or_modify_files(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            folder=Path(d)
            self.assertEqual(io.write_block(folder / 'absent.todb'),'')
            self.assertEqual(list(folder.iterdir()),[])
            self.assertTrue(io.write_block(folder / 'absent' / 'absent.todb'))
            self.assertEqual(list(folder.iterdir()),[])

    def test_permission_failure_reports_low_integrity_only_if_confirmed(self):
        with patch.object(io,'_query_add_file',side_effect=PermissionError('denied')):
            for rid in (4096,8192):
                with patch.object(io,'integrity_rid',return_value=rid):
                    reason=io.write_block(ROOT/'fixture.todb')
                    self.assertTrue(reason)
                    self.assertEqual('低完整性' in reason,rid==4096)
            with patch.object(io,'integrity_rid',side_effect=OSError()):
                self.assertIn('拒绝',io.write_block(ROOT/'fixture.todb'))
    def test_denied_temp_create_never_retries(self):
        with patch.object(io.os,"open",side_effect=PermissionError(13,"denied")) as create:
            with self.assertRaisesRegex(ValueError,"系统拒绝访问"):
                io.new_temp(ROOT)
        create.assert_called_once()

    def test_temp_collisions_bounded_exclusive_and_preserve_existing(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as d:
            folder=Path(d)
            original=folder / '.brush-duplicate.tmp'
            original.write_bytes(b"do not overwrite")
            with patch.object(io.secrets,"token_hex",return_value="duplicate") as random:
                with self.assertRaisesRegex(ValueError,"连续冲突"):
                    io.new_temp(folder)
                self.assertEqual(random.call_count,8)
            self.assertEqual(original.read_bytes(),b"do not overwrite")
            with patch.object(io.secrets,"token_hex",side_effect=["duplicate","unused"]):
                fd,new=io.new_temp(folder)
                os.close(fd)
                self.assertEqual(new,folder / '.brush-unused.tmp')
            self.assertEqual(original.read_bytes(),b"do not overwrite")
    def test_app_identity(self):
        self.assertTrue(io._is_paint("CLIPStudioPaint.exe"))
        self.assertTrue(io._is_paint("CLIP STUDIO PAINT.EXE"))
        self.assertFalse(io._is_paint("CLIPStudio.exe"))
        self.assertFalse(io._is_paint("CSPBrushManager.exe"))

    def test_detection_uses_both_paths_and_fails_closed(self):
        for snap, windows, blocked in (
            (True, False, True), (False, True, True), (False, False, False)
        ):
            with self.subTest(snapshot=snap, windows=windows):
                with patch.object(io, "_snapshot_running", return_value=snap), \
                        patch.object(io, "_paint_windows_running", return_value=windows):
                    self.assertEqual(io.running(), blocked)
        with patch.object(io, "_snapshot_running", side_effect=OSError):
            self.assertTrue(io.running())
        with patch.object(io, "_snapshot_running", return_value=False), \
                patch.object(io, "_paint_windows_running", side_effect=OSError):
            self.assertTrue(io.running())


@unittest.skipUnless(os.name == "nt" and SOURCE.is_file(), "Needs a local CSP tool library")
class SafeWrites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for directory in (QA.parent, QA):
            if directory.is_symlink() or directory.is_junction() or directory.resolve() != directory:
                raise ValueError("QA path must stay in project")
            directory.mkdir(exist_ok=True)
        cls.old = io.read_stable(SOURCE)
        tree = layout.parse(cls.old)
        if tree["version"] != 145:
            raise unittest.SkipTest("Requires CSP database version 145")
        brush = next(n for n in tree["nodes"] if n["kind"] == "brush" and not n["hidden"])
        cls.new = layout.apply(cls.old, [{"op": "rename", "id": brush["id"], "name": "QA 临时笔触"}])
        if cls.new == cls.old:
            raise ValueError("Test must change the in-memory fixture")

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=QA, prefix="副本-")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.assertEqual(self.base.parent, QA)
        self.db = self.base / SOURCE.name
        self.home = self.base / "管理器"
        with self.db.open("xb") as stream:
            stream.write(self.old)
        self.check_copy()

    def check_copy(self):
        self.assertEqual(self.db.resolve(), self.base / SOURCE.name)
        self.assertEqual(self.home.resolve(), self.base / "管理器")
        self.assertFalse(self.db.samefile(SOURCE))
        self.assertTrue(self.base.is_relative_to(QA))

    def attempt(self, old, new, running=(False, False)):
        self.check_copy()
        with patch.object(io, "running", side_effect=running):
            return Path(io.install(self.db, old, new, self.home))

    def tearDown(self):
        self.assertFalse(list(self.base.rglob(".brush-*.tmp")))

    def test_exclusive_handle_and_file_identity(self):
        before = self.db.stat().st_ino
        with io.guarded_input(self.db) as f:
            self.assertTrue(before)
            self.assertEqual(os.fstat(f.fileno()).st_ino, before)
            self.assertEqual(self.db.stat().st_ino, before)
            self.assertEqual(f.read(), self.old)
            with self.assertRaises(PermissionError):
                self.db.read_bytes()
            with self.assertRaises(PermissionError):
                self.db.open("r+b").close()
        self.assertEqual(io.read_stable(self.db), self.old)

    def test_atomic_change_backup_and_restore(self):
        before = self.db.stat().st_ino
        backup = self.attempt(self.old, self.new)
        self.assertNotEqual(self.db.stat().st_ino, before)
        self.assertEqual(io.read_stable(self.db), self.new)
        self.assertTrue(backup.is_relative_to(self.home / "backups"))
        self.assertEqual(io.read_stable(backup), self.old)
        self.assertEqual(json.loads(backup.with_name("record.json").read_bytes()),
                         {"before": io.sha(self.old), "after": io.sha(self.new), "source": str(self.db)})
        self.assertIsNone(io.last_backup(self.home, self.db, io.sha(self.old)))
        self.assertIsNone(io.last_backup(self.home, self.base / "other", io.sha(self.new)))
        found, expected = io.last_backup(self.home, self.db, io.sha(self.new))
        candidate = io.read_stable(found)
        self.assertEqual(io.sha(candidate), expected)
        undo = self.attempt(self.new, candidate)
        self.assertEqual(io.read_stable(self.db), self.old)
        self.assertEqual(io.read_stable(undo), self.new)
        self.assertEqual(io.last_backup(self.home, self.db, io.sha(self.old)), (undo, io.sha(self.new)))

    def test_sidecars_block_operations(self):
        for suffix in ("-journal", "-wal", "-shm"):
            marker = self.db.with_name(self.db.name + suffix)
            marker.touch(exist_ok=False)
            with self.assertRaises(ValueError):
                io.read_stable(self.db)
            with self.assertRaises(ValueError):
                self.attempt(self.old, self.new)
            marker.unlink()
        self.assertEqual(self.db.read_bytes(), self.old)

    def test_running_at_either_check(self):
        for checks in ((True,), (False, True)):
            with self.assertRaisesRegex(ValueError, "退出"):
                self.attempt(self.old, self.new, checks)
            self.assertEqual(self.db.read_bytes(), self.old)

    def test_locked_or_changed_source(self):
        with self.db.open("rb"), self.assertRaisesRegex(ValueError, "占用"):
            self.attempt(self.old, self.new)
        self.db.write_bytes(self.new)
        with self.assertRaisesRegex(ValueError, "发生改变"):
            self.attempt(self.old, self.new)
        self.assertEqual(self.db.read_bytes(), self.new)
        self.assertIsNone(io.last_backup(self.home, self.db, io.sha(self.new)))

    def test_backup_failure_or_rename_failure(self):
        for target in ("atomic", "_replace_guarded"):
            with patch.object(io, target, side_effect=OSError("QA error")):
                with self.assertRaises(OSError):
                    self.attempt(self.old, self.new)
            self.assertEqual(self.db.read_bytes(), self.old)
            self.assertIsNone(io.last_backup(self.home, self.db, io.sha(self.new)))

    def test_backup_complete_but_library_directory_denied(self):
        create=os.open
        attempted=[]
        def refuse(path,*args,**kwargs):
            if Path(path).parent==self.db.parent and Path(path).name.startswith('.brush-'):
                attempted.append(path)
                raise PermissionError(13,'read only fixture')
            return create(path,*args,**kwargs)
        with patch.object(io.os,'open',side_effect=refuse), patch.object(io,'_replace_guarded') as swap:
            with self.assertRaisesRegex(ValueError,'工具库未替换，草稿已保留'):
                self.attempt(self.old,self.new)
            swap.assert_not_called()
        self.assertEqual(len(attempted),1)
        self.assertEqual(self.db.read_bytes(),self.old)
        backups=list((self.home/'backups').glob('*/EditImageTool.todb'))
        self.assertEqual(len(backups),1)
        self.assertEqual(backups[0].read_bytes(),self.old)
        self.assertTrue(backups[0].with_name('pending.json').exists())
        self.assertIsNone(io.last_backup(self.home,self.db,io.sha(self.new)))

    def test_recheck_access_before_backup(self):
        with patch.object(io,'_query_add_file',side_effect=PermissionError("test")), \
                patch.object(io,'new_temp',side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError,'Windows'):
                self.attempt(self.old,self.new)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.db.read_bytes(),self.old)

    def test_incompatible_or_no_change(self):
        db = sqlite3.connect(":memory:")
        try:
            db.deserialize(self.new)
            db.execute("update Manager set Version = 146")
            db.commit()
            future = db.serialize()
        finally:
            db.close()
        for blob in (self.old, future, b"corrupt"):
            with self.assertRaises(ValueError):
                self.attempt(self.old, blob)
        self.assertFalse(self.home.exists())
        self.assertEqual(self.db.read_bytes(), self.old)


if __name__ == "__main__":
    unittest.main()
