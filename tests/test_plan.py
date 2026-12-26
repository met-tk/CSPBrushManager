"""Purely synthetic databases. No CSP windows and no system profile access."""

import itertools
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from test_layout import children, fixture, group, move, uid
import layout
from native_plan import make_plan


def rename(i, name):
    return {"op": "rename", "id": uid(i), "name": name}


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.data = fixture()

    def checked(self, ops):
        with patch.object(layout, "apply", side_effect=AssertionError("no writes")):
            plan = make_plan(self.data, ops)
        prefix = layout.parse(self.data)
        for i, action in enumerate(plan):
            nodes = {n["id"]: n for n in prefix["nodes"]}
            if action["op"] == "move":
                self.assertEqual(len(action["ids"]), 1)
                if nodes[action["ids"][0]]["parent"] != action["parent"]:
                    self.assertIsNone(action["before"])
            else:
                self.assertEqual(action["op"], "rename")
            after = layout.project(self.data, plan[:i+1])
            self.assertNotEqual(after["nodes"], prefix["nodes"])
            self.assertEqual(set(nodes), {n["id"] for n in after["nodes"]})
            prefix = after
        self.assertEqual(prefix, layout.project(self.data, ops))
        return plan

    def test_locked_rename_with_unicode_and_rename_after_move(self):
        first = rename(9, "第一支 ’ 石墨")
        plan = self.checked([first, move([9], 5), rename(9, "素描ペン")])
        self.assertEqual(plan[0], first)
        self.assertIsNot(plan[0], first)
        self.assertEqual(plan[1], move([9], 5))

    def test_duplicate_rename_refused_before_gestures(self):
        with self.assertRaisesRegex(ValueError, "同名"):
            make_plan(self.data,[rename(8,"Ink One"),rename(9,"ink one")])
        self.checked([rename(8,"Ink One"),rename(11,"Ink One")])

    def test_cross_group_appends_before_reordering(self):
        plan = self.checked([move([8, 10], 5, 11)])
        self.assertEqual(plan[:2], [move([8], 5), move([10], 5)])
        self.assertEqual(children(layout.project(self.data, plan), 5), [8, 10, 11])
        self.assertEqual(self.checked([move([10, 9], 5)]), [move([10], 5), move([9], 5)])

    def test_permutations_and_mixed_local_and_foreign_brush_ids(self):
        for ids in itertools.permutations([8, 9, 10, 11], 3):
            with self.subTest(ids=ids):
                self.checked([move(ids, 5)])
        for ids in itertools.permutations([8, 9, 10]):
            with self.subTest(ids=ids):
                self.checked([move(ids, 4, 7)])

    def test_skip_redundant_operations_including_ordered_block(self):
        last = move([8], 4, 9)
        same = move([8, 10], 4)
        del same["before"]
        self.assertEqual(self.checked([rename(8, "同名"), same, last]), [last])
        # Brush 8 shares its name with 9. Renaming it back now triggers
        # duplicate protection first. Brush 10 has a unique name here.
        with self.assertRaisesRegex(ValueError, "同名"):
            make_plan(self.data, [rename(8,"临时"), rename(8,"同名")])
        for ops in [[same], [rename(10, "临时"), rename(10, "笔刷")],
                    [move([9], 4), move([9], 4, 7)]]:
            with self.subTest(ops=ops), self.assertRaisesRegex(ValueError, "没有变化"):
                make_plan(self.data, ops)

    def test_reject_all_invalid_operations_even_after_valid_prefix(self):
        for invalid in [
            {}, None, group(20), rename(4, "分组"), rename(2, "工具"), rename(7, "其他"),
            rename(11, "a" * 129), rename(11, "a\nb"), rename(11, "  "), rename(11, None),
            {**rename(8, "A"), "extra": 1}, {**move([8], 4), "x": 3},
            {"op": "delete", "id": uid(10)}, {"op": "move", "ids": []},
            {"op": "move", "ids": "bad", "parent": uid(4)},
            {"op": "move", "ids": [[]], "parent": uid(4)},
            {"op": "rename", "id": [], "name": "A"},
            move([11], 4), move([8], 6), rename(12, "另一工具"), move([4], 2),
            move([7], 5), move([8, 8], 5), move([9], 4, 9), move([9], 5, 8),
            move([8], 99), move([8], 4, 99), move([], 4),
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                make_plan(self.data, [rename(8, "ok"), invalid])

    def test_reject_temporarily_empty_group_even_if_restored(self):
        ops = [move([11], 4), move([9], 5)]
        self.assertEqual(children(layout.project(self.data, ops), 5), [9])
        with self.assertRaisesRegex(ValueError, "保留"):
            make_plan(self.data, ops)

    def test_hidden_items_anchors_and_ancestors(self):
        for item, op in [(1, rename(10, "X")), (2, move([10], 5)), (4, rename(9, "X")),
                         (5, move([8], 5)), (8, move([8], 4, 9)), (7, move([10], 4, 7))]:
            data = fixture(f"UPDATE Node SET NodeHideByGrade=1 WHERE _PW_ID={item}")
            with self.subTest(item=item), self.assertRaises(ValueError):
                make_plan(data, [op])
        # The remaining item is hidden. Its existing selection is still valid in SQL.
        data = fixture("UPDATE Node SET NodeHidden=1 WHERE _PW_ID=7")
        with self.assertRaisesRegex(ValueError, "保留"):
            make_plan(data, [move([8, 9, 10], 5)])

    def test_version_and_limits(self):
        with self.assertRaisesRegex(ValueError, "版本"):
            make_plan(fixture("UPDATE Manager SET Version=146"), [rename(9, "A")])
        for bad in [None, (), [], [rename(8, "同名")] * 5001]:
            with self.assertRaisesRegex(ValueError, "数量"):
                make_plan(self.data, bad)
        ops = [rename(8, f"A{i}") for i in range(50)]
        self.assertEqual(len(make_plan(self.data, ops)), 50)
        with self.assertRaisesRegex(ValueError, "50"):
            make_plan(self.data, ops + [move([9], 5)])


if __name__ == "__main__":
    unittest.main()
