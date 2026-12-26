"""Turn a draft into independently valid, single-brush CSP gestures in memory."""

from __future__ import annotations

import layout

MAX_STEPS = 50
MAX_OPS = 5000


def _structure(tree):
    # CSP can change the active tool when a drag or a menu command is issued.
    return [(n["id"], n["parent"], n["name"]) for n in tree["nodes"]]


def make_plan(data: bytes, ops: list[dict]) -> list[dict]:
    """Validate the entire draft before any pointer input. Never access a file."""
    if not isinstance(ops, list) or not 1 <= len(ops) <= MAX_OPS:
        raise ValueError("实时操作数量无效")
    for op in ops:
        if not isinstance(op, dict):
            raise ValueError("实时操作格式无效")
        if op.get("op") == "rename":
            if op.keys() != {"op", "id", "name"}:
                raise ValueError("改名参数不完整或包含多余字段")
        elif op.get("op") == "move":
            if op.keys() - {"before"} != {"op", "ids", "parent"}:
                raise ValueError("移动参数不完整或包含多余字段")
            ids = op["ids"]
            if (not isinstance(ids, list) or not ids or any(not isinstance(i, str) for i in ids)
                    or len(set(ids)) != len(ids)):
                raise ValueError("请指定不重复的笔刷")
        else:
            raise ValueError("实时操作仅支持笔刷改名、组内排序和移至已有分组")

    initial = layout.parse(data)
    if initial["version"] != 145:
        raise ValueError("当前工具库版本尚未验证，请勿使用实时操作")
    plan = []
    tools = set()

    # _Tree is the same memory-only evaluator used by layout.project. Reuse the
    # snapshot for all prefixes rather than deserializing it for each gesture.
    with layout._memory(data) as db:
        tree = layout._Tree(db)

        def group(key):
            tools.add(tree.editable(key, "group")["parent"])
            if len(tools) != 1:
                raise ValueError("实时操作只能涉及同一工具下的分组")

        def brush(key):
            item = tree.editable(key, "brush")
            group(item["parent"])
            return item

        def emit(action):
            if len(plan) >= MAX_STEPS:
                raise ValueError(f"一次最多执行 {MAX_STEPS} 个原生操作，请分批处理")
            tree.replay([action])  # Includes finish() and selection/link checks.
            plan.append(action)

        for op in ops:
            if op["op"] == "rename":
                item = brush(op["id"])
                name = layout._name(op["name"])
                if item["name"] != name:
                    # CSP may ask whether to accept a duplicate. Never answer
                    # that extra dialog, even during a batch of other changes.
                    if any(key != op["id"] and tree.nodes[key]["name"].strip().casefold() == name.strip().casefold()
                           for key in tree.children[item["parent"]]):
                        raise ValueError("同组已有同名子工具，请先调整名称再实时应用")
                    emit(dict(op))
                continue

            ids, parent, anchor = op["ids"], op["parent"], op.get("before")
            group(parent)
            siblings = tree.children[parent]
            if anchor is not None:
                target = tree.editable(anchor, "brush", "other")
                if target["parent"] != parent or anchor in ids:
                    raise ValueError("插入位置与分组不一致，或落在移动项中")
            for key in ids:
                source = brush(key)["parent"]
                if source == parent:
                    continue
                # Dragging away the final visible item can remove its group.
                if not any(i != key and not tree.nodes[i]["hidden"] for i in tree.children[source]):
                    raise ValueError("每次拖动后原分组都须保留一个可见子工具")
                emit(dict(op="move", ids=[key], parent=parent, before=None))

            # CSP appends drops onto group tabs. Rebuild the requested block
            # from right to left, leaving rows already in the right place alone.
            for key in reversed(ids):
                pos = siblings.index(key)
                following = siblings[pos + 1] if pos + 1 < len(siblings) else None
                if following != anchor:
                    emit(dict(op="move", ids=[key], parent=parent, before=anchor))
                anchor = key

        actual = _structure(tree.export())
    expected = layout.project(data, ops)
    if not plan or _structure(initial) == _structure(expected):
        raise ValueError("布局没有变化，无需执行实时操作")
    if actual != _structure(expected) or layout.project(data, plan) != expected:
        raise ValueError("原生操作与草稿预览不一致，已停止")
    return plan
