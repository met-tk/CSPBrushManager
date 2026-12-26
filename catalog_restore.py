"""Merge only indexed brush-material directories. Never open a profile database on disk."""
from contextlib import closing
import hashlib
import re
import sqlite3

import snapshots


# SHA-256 of the ordered sqlite_master (type, name, sql) tuples from CSP 5.1.0.
# Includes sqlite_sequence. Unknown tables, triggers, SQL, indices and views fail closed.
_SCHEMA = '22a7ea6daae6e04d5b69a228f3d04cd9836b91a9f841f700f9f2b12f27bd4a79'
_INITIALIZED = '68bb4dd792c07e47966c41578dfc5dd3c95c821674167ee856003ebbc38d66c8'
_WITH_FREQUENCY = 'ba2e7884d5a58af8bcc6a6d1adeaae439d6c5b6bbf1789c541fcd70efe7785d0'
_FIRST_RUN = 'c6e834a8f05f8b61707df0e80bec37a9b26603380dfd570d980d89bc0a23cd17'
_TAGS = ('Tag', 'SystemTag', 'FolderTag')
_PATH = re.compile(r'\.:(?:(?:Install2?:Paint[0-9]+)|(?:[0-9]{2}:[0-9]{2})):[a-f0-9-]{36}', re.I)


def _schema(db, *, destination=False):
    rows = db.execute('SELECT type,name,sql FROM sqlite_master ORDER BY type,name').fetchall()
    fingerprint = hashlib.sha256(repr(rows).encode()).hexdigest()
    # PAINT 5.1 may initialize an otherwise empty database with only FolderTag.
    # Never treat a populated or unknown two-table schema as a blank catalog.
    if destination and fingerprint == _FIRST_RUN:
        if db.execute('SELECT 1 FROM FolderTag LIMIT 1').fetchone():
            raise ValueError('初始素材索引已有文件夹标签，无法安全重建')
        return None
    if fingerprint not in (_SCHEMA, _WITH_FREQUENCY, _INITIALIZED):
        raise ValueError('无法安全合并此版本的素材索引，请保留当前配置')
    return rows


def _check(db):
    for table in ('MaterialInterpret', 'CatalogMetaData'):
        if db.execute(f'SELECT 1 FROM {table} WHERE _PW_ID IS NOT ModifierID LIMIT 1').fetchone():
            raise ValueError('素材说明表的索引关系不匹配')
        if db.execute(f'SELECT 1 FROM MaterialModifier m LEFT JOIN {table} t '
                      'ON t.ModifierID=m._PW_ID WHERE t._PW_ID IS NULL LIMIT 1').fetchone():
            raise ValueError('素材说明或元数据缺少记录')
        if db.execute(f'SELECT 1 FROM {table} t LEFT JOIN MaterialModifier m '
                      'ON t.ModifierID=m._PW_ID WHERE m._PW_ID IS NULL LIMIT 1').fetchone():
            raise ValueError('素材说明中存在失效记录')
    for tag in _TAGS:
        if db.execute(f'SELECT 1 FROM Table{tag}ElementMap e '
                      f'LEFT JOIN {tag} t ON t._PW_ID=e.TagId '
                      'LEFT JOIN MaterialModifier m ON m._PW_ID=e.ElementId '
                      'WHERE t._PW_ID IS NULL OR m._PW_ID IS NULL LIMIT 1').fetchone():
            raise ValueError('素材标签关联不完整')


def _materials(db, paths):
    result = {}
    rows = db.execute('SELECT * FROM MaterialModifier ORDER BY _PW_ID')
    cols = [c[0] for c in rows.description]
    for row in rows:
        path, uid, material = row[cols.index('Path')], row[3], row[6]
        if path not in paths:
            continue
        if (row[cols.index('PathType')] != 0 or uid != path.rsplit(':', 1)[1] or not isinstance(material, str)
                or (material and not re.fullmatch('[a-fA-F0-9-]{36}', material)) or (path, material) in result):
            raise ValueError('素材编号或目录存在冲突，无法合并索引')
        result[path, material] = row
    return result


def _insert(db, table, row):
    db.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in row)})", row)


