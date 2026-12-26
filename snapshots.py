"""Read-only CSP profile snapshots. All outputs are private to the manager."""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import stat
import struct
import threading
import time
import zipfile
from contextlib import closing, contextmanager
from datetime import datetime

import layout
import safeio as io
import stroke

BASE = 'CELSYSUserData/CELSYS/'
PAINT = BASE + 'CLIPStudioPaintVer1_5_0/'
COMMON = BASE + 'CLIPStudioCommon/'
LOCAL = 'CELSYS/CLIPStudioPaint/1.5.0/'
TOOL = PAINT + 'Tool/EditImageTool.todb'
CATALOG = COMMON + 'MaterialDB/CatalogMaterial.cmdb'
MATERIAL = COMMON + 'Material/'
CACHE = LOCAL + 'CacheData/SubToolPreview.sqlite'
PREF = PAINT + 'Preference/Config.sqlite'
PREF_EXPORT = 'reference/brush-preferences.json'
DATABASES = (TOOL, PAINT + 'BrushPreset/BrushPreset.bfps', PAINT + 'MixPalette/MixPaletteTool.todb')
FOLDERS = ('Tool', 'BrushPreset', 'BrushSize', 'WorkSpace', 'Shortcut', 'ToolBar', 'QuickMenu',
           'ToolRotation', 'Digitizer', 'Wacom', 'JoyPad', 'TabMateBle')
EXTRAS = (PAINT + 'MixPalette/MixPaletteTool.todb', PAINT + 'MixPalette/default.pmx',
          CATALOG, COMMON + 'MaterialDB/MaterialFolderTag.mfta', PREF, CACHE,
          *(LOCAL + 'Placement/' + n for n in ('dock', 'placement.sqlite', 'shadefloatingdockwindows')))
FORMAT = 'CSPBrushManager/1'
NAME = re.compile(r'CSP-Brushes-\d{8}-\d{6}-\d{6}-[a-f0-9]{8}\.zip')
CHUNK = 1024 * 1024


class Cancelled(Exception):
    pass


def _closed():
    if io.running():
        raise ValueError('请先完全退出 CSP，再备份已保存的笔刷配置。')


