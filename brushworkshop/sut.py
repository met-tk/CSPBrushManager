"""Read, validate and build CSP drawing sub tools and linked sub tool groups.

The live .todb is never opened for writing. Imported SQL is never used as an
export template. Material layers and metadata travel as opaque native files.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import io
import math
from pathlib import Path
import re
import sqlite3
import struct
import tarfile
import uuid

from PIL import Image
import safeio
import stroke
from .schema import TABLES, brush_defaults


MIB = 1024 * 1024
# A single high-resolution CSP paper layer can exceed 128 MiB. These
# envelopes remain bounded independently of the decoded image limits.
MAX_FILE = 160 * MIB
MAX_ASSETS = 256
# CSP 5.1 re-exports a 65,536-byte sequence but fails at 65,538.
# This is a per-channel reference blob limit, independent of tip count.
MAX_SEQUENCE_BYTES = 64 * 1024
MAX_TOOLS = 128
DRAWING_OPS = {(10, 10), (11, 11)}
MATERIAL_FILES = ('catalog.zip', 'info.zip', 'thumbnail/thumbnail.png', 'icedata/layerData.xml')
# Archives may contain only these exact members under the referenced subfolder.
UUID_TEXT = re.compile(r'[0-9a-fA-F-]{36}')
CATALOG = re.compile(r'\.:(?:(?:Install2?:)?Paint[0-9]+|\d{2}:\d{2}):[0-9a-f-]{36}(?::[0-9a-f-]{36})?', re.I)


@dataclass
class Source:
    node: dict
    current: dict
    initial: dict
    materials: dict = field(default_factory=dict)
    version: int = 145
    local: bool = False

    @property
    def name(self):
        return self.node['NodeName']

    def variant(self, initial=False):
        if not initial:
            return self.current
        return {**self.current, **self.initial}


def clean_name(name):
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 96:
        raise ValueError('请输入 1 至 96 个字符的笔刷名')
    if any(ord(c) < 32 or 0xd800 <= ord(c) <= 0xdfff for c in name):
        raise ValueError('笔刷名包含无效字符')
    return name.strip()


def refs(blob):
    try:
        result = stroke.readrefs(blob)
        if len(result) > MAX_ASSETS:
            raise ValueError('笔尖数量过多')
        for ref in result:
            stroke.resolve(ref, Path('.'), {})
            if len(ref[2]) > 1024 or (ref[4] and not CATALOG.fullmatch(ref[4])):
                raise ValueError('笔尖素材信息无效')
        return result
    except (struct.error, IndexError, TypeError, UnicodeError) as exc:
        raise ValueError('无法读取笔尖或纹理引用') from exc


def encode_refs(records):
    def string(s):
        data = s.encode('utf-16le')
        return struct.pack('>I', len(data)) + data

    parts = [struct.pack('>II', 8, len(records))]
    for path, kind, title, x, folder, tail in records:
        item = (string(path) + struct.pack('>I', kind) + string(title)
                + struct.pack('>I', x) + string(folder) + tail)
        parts.extend([struct.pack('>I', len(item) + 4), item])
    return b''.join(parts)


def referenced(variant, *, active_only=False):
    for slot, key in enumerate(stroke.cols):
        if not active_only or stroke.active(variant, slot):
            yield from refs(variant.get(key))


def _read_png(data):
    if not data or len(data) > 16 * MIB:
        raise ValueError('笔尖预览图过大或为空')
    with Image.open(io.BytesIO(data), formats=['PNG']) as im:
        if im.width * im.height > 4_000_000 or im.n_frames != 1:
            raise ValueError('笔尖图像尺寸超限')
        return im.convert('RGBA')


def png_mask(data):
    """A sampled ABR carries 8-bit coverage, independent of the drawing colour."""
    try:
        im = _read_png(data)
        if max(im.size) > 2048:
            raise ValueError('自绘笔尖最大为 2048 px')
        mask = im.getchannel('A')
        if not mask.getbbox():
            raise ValueError('请先画一个笔尖')
        return mask
    except (OSError, Image.DecompressionBombError, SyntaxError) as exc:
        raise ValueError('无法读取笔尖 PNG') from exc


def _check_path(path):
    if not isinstance(path, str) or len(path) > 256:
        raise ValueError('素材引用无效')
    stroke.resolve((path,), Path('.'), {})
    return 'data/' + path.rsplit(':', 1)[-1]


def _archive_assets(row):
    """Inspect the plain tar directory without extracting files or expanding zip data."""
    path = row['OriginalPath']
    layer = _check_path(path)
    ident = row.get('MaterialUuid') or ''
    prefix = ident + '/' if ident else ''
    if ident and (not UUID_TEXT.fullmatch(ident) or path.rsplit(':', 2)[0] !=
                  (row.get('CatalogPath') or '') + ':' + ident):
        raise ValueError('子素材编号与目录不匹配')
    if len(path.split(':')) == 7 and not ident:
        raise ValueError('缺少子素材编号')
    expected = prefix + layer
    allowed = {*MATERIAL_FILES[:2], expected, *(prefix + k for k in MATERIAL_FILES[2:])}
    data = row.get('FileData')
    if not isinstance(data, bytes) or len(data) > MAX_FILE or len(data) < 1024:
        raise ValueError('素材包大小无效')
    # CSP writes plain tar regular files. Inspect each raw header explicitly
    # so extended headers, sparse files and links cannot redirect paths.
    offset = 0
    items = set()
    thumb = payload = None
    while offset + 512 <= len(data):
        block = data[offset:offset + 512]
        if not block.strip(b'\0'):
            if data[offset:].strip(b'\0'):
                raise ValueError('素材包尾部无效')
            break
        item = tarfile.TarInfo.frombuf(block, 'utf-8', 'strict')
        offset += 512
        name = item.name
        if (item.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or item.linkname
                or name in items or len(items) >= 32
                or name not in allowed
                or not 0 < item.size <= len(data) - offset):
            raise ValueError('素材包包含不支持的项目')
        items.add(name)
        if name == expected:
            # Opaque native layer. Keep a view to avoid copying a large file.
            payload = memoryview(data)[offset:offset + item.size]
        if name == prefix + 'thumbnail/thumbnail.png':
            if item.size > 16 * MIB:
                raise ValueError('笔尖预览图过大')
            thumb = data[offset:offset + item.size]
        offset += (item.size + 511) // 512 * 512
    if payload is None or not thumb or offset > len(data):
        raise ValueError('素材缺少原生图层或缩略图')
    return thumb, payload


def same_material(first, second):
    """Compare the registered image, allowing a repacked tar with new timestamps."""
    if first['FileData'] == second['FileData']:
        return True
    return _archive_assets(first)[1] == _archive_assets(second)[1]


def archive_thumbnail(row):
    thumb, _ = _archive_assets(row)
    # Re-encode previews. No archive-supplied metadata is served by the UI.
    return stroke.png(_read_png(thumb))


def material_row(ref, root, dirs):
    """Resolve only an installed reference, never an uploaded/or client-supplied path."""
    src = ref[0]
    layer = _check_path(src)
    base = stroke.resolve(ref, root, dirs).parent.parent
    if not base.is_relative_to(root) or any(
            p.is_symlink() or p.is_junction() for p in (base, *base.parents) if p.is_relative_to(root)):
        raise ValueError('素材目录无效')
    # Only the abbreviated .:Paint... form asks CSP to prepend Install.
    # A fully qualified .:Install:Paint... reference is already complete.
    installed = src.lower().startswith('.:paint')
    folder = ref[4] or ('' if installed else src.rsplit(':', 2)[0])
    suffix = src.rsplit(':', 2)[0][len(folder) + 1:] if folder else ''
    if suffix and (not UUID_TEXT.fullmatch(suffix) or base.name != suffix):
        raise ValueError('子素材所在目录无效')
    # In a catalog containing several materials, the two metadata files
    # belong to the parent. Native image entries keep the child's UUID.
    catalog = base.parent if suffix else base
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:', format=tarfile.USTAR_FORMAT) as tar:
        for name in (*MATERIAL_FILES[:2], layer, *MATERIAL_FILES[2:]):
            path = (catalog if name in MATERIAL_FILES[:2] else base) / name
            if path.parent.is_symlink() or path.parent.is_junction() or path.is_symlink() or path.is_junction():
                raise ValueError('素材文件指向其他目录')
            if not path.is_file():
                if name in (layer, 'thumbnail/thumbnail.png'):
                    raise ValueError('缺少笔尖或纹理的原生素材，请从 CSP 导出对应的 .sut')
                continue
            if not 0 < path.stat().st_size <= MAX_FILE - buf.tell():
                raise ValueError('素材包超出大小限制')
            raw = safeio.read_stable(path)
            entry = tarfile.TarInfo(path.relative_to(catalog).as_posix())
            entry.size = len(raw)
            tar.addfile(entry, io.BytesIO(raw))
    row = dict(InstallFolder=int(installed), OriginalPath=src, OldMaterial=0, FileData=buf.getvalue(),
               CatalogPath=folder, MaterialUuid=suffix if UUID_TEXT.fullmatch(suffix) else '')
    archive_thumbnail(row)
    return row


def _columns(table, group=False):
    columns = TABLES[table]
    if table == 'MaterialFile' and group:
        return {**columns, 'NodeIndexForMaterial': 'INTEGER'}
    return columns


def _rows(db, table, limit, *, group=False):
    columns = _columns(table, group)
    info = db.execute(f'PRAGMA table_xinfo("{table}")').fetchall()
    if not info or len(info) > 640 or any(col['hidden'] for col in info):
        raise ValueError('工具表结构无效')
    present = {r['name'] for r in info}
    names = [k for k in columns if k in present]
    if not names:
        raise ValueError('无法识别工具表')
    # All names and limits are program constants, never supplied by the file.
    sql = 'SELECT ' + ','.join(names) + f' FROM "{table}" LIMIT ?'
    size = 0
    for i, row in enumerate(db.execute(sql, (limit + 1,))):
        if i >= limit:
            raise ValueError('工具、参数或素材数量超出限制')
        result = {}
        for key in names:
            value = row[key]
            if value is None:
                continue
            affinity = columns[key]
            if affinity in ('BLOB', ''):
                if not isinstance(value, bytes) or (key != 'FileData' and len(value) > 2 * MIB):
                    raise ValueError('工具二进制参数无效')
                size += len(value)
                if size > MAX_FILE:
                    raise ValueError('笔刷数据超出限制')
            elif affinity == 'TEXT':
                if not isinstance(value, str) or len(value) > 4096:
                    raise ValueError('工具名称或路径无效')
            elif not isinstance(value, (int, float)) or not math.isfinite(value) or abs(value) > 2**53:
                raise ValueError('笔刷数值无效')
            elif affinity == 'INTEGER' and type(value) is not int:
                raise ValueError('笔刷整数参数无效')
            result[key] = value
        yield result


@dataclass
class Collection:
    brushes: list[Source]
    group: bool = False
    skipped: int = 0


def _ordered(nodes, root):
    """Follow CSP's sibling links, not row IDs. A tool group has one level."""
    by_id = {n['NodeUuid']: n for n in nodes}
    if len(by_id) != len(nodes) or root not in by_id or any(len(uid) != 16 for uid in by_id):
        raise ValueError('子工具标识重复或缺失')
    parent = by_id.pop(root)
    if not by_id:
        if parent.get('NodeFirstChildUuid', b'\0') != b'\0':
            raise ValueError('子工具引用不完整')
        return [parent], False
    if (parent.get('NodeInputOp'), parent.get('NodeOutputOp')) != (0, 0):
        raise ValueError('无法识别工具组')
    link = parent['NodeFirstChildUuid']
    ordered = []
    while link != b'\0':
        child = by_id.pop(link, None)
        if child is None or child.get('NodeFirstChildUuid', b'\0') != b'\0':
            raise ValueError('工具组中含有循环、嵌套或缺失的工具')
        ordered.append(child)
        link = child.get('NodeNextUuid', b'\0')
    if by_id or not ordered:
        raise ValueError('工具组中有未连接的子工具')
    return ordered, True


