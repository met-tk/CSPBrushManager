"""Read and edit CSP tool snapshots. All SQLite work is on deserialized bytes."""

from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager

_END = b"\x00"
_ID = re.compile("[0-9a-f]{32}")
_BRUSH = {10, 11, 14}
_POINTERS = ("NodeFirstChildUuid", "NodeNextUuid", "NodeSelectedUuid")
_FIELDS = (
    "NodeUuid", "NodeName", "NodeShortCutKey", "NodeIcon", "NodeIconColor",
    "NodeHidden", "NodeInstalledState", "NodeInstalledVersion", "NodeLock",
    "NodeInputOp", "NodeOutputOp", "NodeRangeOp", *_POINTERS, "NodeVariantID",
    "NodeInitVariantID", "NodeCustomIcon", "NodeHideByGrade", "NodeDefaultIdentifier",
    "NodeMaterialIDExists", "NodeMaterialContentID", "NodeMaterialUuid",
)


@contextmanager
def _memory(data: bytes):
    if not isinstance(data, bytes) or not data.startswith(b"SQLite format 3\0"):
        raise ValueError("工具库不是有效的 SQLite 快照")
    if data[18:20] != b"\x01\x01":
        raise ValueError("不支持使用 WAL 格式或尚未完成保存的工具库")
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(data)
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        db.row_factory = sqlite3.Row
        schema = {r[0]: r[1] for r in db.execute("SELECT name,type FROM sqlite_master")}
        if any(schema.get(t) != "table" for t in ("Node", "Manager", "Variant")):
            raise ValueError("缺少 CSP 工具表")
        if "trigger" in schema.values():
            raise ValueError("无法处理带有额外触发器的工具库")
        yield db
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"无法读取或校验工具库，{exc}") from exc
    finally:
        db.close()


def _pointer(raw: bytes) -> str | None:
    if raw == _END:
        return None
    if not isinstance(raw, bytes) or len(raw) != 16:
        raise ValueError("节点链接格式异常")
    return raw.hex()


def _icon_color(value: int | None) -> str | None:
    # CSP stores an explicit color as 0x01RRGGBB. Unset (0) differs from black.
    if type(value) is int and 0x01000000 <= value <= 0x01FFFFFF:
        return f"#{value & 0xFFFFFF:06x}"
    return None


def _name(value: str) -> str:
    if (not isinstance(value, str) or not value.strip()
            or re.search(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]", value)
            or len(value.encode("utf-16le")) > 256):
        raise ValueError("名称不能为空、包含控制字符或超过 128 个 UTF-16 单元")
    return value


def _check(db):
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("工具库完整性校验失败")
    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("工具库关联校验失败")