def _plain(path, info, directory=False):
    if (getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise ValueError('不能备份链接或特殊文件　' + str(path))
    return info


def _check_path(path, *, folder=False, optional=False):
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('配置或备份目录必须是明确的绝对路径')
    for parent in reversed(path.parents):
        try:
            _plain(parent, parent.lstat(), True)
        except FileNotFoundError:
            if optional:
                return None
            raise
    try:
        return _plain(path, path.lstat(), folder)
    except FileNotFoundError:
        if not optional:
            raise


def _stamp(st):
    return st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _valid(name):
    if (not isinstance(name, str) or not name or any(ch in name for ch in '\\:\0')
            or any(p in ('', '.', '..') or p.endswith(('.', ' ')) for p in name.split('/'))):
        raise ValueError('备份中的相对路径无效')


def _database(data):
    if not data.startswith(b'SQLite format 3\0') or data[18:20] != b'\x01\x01':
        raise ValueError('数据库格式不支持，或 CSP 正在保存')
    db = sqlite3.connect(':memory:')
    try:
        db.deserialize(data)
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        if db.execute('PRAGMA integrity_check').fetchone() != ('ok',):
            raise ValueError('数据库完整性检查失败')
        return db
    except BaseException:
        db.close()
        raise


def _preferences(data):
    # Keep only brush-related tables. Do not include the rest of Config.sqlite.
    def value(v):
        return {'base64': base64.b64encode(v).decode('ascii')} if isinstance(v, bytes) else v
    result = {}
    with closing(_database(data)) as db:
        tables = {n for n, in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for name in ('Tool', 'Cursor', 'Tablet', 'Unit', 'Locus'):
            if name in tables:
                rows = db.execute(f'SELECT * FROM "{name}"')
                result[name] = dict(columns=[x[0] for x in rows.description],
                                    rows=[[value(v) for v in row] for row in rows])
    return io.encode(result)


def _sources(read):
    """Derive the required layer names from ALL variants, including initial/disabled ones."""
    data = read(TOOL)
    tree = layout.parse(data)
    with closing(_database(read(CATALOG))) as db:
        dirs = stroke.catalog(db)
    layers = set()
    variants = references = 0
    for name in DATABASES:
        blob = data if name == TOOL else read(name)
        if blob is None:
            continue
        with closing(_database(blob)) as db:
            for row in db.execute('SELECT ' + ','.join(stroke.cols) + ' FROM Variant'):
                variants += 1
                for field in row:
                    for ref in stroke.readrefs(field):
                        # resolve understands legacy PaintNNN, Install2 and catalog relocations.
                        tip = stroke.resolve(ref, Path(MATERIAL), dirs)
                        layer = tip.parent.parent / 'data' / ref[0].rsplit(':', 1)[-1]
                        layers.add(layer.as_posix())
                        references += 1
    counts = dict(brushes=sum(n['kind'] == 'brush' for n in tree['nodes']),
                  groups=sum(n['kind'] == 'group' for n in tree['nodes']),
                  variants=variants, references=references, layers=len(layers))
    return layers, counts


def _roots(layers):
    return {MATERIAL + '/'.join(name[len(MATERIAL):].split('/')[:3]) for name in layers}


def _inventory(root, roots, tick):
    """Never recurse outside the explicit configuration and referenced material directories."""
    files = {}
    def add(name, info):
        _valid(name)
        if name.lower().endswith(('-journal', '-wal', '-shm')):
            raise ValueError('数据库有未完成的写入，请退出 CSP 和 CLIP STUDIO 后重试')
        files[name] = _stamp(info)

    def visit(name):
        tick()
        path = root / name
        with os.scandir(path) as entries:
            for entry in entries:
                child = name + '/' + entry.name
                info = entry.stat(follow_symlinks=False)
                isdir = stat.S_ISDIR(info.st_mode)
                _plain(child, info, isdir)
                if isdir:
                    visit(child)
                else:
                    add(child, info)

    checked = set()
    def exists(name, folder):
        path = root / name
        try:
            for parent in reversed(path.relative_to(root).parents):
                if parent not in checked:
                    _plain(root / parent, (root / parent).lstat(), True)
                    checked.add(parent)
            return _plain(path, path.lstat(), folder)
        except FileNotFoundError:
            return None

    _check_path(root, folder=True)
    for name in [*(PAINT + f for f in FOLDERS), *sorted(roots)]:
        if exists(name, True):
            visit(name)
    for name in EXTRAS:
        info = exists(name, False)
        if info:
            io.guard(root / name)
            add(name, info)
    if TOOL not in files or CATALOG not in files:
        raise ValueError('缺少笔刷工具库或素材索引，无法确认备份范围')
    return files


def _read(file, consume, tick):
    digest = hashlib.sha256()
    while chunk := file.read(CHUNK):
        tick()
        consume(chunk)
        digest.update(chunk)
    return digest.hexdigest()


def _summary(path, meta):
    return dict(name=path.name, path=str(path), size=path.stat().st_size,
                brushes=meta['brushes'], materials=meta['materials'], files=len(meta['files']),
                missing=len(meta['missing']))


def _validate(archive, tick, progress, expected=None):
    """Check ZIP CRC and SHA-256, then independently derive dependencies from the archived databases."""
    infos = archive.infolist()
    if (not infos or infos[-1].filename != 'manifest.json' or infos[-1].file_size > 128 * 1024**2
            or len(infos) > 500000):
        raise ValueError('备份清单无效或过大')
    raw = archive.read(infos[-1])
    if expected is not None and raw != expected:
        raise ValueError('备份清单与源文件不符')
    meta = json.loads(raw)
    records = meta['files']
    if meta['format'] != FORMAT or len(records) != len(infos) - 1:
        raise ValueError('备份版本或文件数量不符')
    seen = {}
    for i, (info, record) in enumerate(zip(infos[:-1], records)):
        tick()
        name, size, checksum = record
        _valid(name)
        if (info.filename != name or info.file_size != size or name.casefold() in seen
                or name == 'manifest.json' or info.is_dir()):
            raise ValueError('备份文件名或大小不符')
        with archive.open(info) as source:
            if _read(source, lambda _: None, tick) != checksum:
                raise ValueError('文件校验失败　' + name)
        seen[name.casefold()] = size
        progress((i + 1) / len(records))
    def read(name):
        if name.casefold() not in seen:
            if name in (TOOL, CATALOG):
                raise ValueError('备份缺少工具库或素材索引')
            return None
        if seen[name.casefold()] > 512 * 1024**2:
            raise ValueError('工具库或索引超出校验范围')
        return archive.read(name)
    layers, counts = _sources(read)
    missing = sorted(n for n in layers if not seen.get(n.casefold()))
    counts['materials'] = len(_roots(layers - set(missing)))
    if meta['missing'] != missing or any(meta[k] != v for k, v in counts.items()):
        raise ValueError('备份的笔刷或素材统计与清单不符')
    return meta


def _space(folder, sizes):
    total = sum(s[0] for s in sizes.values())
    # Allow for incompressible files, ZIP central directory, manifest and a safety margin.
    if shutil.disk_usage(folder).free < total + total // 50 + len(sizes) * 1600 + 16 * 1024**2:
        raise ValueError('备份磁盘可用空间不足，请先腾出空间')


@contextmanager
def _destination(folder, files):
    """Remove only empty directories created by this attempt, never earlier backups."""
    _check_path(folder, folder=True, optional=True)
    created = []
    try:
        for path in (folder.parent, folder):
            if not path.exists():
                path.mkdir()
                created.append(path)
            _check_path(path, folder=True)
        _space(folder, files)
        fd, temp = io.new_temp(folder)
        try:
            yield fd, temp
        finally:
            temp.unlink(missing_ok=True)
    finally:
        for path in reversed(created):
            try:
                path.rmdir()
            except OSError:
                pass  # Nonempty after a success, or in use by another command.


def create(root, folder, tick, progress):
    _closed()
    progress('读取工具库和素材索引', 1)
    config = _inventory(root, set(), tick)
    blobs = {n: io.read_stable(root / n) for n in (*DATABASES, CATALOG, PREF) if n in config}
    layers, counts = _sources(blobs.get)
    roots = _roots(layers)
    progress('清点笔尖和纹理', 4)
    files = _inventory(root, roots, tick)
    if {n: st for n, st in files.items() if not n.startswith(MATERIAL)} != config:
        raise ValueError('笔刷配置发生变化，请重试')
    byname = {n.casefold(): st[0] for n, st in files.items()}
    if len(byname) != len(files):
        raise ValueError('文件名大小写冲突')
    missing = sorted(n for n in layers if not byname.get(n.casefold()))
    counts['materials'] = len(_roots(layers - set(missing)))
    _closed()
    tick()
    if folder.is_relative_to(root / 'CELSYSUserData') or folder.is_relative_to(root / 'CELSYS'):
        raise ValueError('请将管理器放在 CSP 数据目录之外')
    name = f'CSP-Brushes-{io.stamp_name()}-{secrets.token_hex(4)}.zip'
    output = folder / name
    with _destination(folder, files) as (fd, temp):
        records = []
        with os.fdopen(fd, 'w+b') as stream:
            with zipfile.ZipFile(stream, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
                for i, (name, stamp) in enumerate(sorted(files.items())):
                    tick()
                    path = root / name
                    if _stamp(_plain(path, path.lstat())) != stamp:
                        raise ValueError('源文件发生变化，请重试')
                    if name == PREF:
                        data = _preferences(blobs[name])
                        archive.writestr(PREF_EXPORT, data)
                        records.append((PREF_EXPORT, len(data), io.sha(data)))
                    else:
                        with path.open('rb') as src, archive.open(name, 'w', force_zip64=stamp[0] >= 2_000_000_000) as dest:
                            digest = _read(src, dest.write, tick)
                        if name in blobs and digest != io.sha(blobs[name]):
                            raise ValueError('源数据库发生变化，请重试')
                        records.append((name, stamp[0], digest))
                    progress('打包笔刷配置和素材', 8 + 52 * (i + 1) / len(files))
                manifest = io.encode(dict(format=FORMAT, created=datetime.now().astimezone().isoformat(),
                                          files=records, missing=missing, **counts))
                archive.writestr('manifest.json', manifest)
            stream.flush()
            os.fsync(stream.fileno())
            with zipfile.ZipFile(stream) as archive:
                meta = _validate(archive, tick, lambda n: progress('逐项校验备份', 60 + 34*n), manifest)
        progress('复核源文件', 95)
        if files != _inventory(root, roots, tick) or any(
                io.read_stable(root / n) != data for n, data in blobs.items()):
            raise ValueError('备份期间源文件发生变化，请重试')
        _closed()
        tick()
        # On Windows rename never replaces an existing destination, even in a race.
        if os.path.lexists(output):
            raise FileExistsError('备份文件已存在')
        temp.rename(output)
        return _summary(output, meta)


def verify(path, tick, progress):
    before = _check_path(path)
    with zipfile.ZipFile(path) as archive:
        meta = _validate(archive, tick, lambda n: progress('逐项校验备份', n*98))
    tick()
    if _stamp(before) != _stamp(_check_path(path)):
        raise ValueError('校验期间备份文件已改变')
    return _summary(path, meta)


class Manager:
    """The API accepts no user-supplied paths. The library lock serializes command dispatch."""
    def __init__(self, db, home, catalog, cache):
        self.db, self.folder = db, home / 'snapshots'
        self.catalog, self.cache = catalog, cache
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.job = self.worker = None
        self.plan = None
        self.closing = False

    def _profile(self):
        if len(self.db.parents) < len(Path(TOOL).parts):
            raise ValueError('请从完整 CSP 配置目录备份')
        root = self.db.parents[len(Path(TOOL).parts) - 1]
        if (root / TOOL, root / CATALOG, root / CACHE) != (self.db, self.catalog, self.cache):
            raise ValueError('工具库和素材索引必须来自同一个 CSP 配置目录')
        return root

    def _history(self):
        if not _check_path(self.folder, folder=True, optional=True):
            return []
        return sorted((dict(name=p.name, size=_check_path(p).st_size)
                       for p in self.folder.iterdir() if NAME.fullmatch(p.name)),
                      key=lambda item:item['name'], reverse=True)

    def restoring(self):
        with self.lock:
            return bool(self.job and self.job['state']=='busy' and self.job['action']=='restore')

    def busy(self):
        with self.lock:
            return bool(self.job and self.job['state'] == 'busy')

    def command(self, body):
        cmd = body['cmd']
        running = io.running()
        with self.lock:
            history = self._history()
            last = history[0] if history else None
            if self.closing:
                raise ValueError('管理器正在退出')
            active = self.job and self.job['state'] == 'busy'
            if cmd in ('snapshot_start', 'snapshot_verify', 'snapshot_plan', 'snapshot_restore'):
                if active:
                    raise ValueError('已有备份或校验任务正在进行')
                if cmd == 'snapshot_start':
                    if body.get('confirm') != cmd:
                        raise ValueError('请先确认备份')
                    if running:
                        raise ValueError('请先完全退出 CSP，再备份已保存的笔刷配置。')
                    action, source = 'create', self._profile()
                else:
                    name = body.get('name')
                    if not any(row['name']==name for row in history):
                        raise ValueError('所选备份已变化，请重新查看')
                    action, source = cmd[9:], self.folder/name
                    if action in ('plan','restore'):
                        self._profile()
                        if running:
                            raise ValueError('恢复之前请先退出 CSP')
                    if action=='restore':
                        plan,self.plan = self.plan,None
                        if (not plan or body.get('confirm') != cmd or plan['path'] != source
                                or plan['result']['token'] != body.get('token')):
                            raise ValueError('请重新检查备份并确认本次恢复')
                        source = plan
                self.plan = None
                self.stop.clear()
                self.job = dict(id=secrets.token_hex(12), action=action, state='busy',
                                phase='正在准备', percent=0, error='', result=None, cancellable=True)
                self.worker = threading.Thread(target=self._run, args=(action, source), daemon=False)
                try:
                    self.worker.start()
                except RuntimeError:
                    self.job = self.worker = None
                    raise
            elif cmd == 'snapshot_cancel':
                if active and self.job['cancellable'] and body.get('job') == self.job['id']:
                    self.stop.set()
                    self.job.update(phase='正在取消')
            elif cmd == 'snapshot_folder':
                if not last:
                    raise ValueError('还没有备份')
                os.startfile(str(self.folder), 'explore')
            elif cmd != 'snapshot_status':
                raise ValueError('未知备份操作')
            return dict(folder=str(self.folder), running=running, latest=last, history=history,
                        job=self.job.copy() if self.job else None)

    def _run(self, action, source):
        next_check = 0
        def tick():
            nonlocal next_check
            if self.stop.is_set():
                raise Cancelled
            if action != 'verify' and time.monotonic() >= next_check:
                if action in ('plan','restore'):
                    restore._closed()
                else:
                    _closed()
                next_check = time.monotonic() + 1

        def progress(phase, percent):
            with self.lock:
                if not self.stop.is_set():
                    self.job.update(phase=phase, percent=int(percent))
        def begin():
            with self.lock:
                if self.stop.is_set() or self.closing:
                    raise Cancelled
                self.job.update(cancellable=False, phase='正在恢复，请保持 CSP 关闭')

        saved_plan = None
        try:
            import snapshot_restore as restore
            if action == 'create':
                result = create(source, self.folder, tick, progress)
            elif action == 'plan':
                saved_plan = restore.prepare(self._profile(), self.folder.parent, source, tick, progress)
                result = dict(saved_plan['result'])
            elif action == 'restore':
                result = restore.apply(self._profile(), self.folder.parent, source, tick, progress, begin)
            else:
                result = verify(source, tick, progress)
            final = dict(state='done', phase='已恢复' if action=='restore' else '已校验', percent=100, result=result)
        except Cancelled:
            final = dict(state='cancelled', phase='已取消')
        except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile, struct.error) as exc:
            final = dict(state='error', phase='未完成', error=str(exc) or '文件格式异常，请检查源数据')
        except Exception:
            final = dict(state='error', phase='未完成', error='无法读取笔刷配置或备份包，请检查文件是否完整')
        with self.lock:
            self.plan = saved_plan
            self.job.update(final)

    def shutdown(self):
        with self.lock:
            self.closing = True
            if not self.job or self.job['cancellable']:
                self.stop.set()
            worker = self.worker
        if worker:
            worker.join()
