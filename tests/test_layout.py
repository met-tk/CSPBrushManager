"""Synthetic snapshots only, independent of the installed application."""

import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from layout import apply, parse, project


def raw(n):
    return n.to_bytes(16, "big") if n else b"\0"


def uid(n):
    return raw(n).hex()


def fixture(sql=""):
    db = sqlite3.connect(":memory:")
    try:
        db.executescript("""
            PRAGMA encoding="UTF-16le";
            CREATE TABLE Manager (Version INTEGER,RootUuid BLOB,CurrentNodeUuid BLOB);
            CREATE TABLE Node (
                _PW_ID INTEGER PRIMARY KEY AUTOINCREMENT, NodeUuid BLOB, NodeName TEXT,
                NodeShortCutKey INTEGER, NodeIcon INTEGER, NodeIconColor INTEGER,
                NodeHidden INTEGER, NodeInstalledState INTEGER, NodeInstalledVersion INTEGER,
                NodeLock INTEGER, NodeInputOp INTEGER, NodeOutputOp INTEGER,
                NodeRangeOp INTEGER, NodeNextUuid BLOB, NodeFirstChildUuid BLOB,
                NodeSelectedUuid BLOB, NodeVariantID INTEGER, NodeInitVariantID INTEGER,
                NodeCustomIcon BLOB, NodeHideByGrade INTEGER, NodeDefaultIdentifier INTEGER,
                NodeMaterialIDExists INTEGER, NodeMaterialContentID INTEGER, NodeMaterialUuid TEXT
            );
            CREATE TABLE Variant (VariantID INTEGER PRIMARY KEY, Data BLOB);
        """)
        db.execute("INSERT INTO Manager VALUES (145, ?, ?)", (raw(1), raw(9)))
        # Node order in the table differs from the linked display order.
        for k, name, nxt, first, selected, op in [
            (1, "", 0, 2, 2, 0),
            (2, "钢笔", 3, 4, 4, 0),
            (3, "毛笔", 0, 6, 6, 0),
            (4, "混合分组", 5, 9, 9, 0),
            (5, "另组", 0, 11, 11, 0),
            (6, "末组", 0, 12, 12, 0),
            (7, "橡皮", 8, 0, 0, 12),
            (8, "同名", 10, 0, 0, 14),
            (9, "同名", 7, 0, 0, 11),
            (10, "笔刷", 0, 0, 0, 10),
            (11, "笔刷", 0, 0, 0, 10),
            (12, "笔刷", 0, 0, 0, 10),
        ]:
            db.execute("""
                INSERT INTO Node (NodeUuid,NodeName,NodeIcon,NodeInputOp,NodeOutputOp,
                    NodeNextUuid,NodeFirstChildUuid,NodeSelectedUuid,NodeVariantID,
                    NodeInitVariantID,NodeLock,NodeCustomIcon)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (raw(k), name, 101, op, op, raw(nxt), raw(first), raw(selected),
                  k if op else 0, k + 100 if op else 0, int(k == 9), b"icon" if op else None))
            if op:
                for variant in (k, k + 100):
                    db.execute("INSERT INTO Variant VALUES (?,?)", (variant, raw(variant)))
        db.executescript(sql)
        db.commit()
        return db.serialize()
    finally:
        db.close()


def move(ids, parent, before=None):
    return {"op": "move", "ids": [uid(i) for i in ids], "parent": uid(parent),
            "before": uid(before) if before else None}


def group(n):
    return {"op": "group", "id": uid(n), "parent": uid(2), "name": "新组"}


def children(tree, n):
    return [int(node["id"], 16) for node in tree["nodes"] if node["parent"] == uid(n)]


def data_rows(data):
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(data)
        return (db.execute("SELECT * FROM Manager").fetchall(),
                db.execute("SELECT * FROM Variant ORDER BY VariantID").fetchall(),
                db.execute("""SELECT _PW_ID,NodeUuid,NodeLock,NodeVariantID,NodeInitVariantID,
                    NodeCustomIcon FROM Node WHERE NodeInputOp<>0 ORDER BY _PW_ID""").fetchall())
    finally:
        db.close()


class LayoutTest(unittest.TestCase):
    def setUp(self):
        self.data = fixture()

    def checked(self, ops):
        result = apply(self.data, ops)
        self.assertEqual(data_rows(result), data_rows(self.data))
        actual = parse(result)
        self.assertEqual(actual, project(self.data, ops))
        return actual

    def test_read_and_noop(self):
        tree = parse(self.data)
        self.assertEqual(children(tree, 4), [9, 7, 8, 10])
        self.assertEqual(tree["current"], uid(9))
        self.assertEqual([n["kind"] for n in tree["nodes"] if n["parent"] == uid(4)],
                         ["brush", "other", "brush", "brush"])
        self.assertEqual(apply(self.data, []), self.data)
        self.assertEqual(apply(self.data, [move([9], 4, 7)]), self.data)
        self.assertEqual(project(self.data, []), tree)

    def test_cross_tool_and_selection(self):
        tree = self.checked([move([10, 9], 6, 12)])
        self.assertEqual(children(tree, 4), [7, 8])
        self.assertEqual(children(tree, 6), [10, 9, 12])
        by_id = {node["id"]: node for node in tree["nodes"]}
        for key, selected in [(1, 3), (3, 6), (6, 9), (4, 7)]:
            self.assertEqual(by_id[uid(key)]["selected"], uid(selected))
        self.assertTrue(by_id[uid(9)]["locked"])

    def test_icon_colors_are_independent_and_preserved(self):
        self.data = fixture("""
            UPDATE Node SET NodeIconColor=0x01000000 WHERE _PW_ID=2;
            UPDATE Node SET NodeIconColor=0x01ff8e98 WHERE _PW_ID=4;
            UPDATE Node SET NodeIconColor=0x01010203 WHERE _PW_ID=9;
            UPDATE Node SET NodeIconColor=0 WHERE _PW_ID=10;
            UPDATE Node SET NodeIconColor=0x02ffffff WHERE _PW_ID=11;
        """)
        tree = self.checked([group(13), move([9], 13)])
        colors = {node["id"]: node["iconColor"] for node in tree["nodes"]}
        self.assertEqual(colors[uid(2)], "#000000")
        self.assertEqual(colors[uid(4)], "#ff8e98")
        self.assertEqual(colors[uid(9)], "#010203")
        for k in (3, 10, 11, 13):
            self.assertIsNone(colors[uid(k)])

    def test_missing_icon_color_allows_preview_only(self):
        data = fixture("ALTER TABLE Node DROP COLUMN NodeIconColor")
        ops = [move([8], 6)]
        self.assertTrue(all(n["iconColor"] is None for n in project(data, ops)["nodes"]))
        with self.assertRaisesRegex(ValueError, "未知的工具库字段"):
            apply(data, ops)

    def test_batch_preserves_other_tools_and_unicode(self):
        name = "测试 ' \" いいろ鉛筆"
        result = self.checked([
            group(13), move([10, 8], 13), move([13, 5], 2, 4),
            {"op": "rename", "id": uid(8), "name": name},
            {"op": "rename", "id": uid(13), "name": "墨水"},
        ])
        self.assertEqual(children(result, 2), [13, 5, 4])
        self.assertEqual(children(result, 4), [9, 7])
        self.assertEqual(children(result, 13), [10, 8])
        by_id = {node["id"]: node for node in result["nodes"]}
        self.assertEqual(by_id[uid(8)]["name"], name)
        self.assertEqual(by_id[uid(13)]["name"], "墨水")
        self.assertEqual(by_id[uid(13)]["selected"], uid(10))

    def test_temporary_empty_group(self):
        tree = self.checked([move([11], 6), move([12], 5)])
        self.assertEqual(children(tree, 6), [11])
        self.assertEqual(children(tree, 5), [12])

    def test_bad_batches_rejected(self):
        for op in [move([11], 6), group(13), group(9), move([9], 2), move([7], 6),
                   move([9, 9], 5), move([4], 3), move([8], 4, 8), move([10], 4, 12),
                   move([8], 88), move([], 5), None, {"op": "delete", "id": uid(9)},
                   {"op": "rename", "id": uid(2), "name": "受保护"},
                   *[{"op": "rename", "id": uid(9), "name": name}
                     for name in [" ", "a\0b", "a\rb", "笔" * 129, 42, None]]]:
            for action in [apply, project]:
                with self.subTest(op=op, action=action.__name__), self.assertRaises(ValueError):
                    action(self.data, [move([8], 4, 9), op])

    def test_invalid_linkage(self):
        for sql in [
            "UPDATE Node SET NodeNextUuid=NodeUuid WHERE _PW_ID=8",
            "UPDATE Node SET NodeSelectedUuid=x'00' WHERE _PW_ID=4",
            "UPDATE Node SET NodeNextUuid=x'00' WHERE _PW_ID=7",
            "UPDATE Node SET NodeUuid=x'00' WHERE _PW_ID=9",
            "DELETE FROM Variant WHERE VariantID=109",
        ]:
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                parse(fixture(sql))

    def test_hidden(self):
        data = fixture("UPDATE Node SET NodeHideByGrade=1 WHERE _PW_ID=8")
        with self.assertRaises(ValueError):
            apply(data, [move([8], 6)])


if __name__ == "__main__":
    unittest.main()
