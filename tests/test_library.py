"""Integration tests with a disposable copy of the installed tool library.

Run with the bundled Windows runtime. No UI, network, or installed database writes.
"""

import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import layout
from library import CACHE, CATALOG, DB, Library, io


def node(state, key):
    return next(n for n in state["nodes"] if n["id"] == key)


def rename(key, name):
    return {"op": "rename", "id": key, "name": name}


@unittest.skipUnless(os.name == "nt" and DB.is_file(), "需要已配置的 Windows CSP 工具库")
class LibraryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix=".qa-library-", dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.assertEqual(self.base.parent, ROOT)
        self.home = self.base / "home"
        self.path = self.base / DB.name
        self.original = io.read_stable(DB)
        self.path.write_bytes(self.original)
        self.assertFalse(self.path.samefile(DB))
        for path in (CACHE, CATALOG):
            if path.is_file():
                (self.base / path.name).write_bytes(io.read_stable(path))
        self.open_copy()
        by_group = {}
        for n in self.state["nodes"]:
            if n["kind"] == "brush" and not n["hidden"]:
                by_group.setdefault(n["parent"], []).append(n["id"])
        self.source = max(by_group, key=lambda k: len(by_group[k]))
        self.a, self.b, self.c = by_group[self.source][:3]
        self.dest = next(k for k in by_group if k != self.source)
        self.anchor = by_group[self.dest][0]

    def open_copy(self):
        self.lib = Library(path=self.path, home=self.home, cache=self.base / CACHE.name,
                           catalog=self.base / CATALOG.name)
        self.state = self.lib.command({"cmd": "load"})
        self.assertTrue(self.state["test"])
        self.assertEqual(self.state["source"], str(self.path))
        self.assertEqual(self.lib.path.resolve().parent, self.base)

    def send(self, cmd, **kwargs):
        self.state = self.lib.command({"cmd": cmd, "rev": self.state["rev"], **kwargs})
        return self.state

    @contextmanager
    def pretend_paint(self, running):
        # This patch lives only in the test process. Check every install call
        # against the specific disposable path before invoking the real writer.
        install = io.install

        def copy_only(path, old, new, home):
            self.assertEqual(path.resolve(), self.base / DB.name)
            self.assertEqual(home.resolve(), self.base / "home")
            self.assertFalse(path.samefile(DB))
            return install(path, old, new, home)

        self.assertEqual(self.lib.path.resolve(), self.base / DB.name)
        self.assertFalse(self.lib.path.samefile(DB))
        with patch.object(io, "install", copy_only), patch.object(io, "running", return_value=running):
            yield

    def test_write_block_leaves_edit_and_export_available(self):
        with self.pretend_paint(False), patch.object(io,'write_block',return_value='受限'), \
                patch.object(io,'install',side_effect=AssertionError):
            self.send('edit',label='改名',ops=[rename(self.a,'测试受限')])
            self.assertEqual(self.state['writeBlock'],'受限')
            saved=self.lib.dfile.read_bytes()
            state=self.lib.command({'cmd':'poll','rev':self.state['rev']})
            self.assertEqual(state['writeBlock'],'受限')
            for cmd in ['commit','restore']:
                with self.assertRaisesRegex(ValueError,'受限'):
                    self.send(cmd,confirm=cmd)
            self.assertFalse((self.home/'applied').exists())
            self.assertFalse((self.home/'backups').exists())
            self.assertEqual(self.path.read_bytes(),self.original)
            self.assertTrue(Path(self.send('export')['result']).is_file())
            self.assertEqual(self.lib.dfile.read_bytes(),saved)

    def test_draft_resume_export_commit_restore(self):
        rev = self.state["rev"]
        edits = [rename(self.a, "笔触甲"), rename(self.b, "笔触乙")]
        moved = {"op": "move", "ids": [self.b, self.a], "parent": self.dest,
                 "before": self.anchor}
        self.send("edit", label="测试改名", ops=edits)
        with self.assertRaises(ValueError):
            self.lib.command({"cmd": "undo", "rev": rev})
        self.send("edit", label="测试移动", ops=[moved])
        self.assertEqual(len(self.state["steps"]), 2)
        self.assertEqual(node(self.state, self.a)["parent"], self.dest)
        self.send("undo")
        self.assertEqual(node(self.state, self.a)["parent"], self.source)
        self.assertEqual(node(self.state, self.a)["name"], "笔触甲")
        self.open_copy()
        self.assertEqual(self.state["redo"], 1)
        self.send("redo")
        moved_ids = [n["id"] for n in self.state["nodes"] if n["parent"] == self.dest]
        pos = moved_ids.index(self.anchor)
        self.assertEqual(moved_ids[pos - 2:pos], [self.b, self.a])
        self.assertEqual(self.path.read_bytes(), self.original)

        with self.pretend_paint(True):
            exported = Path(self.send("export")["result"])
            self.assertTrue(exported.resolve().is_relative_to(self.home / "copies"))
            candidate = exported.read_bytes()
            self.assertEqual(layout.parse(candidate), layout.project(self.original, [*edits, moved]))
            with self.assertRaisesRegex(ValueError, "退出"):
                self.send("commit", confirm="commit")
            self.assertEqual(self.path.read_bytes(), self.original)
        with self.pretend_paint(False):
            with self.assertRaises(ValueError):
                self.send("commit")
            self.assertEqual(self.path.read_bytes(), self.original)
            backup = Path(self.send("commit", confirm="commit")["result"])
            self.assertTrue(backup.resolve().is_relative_to(self.home / "backups"))
            self.assertEqual(backup.read_bytes(), self.original)
            self.assertEqual(self.path.read_bytes(), candidate)
            self.assertEqual(self.state["steps"], [])
            self.assertTrue(self.state["restore"])
        with self.pretend_paint(True), self.assertRaisesRegex(ValueError, "退出"):
            self.send("restore", confirm="restore")
        self.assertEqual(self.path.read_bytes(), candidate)
        with self.pretend_paint(False):
            recovery = Path(self.send("restore", confirm="restore")["result"])
            self.assertEqual(recovery.read_bytes(), candidate)
        self.assertEqual(self.path.read_bytes(), self.original)

    def test_running_csp_never_writes_database(self):
        """The running-state guard must leave the copy byte-for-byte unchanged.

        Editing is allowed to create a local draft while CSP is open. A commit
        must stop before the database replacement, so a future native
        controller cannot accidentally fall through to the writer.
        """
        change = rename(self.a, "运行时草稿")
        with self.pretend_paint(True):
            draft = self.send("edit", label="运行时改名", ops=[change])
            self.assertTrue(draft["running"])
            self.assertEqual(self.path.read_bytes(), self.original)
            with self.assertRaisesRegex(ValueError, "退出"):
                self.send("commit", confirm="commit")
            self.assertEqual(self.path.read_bytes(), self.original)
            self.assertEqual(self.state["steps"][0]["ops"], [change])

    def test_external_layout_conflict(self):
        self.send("edit", label="本地", ops=[rename(self.a, "管理器草稿")])
        alternate = layout.apply(self.original, [rename(self.c, "外部更新")])
        io.atomic(self.path, alternate, replace=True)
        self.send("poll")
        self.assertTrue(self.state["conflict"])
        self.assertEqual(node(self.state, self.c)["name"], "外部更新")
        with self.pretend_paint(False):
            with self.assertRaises(ValueError):
                self.send("commit", confirm="commit")
        self.assertEqual(self.path.read_bytes(), alternate)
        self.send("rebase")
        self.assertFalse(self.state["conflict"])
        self.assertEqual(node(self.state, self.c)["name"], "外部更新")
        self.assertEqual(node(self.state, self.a)["name"], "管理器草稿")
        self.send("discard")
        self.assertEqual(self.state["steps"], [])
        self.assertEqual(self.path.read_bytes(), alternate)

    def test_saved_csp_changes_match_draft_during_session(self):
        edits = [rename(self.a, "改名甲"), rename(self.b, "改名乙")]
        move = {"op":"move", "ids":[self.c], "parent":self.dest, "before":self.anchor}
        self.send("edit",label="批量改名",ops=edits)
        self.send("edit",label="移动",ops=[move])
        with self.pretend_paint(True):
            for operations, remaining in [(edits[:1], 2), (edits, 1), (edits+[move], 0)]:
                latest = layout.apply(self.original, operations)
                io.atomic(self.path,latest,replace=True)
                self.send("poll")
                self.assertFalse(self.state["conflict"])
                self.assertEqual(len(self.state["steps"]),remaining)
                self.assertTrue(self.state["matched"])
                self.assertEqual(self.path.read_bytes(),latest)
            self.assertEqual(node(self.state,self.c)["parent"],self.dest)
            self.assertEqual(len(list((self.home/"matched").glob("*.json"))),3)

    def test_unrelated_external_rename_never_silently_dropped(self):
        edits = [rename(self.a,"甲"),rename(self.b,"乙")]
        self.send("edit",label="批量改名",ops=edits)
        latest=layout.apply(self.original,[edits[0],rename(self.c,"额外改动")])
        io.atomic(self.path,latest,replace=True)
        self.send("poll")
        self.assertTrue(self.state["conflict"])
        self.assertEqual(len(self.state["steps"][0]["ops"]),2)

    def test_draft_cleanup_problem_after_commit(self):
        change=rename(self.a,"已写入副本")
        self.send("edit",label="重命名",ops=[change])
        with self.pretend_paint(False), patch.object(self.lib,'save',side_effect=OSError('草稿占用')):
            with self.assertRaisesRegex(ValueError,'已写入'):
                self.send("commit",confirm="commit")
        self.assertEqual(self.path.read_bytes(),layout.apply(self.original,[change]))
        self.open_copy()
        self.assertEqual(self.state["steps"],[])
        self.assertTrue(self.state["restore"])


if __name__ == "__main__":
    unittest.main()