def _read(db):
    tables = set()
    for kind, name, sql in db.execute('SELECT type,name,sql FROM sqlite_schema LIMIT 12'):
        if name == 'sqlite_sequence' and kind == 'table':
            continue
        if (kind != 'table' or name not in TABLES or not sql
                or not re.match(r'CREATE\s+TABLE\s+', sql, re.I)):
            raise ValueError('只支持 CSP 工具或工具组文件')
        tables.add(name)
    if not {'Node', 'Manager', 'Variant'} <= tables:
        raise ValueError('文件缺少 CSP 工具表')
    manager, = _rows(db, 'Manager', 1)
    if manager.get('ToolType', 0) != 0:
        raise ValueError('请选择绘制工具组')
    nodes, group = _ordered(list(_rows(db, 'Node', MAX_TOOLS + 1)), manager['RootUuid'])
    variants = {}
    for row in _rows(db, 'Variant', len(nodes) * 2):
        vid = row['VariantID']
        if vid in variants or vid <= 0:
            raise ValueError('工具参数编号无效或重复')
        variants[vid] = row
    material_sets = [{} for _ in nodes]
    if 'MaterialFile' in tables:
        for row in _rows(db, 'MaterialFile', MAX_ASSETS, group=group):
            index = row.pop('NodeIndexForMaterial', None) if group else 0
            if index is None or not 0 <= index < len(nodes):
                raise ValueError('工具组的素材索引不完整')
            materials = material_sets[index]
            path = row['OriginalPath']
            if (path in materials or (row.get('CatalogPath') and not CATALOG.fullmatch(row['CatalogPath']))
                    or (row.get('MaterialUuid') and not UUID_TEXT.fullmatch(row['MaterialUuid']))):
                raise ValueError('重复或无效的素材标识')
            materials[path] = (row, archive_thumbnail(row))
    result = Collection([], group)
    for node, materials in zip(nodes, material_sets):
        if (node.get('NodeInputOp'), node.get('NodeOutputOp')) not in DRAWING_OPS:
            result.skipped += 1
            continue
        node['NodeName'] = clean_name(node.get('NodeName'))
        current = variants[node['NodeVariantID']]
        initial = variants.get(node.get('NodeInitVariantID'), {})
        if not 0 < current.get('BrushSize', 0) <= 10000:
            raise ValueError('文件没有可绘制的笔刷参数')
        used = {}
        for v in (current, initial):
            for key, value in v.items():
                if key.endswith('Effector') and isinstance(value, bytes):
                    stroke.effector_parts(value)
            for ref in referenced(v):
                if ref[0] in materials:
                    used[ref[0]] = materials[ref[0]]
                elif 'paint' not in ref[0].lower():
                    raise ValueError('文件缺少笔尖或纹理素材，请从 CSP 重新导出')
        result.brushes.append(Source(node, current, initial, used, manager.get('Version', 145)))
    if not result.brushes:
        raise ValueError('请选择钢笔或画笔类子工具')
    return result