def _append(src, dest, selected, fresh):
    # ModifierID, MaterialInterpret._PW_ID and CatalogMetaData._PW_ID use one shared ID.
    ids = {}
    def align(table):
        # Fresh Paint 5.1 and upgraded libraries have different physical column orders.
        origin = [r[1] for r in src.execute('PRAGMA table_info('+table+')')]
        target = [r[1] for r in dest.execute('PRAGMA table_info('+table+')')]
        if (set(origin)^set(target))-{'Frequency'}:
            raise ValueError('素材表字段无法对齐')
        indexes = [origin.index(n) if n in origin else None for n in target]
        return lambda row: tuple(None if i is None else row[i] for i in indexes)
    modifier = align('MaterialModifier')
    for row in selected:
        row = modifier(row)
        new = row[0] if fresh else None
        _insert(dest, 'MaterialModifier', (new, *row[1:]))
        ids[row[0]] = dest.execute('SELECT last_insert_rowid()').fetchone()[0]
    for table in ('MaterialInterpret', 'CatalogMetaData'):
        convert = align(table)
        for row in src.execute(f'SELECT * FROM {table}'):
            if row[1] in ids:
                row = convert(row)
                new = ids[row[1]]
                _insert(dest, table, (new, new, *row[2:]))
    for tag in _TAGS:
        existing = {}
        for key, title in dest.execute(f'SELECT _PW_ID,Title FROM {tag}'):
            if title in existing:
                raise ValueError('目标素材标签存在同名冲突')
            existing[title] = key
        tags = {r[0]:r for r in src.execute(f'SELECT * FROM {tag}')}
        for key, tid, mid in src.execute(f'SELECT * FROM Table{tag}ElementMap ORDER BY _PW_ID'):
            if mid not in ids:
                continue
            tagrow = tags[tid]
            title = tagrow[1]
            if title not in existing:
                _insert(dest, tag, (tid if fresh else None, *tagrow[1:]))
                existing[title] = dest.execute('SELECT last_insert_rowid()').fetchone()[0]
            _insert(dest, f'Table{tag}ElementMap', (key if fresh else None, existing[title], ids[mid]))


def merge(saved: bytes, current: bytes | None, roots: set[str]) -> bytes:
    """Return an in-memory candidate. Caller must re-resolve all archived layer paths before use."""
    paths = {'.:' + root.removeprefix(snapshots.MATERIAL).replace('/', ':') for root in roots}
    if (len(paths) != len(roots) or any(not root.startswith(snapshots.MATERIAL) for root in roots)
            or not all(_PATH.fullmatch(p) for p in paths)):
        raise ValueError('备份包含无法识别的素材目录')
    try:
        with closing(snapshots._database(saved)) as src:
            schema = _schema(src)
            _check(src)
            wanted = _materials(src, paths)
            if current == saved:
                return current
            fresh = current is None
            with closing(sqlite3.connect(':memory:') if fresh else snapshots._database(current)) as existing:
                if not fresh and _schema(existing, destination=True) is None:
                    return merge(saved, None, roots)
                dest = existing
                if fresh:
                    dest.execute('PRAGMA temp_store=MEMORY')
                    dest.execute('PRAGMA trusted_schema=OFF')
                    for _, name, ddl in schema:
                        if name != 'sqlite_sequence':
                            dest.execute(ddl)
                else:
                    _check(dest)
                found = _materials(dest, paths)
                missing = {key:row for key,row in wanted.items() if key not in found}
                if not missing and not fresh:
                    return current
                dest.execute('PRAGMA query_only=OFF')
                with dest:
                    # Redirect a matching built-in identity upgraded from Install to Install2.
                    # Keep its tags and existing files. A second row would be ambiguous.
                    for (path,material), row in list(missing.items()):
                        if not path.startswith('.:Install2:') or not material:
                            continue
                        old = path.replace('.:Install2:', '.:Install:', 1)
                        if old in paths:
                            continue
                        changed = dest.execute(
                            'UPDATE MaterialModifier SET Path=? WHERE Path=? AND CatalogUuid=? '
                            'AND MaterialUuid=? AND PathType=0 AND CatalogUserId=0 AND MaterialUserId=0',
                            (path,old,row[3],material)).rowcount
                        if changed > 1:
                            raise ValueError('内置素材存在重复记录')
                        if changed:
                            del missing[path,material]
                    _append(src, dest, missing.values(), fresh)
                _check(dest)
                if dest.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                    raise ValueError('合并后的素材索引校验失败')
                if not wanted.keys() <= _materials(dest, paths).keys():
                    raise ValueError('备份的素材索引记录未完整合并')
                return dest.serialize()
    except sqlite3.Error as exc:
        raise ValueError('素材索引无法读取或合并，请检查备份和当前素材库') from exc