class _Tree:
    def __init__(self, db):
        managers = db.execute("SELECT RootUuid,CurrentNodeUuid,Version FROM Manager").fetchall()
        if len(managers) != 1:
            raise ValueError("工具库管理记录异常")
        self.root = _pointer(managers[0][0])
        self.current = _pointer(managers[0][1])
        self.version = managers[0][2]
        self.nodes = {}
        self.children = {}
        self.original = {}

        rows = {}
        # Older snapshots can be previewed without this display-only column.
        # The stricter field whitelist for writes is still enforced in commit().
        has_color = any(row[1] == "NodeIconColor" for row in db.execute("PRAGMA table_info(Node)"))
        color_column = "NodeIconColor" if has_color else "NULL AS NodeIconColor"
        for row in db.execute(
            "SELECT NodeUuid,NodeName,NodeIcon,NodeLock,NodeHidden,NodeHideByGrade,"
            "NodeInputOp,NodeOutputOp,NodeFirstChildUuid,NodeNextUuid,NodeSelectedUuid,"
            f"NodeVariantID,NodeInitVariantID,{color_column} FROM Node"
        ):
            key = _pointer(row["NodeUuid"])
            if not key or key in rows:
                raise ValueError("工具库存在空白或重复的节点标识")
            rows[key] = row
        variants = {row[0] for row in db.execute("SELECT VariantID FROM Variant")}

        def visit(key, parent, depth):
            if depth > 3 or key in self.nodes or key not in rows:
                raise ValueError("工具库存在循环链接、重复节点或无效层级")
            source = rows[key]
            first, nxt, selected = (_pointer(source[c]) for c in _POINTERS)
            self.original[key] = (source["NodeName"], first, nxt, selected)
            if not isinstance(source["NodeName"], str):
                raise ValueError("工具节点名称格式异常")
            if depth == 0 and nxt is not None:
                raise ValueError("工具库根链接异常")
            if depth == 3:
                if first or selected:
                    raise ValueError("子工具意外包含下级节点")
                if (source["NodeVariantID"] not in variants
                        or source["NodeInitVariantID"] not in variants):
                    raise ValueError("子工具参数引用缺失")
                brush = source["NodeInputOp"] == source["NodeOutputOp"] in _BRUSH
                kind = "brush" if brush else "other"
            else:
                kind = ("root", "tool", "group")[depth]
            self.nodes[key] = {
                "id": key, "parent": parent, "name": source["NodeName"], "kind": kind,
                "selected": selected, "variant": source["NodeVariantID"] or None,
                "locked": bool(source["NodeLock"]), "icon": source["NodeIcon"],
                "iconColor": _icon_color(source["NodeIconColor"]),
                "hidden": bool(source["NodeHidden"] or source["NodeHideByGrade"]),
            }
            children = self.children[key] = []
            child = first
            while child:
                children.append(child)
                child = visit(child, key, depth + 1)
            if depth < 3 and selected not in children:
                raise ValueError("工具库包含空分组或选择指向了其他分组")
            return nxt

        visit(self.root, None, 0)
        if len(rows) != len(self.nodes):
            raise ValueError("工具库中存在无法从根节点访问的工具")
        if self.current not in self.nodes or self.nodes[self.current]["kind"] not in ("brush", "other"):
            raise ValueError("当前工具引用无效")

    def export(self):
        nodes = []

        def append(key):
            nodes.append(self.nodes[key])
            for child in self.children[key]:
                append(child)

        append(self.root)
        return {"root": self.root, "current": self.current, "version": self.version, "nodes": nodes}

    def replay(self, ops):
        if not isinstance(ops, list):
            raise ValueError("需要操作列表")
        for op in ops:
            self.change(op)
        if ops:
            self.finish()

    def editable(self, key, *kinds):
        if not isinstance(key, str) or key not in self.nodes:
            raise ValueError("工具或分组已不存在，请重新加载")
        node = self.nodes[key]
        if node["kind"] not in kinds:
            raise ValueError("不支持对此类节点执行该操作")
        while key:
            if self.nodes[key]["hidden"]:
                raise ValueError("无法更改隐藏工具")
            key = self.nodes[key]["parent"]
        return node

    def change(self, op):
        if not isinstance(op, dict):
            raise ValueError("无效操作")
        kind = op.get("op")
        key = op.get("id")
        parent = op.get("parent")
        if kind == "rename":
            node = self.editable(key, "brush", "group")
            node["name"] = _name(op.get("name"))
        elif kind == "group":
            self.editable(parent, "tool")
            if (not isinstance(key, str) or not _ID.fullmatch(key) or key in self.nodes
                    or key == "0" * 32):
                raise ValueError("新分组标识无效或已被使用")
            self.nodes[key] = {
                "id": key, "parent": parent, "name": _name(op.get("name")), "kind": "group",
                "selected": None, "variant": None, "locked": False, "icon": None,
                "iconColor": None, "hidden": False,
            }
            self.children[key] = []
            self.children[parent].append(key)
        elif kind == "move":
            self.move(op.get("ids"), parent, op.get("before"))
        else:
            raise ValueError("不支持此操作")

    def move(self, ids, parent, before):
        destination = self.editable(parent, "tool", "group")
        if (not isinstance(ids, list) or not ids or any(not isinstance(i, str) for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("移动列表不能为空或包含重复项")
        moving = set(ids)
        target = self.children[parent]
        if before is not None and (before not in target or before in moving):
            raise ValueError("移动位置已经失效")
        kind = "brush" if destination["kind"] == "group" else "group"
        sources = set()
        for key in ids:
            old = self.editable(key, kind)["parent"]
            if kind == "group" and old != parent:
                raise ValueError("分组仅可在同一工具内排序")
            sources.add(old)
        for source in sources:
            siblings = self.children[source]
            siblings[:] = [child for child in siblings if child not in moving]
        pos = len(target) if before is None else target.index(before)
        target[pos:pos] = ids
        for key in ids:
            self.nodes[key]["parent"] = parent

    def finish(self):
        # Some moves briefly empty a group. Only the final layout goes to SQLite.
        for key, node in self.nodes.items():
            if node["kind"] not in ("group", "tool", "root"):
                continue
            children = self.children[key]
            if not children:
                raise ValueError(f"分组「{node['name']}」至少要保留一个子工具")
            if node["selected"] not in children:
                node["selected"] = next((i for i in children if not self.nodes[i]["hidden"]), None)
                if not node["selected"]:
                    raise ValueError(f"分组「{node['name']}」需要一个可见子工具")
            if key not in self.original:
                icon = self.nodes[children[0]]["icon"]
                node["icon"] = icon if isinstance(icon, int) and 0 < icon < 10000 else 101

        # Moving the active brush also moves the selection path, without changing
        # Manager.CurrentNodeUuid or shortcut and object references.
        key = self.current
        while key != self.root:
            parent = self.nodes[key]["parent"]
            self.nodes[parent]["selected"] = key
            key = parent

    def commit(self, db):
        columns = {row[1] for row in db.execute("PRAGMA table_info(Node)")}
        if columns != {"_PW_ID", *_FIELDS}:
            raise ValueError("未知的工具库字段，请先验证 CSP 版本兼容性")
        db.execute("PRAGMA query_only=OFF")
        nxt = {item: right for items in self.children.values()
               for item, right in zip(items, items[1:])}

        def encode(key):
            return bytes.fromhex(key) if key else _END

        for key, node in self.nodes.items():
            first = next(iter(self.children[key]), None)
            links = first, nxt.get(key), node["selected"]
            if self.original.get(key) == (node["name"], *links):
                continue
            if key in self.original:
                db.execute(
                    "UPDATE Node SET NodeName=?,NodeFirstChildUuid=?,NodeNextUuid=?,"
                    "NodeSelectedUuid=? WHERE NodeUuid=?",
                    (node["name"], *map(encode, links), encode(key)),
                )
            else:
                # Defaults of custom groups observed in the CSP 145 layout.
                values = dict.fromkeys(_FIELDS, 0)
                values.update(NodeUuid=encode(key), NodeName=node["name"], NodeIcon=node["icon"],
                              NodeCustomIcon=None, NodeMaterialUuid="")
                values.update(zip(_POINTERS, map(encode, links)))
                db.execute(f"INSERT INTO Node ({','.join(_FIELDS)}) VALUES "
                           f"({','.join('?' for _ in _FIELDS)})", tuple(values.values()))
        db.commit()
        db.execute("PRAGMA query_only=ON")


def parse(data: bytes) -> dict:
    """Return the complete tool tree in display order, including non-brush leaves."""
    with _memory(data) as db:
        return _Tree(db).export()


def project(data: bytes, ops: list[dict]) -> dict:
    """Preview the same ordered changes as apply(), without touching SQLite rows."""
    with _memory(data) as db:
        tree = _Tree(db)
        tree.replay(ops)
        return tree.export()


def apply(data: bytes, ops: list[dict]) -> bytes:
    """Apply a batch atomically to an isolated copy. No file handles are opened."""
    if not isinstance(ops, list):
        raise ValueError("需要操作列表")
    with _memory(data) as db:
        tree = _Tree(db)
        if not ops:
            return data
        _check(db)
        tree.replay(ops)
        tree.commit(db)
        if not db.total_changes:
            return data
        result = db.serialize()
    with _memory(result) as db:
        _check(db)
        if _Tree(db).export() != tree.export():
            raise ValueError("写入副本与预期布局不一致")
    return result