def read(data):
    collection = read_collection(data)
    if collection.group:
        raise ValueError('请使用单个 .sut 笔刷')
    return collection.brushes[0]


def read_collection(data):
    if (not isinstance(data, bytes) or not 512 <= len(data) <= MAX_FILE
            or not data.startswith(b'SQLite format 3\0') or data[18:20] != b'\1\1'):
        raise ValueError(f'请选择完整的 .sut 或 .sutg 文件，最大 {MAX_FILE // MIB} MiB')
    db = sqlite3.connect(':memory:')
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_FILE)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 65536)
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 640)
        db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        db.deserialize(data)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA cell_size_check=ON')
        steps = iter(range(2000))
        db.set_progress_handler(lambda: next(steps, None) is None, 1000)
        if db.execute('PRAGMA quick_check(1)').fetchone()[0] != 'ok':
            raise ValueError('笔刷文件完整性检查失败')
        return _read(db)
    except (sqlite3.Error, KeyError, TypeError, OSError, tarfile.TarError, SyntaxError,
            Image.DecompressionBombError, OverflowError) as exc:
        raise ValueError('无法读取该工具文件的结构或素材') from exc
    finally:
        db.close()


def _write_table(db, name, rows, *, group=False):
    columns = _columns(name, group)
    sql = ', '.join(f'{key} {affinity} DEFAULT NULL' for key, affinity in columns.items())
    db.execute(f'CREATE TABLE {name}(_PW_ID INTEGER PRIMARY KEY AUTOINCREMENT, {sql})')
    placeholders = ','.join('?' for _ in columns)
    db.executemany(f'INSERT INTO {name} ({",".join(columns)}) VALUES ({placeholders})',
                   ([row.get(field) for field in columns] for row in rows))


def _with_defaults(variant, vid):
    # Never hand CSP a partially initialized current parameter set.
    # Respect the previous generation when newer fields are missing.
    values = brush_defaults()
    values.update({key: val for key, val in variant.items() if val is not None})
    for new_key, old_key in (('BrushUseWaterColor2', 'BrushUseWaterColor'),
                             ('BrushPatternOrderType2', 'BrushPatternOrderType'),
                             ('DualBlendPatternByDarken2', 'DualBlendPatternByDarken')):
        if variant.get(new_key) is None and variant.get(old_key) is not None:
            values[new_key] = variant[old_key]
    return dict(values, VariantID=vid)


def _node(name, node, uid, vid, following):
    op = node.get('NodeInputOp')
    if (op, node.get('NodeOutputOp')) not in DRAWING_OPS:
        raise ValueError('仅支持绘制笔刷')
    return dict(NodeName=name, NodeUuid=uid, NodeShortCutKey=0, NodeLock=0,
               NodeInputOp=op, NodeOutputOp=op, NodeRangeOp=node.get('NodeRangeOp', 0),
               NodeIcon=node.get('NodeIcon', 112), NodeIconColor=node.get('NodeIconColor', 0),
               NodeHidden=0, NodeInstalledState=0, NodeInstalledVersion=0,
               NodeHideByGrade=0, NodeDefaultIdentifier=0, NodeMaterialIDExists=0,
               NodeMaterialContentID=0, NodeMaterialUuid='', NodeNextUuid=following,
               NodeFirstChildUuid=b'\0', NodeSelectedUuid=b'\0',
               NodeVariantID=vid, NodeInitVariantID=vid + 1, NodeCustomIcon=node.get('NodeCustomIcon'))


def write(name, node, current, initial, materials, version=145, *, snapshot=False):
    """Fresh exported identities. Local snapshots have a stable private identity for deduplication."""
    item = Source(dict(node, NodeName=clean_name(name)), current, initial, version=version)
    return _serialize([item], materials, False, snapshot)


def write_group(brushes, materials):
    if not 1 <= len(brushes) <= MAX_TOOLS:
        raise ValueError('每组最多 128 支笔刷')
    return _serialize(brushes, materials, True, False)


def sequence_fit(variant):
    """Offer a reversible shorter prefix. Do not truncate any data on export."""
    fit = {}
    for index, field in ((0, 'tipOrder'), (2, 'dualTipOrder')):
        blob = variant.get(stroke.cols[index])
        if not blob or len(blob) <= MAX_SEQUENCE_BYTES:
            continue
        size = 8
        for i, ref in enumerate(refs(blob)):
            size += len(encode_refs([ref])) - 8
            if size > MAX_SEQUENCE_BYTES:
                fit[field] = i
                break
    return fit


def sequence_warning(variant):
    for index, label in ((0, '主笔尖'), (2, '第二笔尖')):
        blob = variant.get(stroke.cols[index])
        if blob and len(blob) > MAX_SEQUENCE_BYTES:
            return f'{label}引用超过 64 KiB，请精简序列后再导出'
    return ''


def _export_material(row):
    # Old workshop files and imported SUTs may carry a doubled prefix.
    # Repair the selector without changing the reference or native layer.
    if row.get('InstallFolder') and row['OriginalPath'].lower().startswith(('.:install:', '.:install2:')):
        return dict(row, InstallFolder=0)
    return row


def _serialize(brushes, materials, group, snapshot):
    identities = [uuid.uuid4().bytes for _ in brushes]
    if snapshot:
        identities[0] = uuid.uuid5(uuid.NAMESPACE_URL, 'cspbrushmanager:local-snapshot').bytes
    uid = uuid.uuid4().bytes if group else identities[0]
    manager = dict(ToolType=0, Version=max(x.version for x in brushes), RootUuid=uid, CurrentNodeUuid=b'\0',
                   MaxVariantID=len(brushes) * 2, CommonVariantID=0, ObjectNodeUuid=b'\0',
                   SavedCount=1, PressureGraphInitialized=0, UsePressureFile=1)
    nodes, rows = [], []
    if group:
        root = {k: 0 for k, t in TABLES['Node'].items() if t == 'INTEGER'}
        root.update(NodeUuid=uid, NodeName='', NodeMaterialUuid='', NodeNextUuid=b'\0',
                    NodeFirstChildUuid=identities[0], NodeSelectedUuid=identities[0])
        nodes.append(root)
    for i, item in enumerate(brushes):
        if not snapshot:
            warning = sequence_warning(item.current) or sequence_warning(item.variant(True))
            if warning:
                raise ValueError(f'{item.name} · {warning}')
        vid = i * 2 + 1
        following = identities[i + 1] if i + 1 < len(brushes) else b'\0'
        nodes.append(_node(clean_name(item.name), item.node, identities[i], vid, following))
        rows.extend((_with_defaults(item.current, vid), _with_defaults(item.variant(True), vid + 1)))
    if sum(len(row['FileData']) for row in materials) > MAX_FILE - MIB:
        raise ValueError(f'笔刷素材总量超过 {MAX_FILE // MIB - 1} MiB')
    db = sqlite3.connect(':memory:')
    try:
        db.execute('PRAGMA page_size=4096')
        _write_table(db, 'Manager', [manager])
        _write_table(db, 'Node', nodes)
        _write_table(db, 'Variant', rows)
        if materials:
            rows = materials if snapshot else map(_export_material, materials)
            _write_table(db, 'MaterialFile', rows, group=group)
        db.commit()
        data = db.serialize()
    finally:
        db.close()
    # Read back through exactly the same bounded path as an external file.
    restored = read_collection(data)
    if (restored.group != group or len(restored.brushes) != len(brushes) or
            any(x.name != y.name or x.current.get('BrushSize') != y.current.get('BrushSize')
                for x, y in zip(brushes, restored.brushes))):
        raise ValueError('导出校验失败')
    return data
