"""Verified, offline restore of portable brush snapshots. Never extract a ZIP directly."""
from __future__ import annotations

import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import time
import zipfile

import catalog_restore
import layout
import safeio as io
import snapshots as s

# Only the reviewed configuration names and CSP material payloads may reach the profile.
_CONFIG = set(s.EXTRAS) - {s.PREF}
_CONFIG.update(s.PAINT + n for n in (
    'Tool/AdjustPressure.prgr', 'Tool/default.tgm', 'Tool/EditImageTool.todb',
    'Tool/EditImageToolDownloadTool.dtdb', 'BrushPreset/BrushPreset.bfps', 'BrushSize/default.bsm',
    'Digitizer/digitizersettings', 'JoyPad/JoyPadSettings', 'JoyPad/WTabMateSettings',
    'QuickMenu/default.qmm', 'Shortcut/default.khc', 'Shortcut/DefaultToolModifyKey.tomd',
    'Shortcut/dialogstate', 'TabMateBle/TabMateBleSettings', 'ToolBar/default.sal',
    'ToolBar/default.tlbr', 'ToolBar/quickaccess.tlbr', 'ToolRotation/ToolRotationSettings',
    'Wacom/wacom'))
_WORKSPACE = re.compile(re.escape(s.PAINT) + r'WorkSpace/(?:Modified/)?(?:workspace_[0-9]+\.spws|workspacelist\.txt|workspacelistinfo\.spwi)')
_MATERIAL = re.compile(r'(?:[0-9a-fA-F-]{36}/)?(?:catalog\.xml|catalog\.zip|info\.xml|info\.zip|'
                       r'xxx\.dat|asxx\.dat|created\.dat|catalogMaterial\.cac|catalog\.cac|'
                       r'cloudSyncAlready|cloud\.xml|files\.xml|cloudUpdate2\.txt|cloudUploadNotCompletedError|'
                       r'icedata/layerData\.xml|description/description\.tar|thumbnail/thumbnail\.png|'
                       r'data/material(?:_[0-9]+)?\.layer)')
_TAGS = s.COMMON + 'MaterialDB/MaterialFolderTag.mfta'
_FIELDS = {
    'Tool': 'UseToolShift ToolShiftTime OptionStartDragDistance OptionAutoScroll OptionSizeChange OptionShowBrushSize OptionReducePressureByFinger OptionCreatePreviewOfRuler OptionTemporaryLineType OptionVectorHandleSize OptionDecideByDoubleClick OptionViewToolFastModeIfDragging OptionTransparentToWhite OptionUseHovering StrokePredictionEnabled ConditionToShowStrokePrediction',
    'Tablet': 'SetContextKindNextBoot ContextKind UseMouseMode UseAccurateWMPointer IsEffective OutputAreaMode OutputMonitorIndex InputAreaMode TabletEventLevel TabletReduceEventELevel',
    'Unit': 'GlobalLengthUnit TextUnit',
    'Cursor': 'ReverseCursor TypeBrush TypePen TypeEraser TypeShape TypeFill TypeView TypeModify TypeDeXBrush TypeDeXPen TypeDeXEraser TypeDeXShape TypeDeXFill TypeDeXView TypeDeXModify ForceVisibleOnPenTablet BrushSmall ShapeDynamicUpdate CursorPredictionEnabled',
    'Locus': 'LocusTargetLayer LocusColor LocusOpacity LocusDrawFrame LocusTargetFrame LocusUseDifferentColor LocusFirstFrameColor LocusLastFrameColor LocusDrawLine LocusRootPoint CameraFrameColor CameraFrameOpacity AllLayerFrameColor AllLayerFrameOpacity'
}


def _preferences(old, raw):
    if not old:
        raise ValueError('请先启动并正常退出一次 CSP，以初始化偏好设置')
    saved = json.loads(raw)
    if json.loads(s._preferences(old)) == saved:
        return old
    if not saved or not set(saved) <= set(_FIELDS):
        raise ValueError('偏好设置格式不受支持')
    with closing(s._database(old)) as db:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger'").fetchone():
            raise ValueError('偏好设置包含未知触发器')
        db.execute('PRAGMA query_only=OFF')
        with db:
            for name, table in saved.items():
                columns = table['columns']
                allowed = ['_PW_ID', *_FIELDS[name].split()]
                present = [r[1] for r in db.execute(f'PRAGMA table_info("{name}")')]
                if (not present or not set(present) <= set(columns) or not set(columns) <= set(allowed)
                        or len(set(columns)) != len(columns) or columns[0] != '_PW_ID'
                        or len(table['rows']) > 1):
                    raise ValueError('偏好设置版本不同，无法安全合并 ' + name)
                # CSP creates columns lazily. Add only known fields from the reviewed 5.1 schema.
                for column in columns:
                    if column not in present:
                        kind = 'BLOB' if column.endswith('Color') and column != 'LocusUseDifferentColor' else 'INTEGER'
                        db.execute(f'ALTER TABLE "{name}" ADD COLUMN "{column}" {kind} DEFAULT NULL')
                db.execute(f'DELETE FROM "{name}"')
                for row in table['rows']:
                    values = [base64.b64decode(v['base64'], validate=True) if isinstance(v, dict) else v for v in row]
                    if len(values) != len(columns) or not all(v is None or type(v) in (bytes, int) for v in values):
                        raise ValueError('偏好值不受支持')
                    db.execute(f'INSERT INTO "{name}" ({",".join(columns)}) VALUES ({",".join("?" for _ in values)})', values)
        result = db.serialize()
    actual = json.loads(s._preferences(result))
    for name, table in saved.items():
        after = actual[name]
        if ([dict(zip(table['columns'], r)) for r in table['rows']] !=
                [dict(zip(after['columns'], r)) for r in after['rows']]):
            raise ValueError('偏好值复核失败')
    return result


def _closed():
    s._closed()
    if io._snapshot_pids(lambda n: n.casefold() in ('clipstudio.exe','clipstudioservice.exe',
                                                   'clipstudiomodeler.exe','clipstudioaction.exe')):
        raise ValueError('请完全退出 CLIP STUDIO 和素材管理程序，避免同步期间恢复')


def _gate(root, home):
    _closed()
    if os.name != 'nt' or home.is_relative_to(root / 'CELSYSUserData') or home.is_relative_to(root / 'CELSYS'):
        raise ValueError('管理器必须位于 CSP 配置目录外')
    s._check_path(root, folder=True)
    s._check_path(home, folder=True)
    if (home/'restore-pending.json').exists():
        raise ValueError('检测到未完成的恢复。请先检查 data/restore-pending.json 中的保护副本，暂勿启动 CSP')
    draft = home/'draft.json'
    if s._check_path(draft, optional=True):
        saved = json.loads(io.read_stable(draft))
        if saved.get('steps') or saved.get('redo'):
            raise ValueError('恢复前请先处理草稿与重做记录')
    db = root/s.TOOL
    if s._check_path(db, optional=True):
        io.require_write_access(db)
    else:
        parent = db.parent
        while not parent.exists():
            parent = parent.parent
        io._query_add_file(parent)


def _scope(name, roots):
    s._valid(name)
    if name == s.PREF_EXPORT or name in _CONFIG or _WORKSPACE.fullmatch(name):
        return
    if name.startswith(s.MATERIAL):
        parts = name[len(s.MATERIAL):].split('/')
        if s.MATERIAL + '/'.join(parts[:3]) in roots and _MATERIAL.fullmatch('/'.join(parts[3:])):
            return
    raise ValueError('备份含未识别的配置或素材路径，已停止恢复　' + name[:160])


def _digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _factory(targets):
    """A detached Paint can purge Install/* even after a byte-perfect restore."""
    prefix = s.MATERIAL+'Install/'
    required = [(n[len(prefix):],h) for n,h in targets.items()
                if n.startswith(prefix) and n.lower().endswith('.layer')]
    if not required:
        return
    common = Path(os.environ['ProgramData'])/'CELSYS/CLIPStudio/Common'
    marker = common.parent/'InstallPath/common.txt'
    message = '无法确认 CSP 随附的内置素材。请先修复或初始化同版本 CSP，再恢复备份。'
    try:
        s._check_path(marker)
        setting = marker.read_text(encoding='utf-8-sig').strip()
        if setting.casefold() != ('"CommonPath"="'+str(common)+'\\";').casefold():
            raise ValueError(message)
        directory = common/'Material/Install'
        s._check_path(directory/'CatalogMaterial.cmdb')
        for name, expected in required:
            file = directory/name
            s._check_path(file)
            if _digest(file) != expected:
                raise ValueError('内置素材版本与备份不同，已停止恢复　'+name)
    except (OSError, UnicodeError) as exc:
        raise ValueError(message) from exc


def _existing(root, name, checked):
    path = root/name
    parent = path.parent
    if parent not in checked:
        todo = []
        while parent != root and parent not in checked:
            todo.append(parent)
            parent = parent.parent
        for folder in reversed(todo):
            try:
                s._plain(folder, folder.lstat(), True)
            except FileNotFoundError:
                return None
            checked.add(folder)
    if not name.startswith(s.MATERIAL):
        if any(os.path.lexists(str(path)+x) for x in ('-wal','-journal','-shm')):
            raise ValueError('存在未完成的数据库写入，已停止恢复')
    try:
        st = s._plain(path, path.lstat())
    except FileNotFoundError:
        return None
    if st.st_nlink != 1:
        raise ValueError('目标文件有多个硬链接，已停止恢复')
    return st


def _current(root, targets, tick, progress):
    checked = {root}
    current = {}
    for i, name in enumerate(targets):
        tick()
        info = _existing(root, name, checked)
        current[name] = _digest(root/name) if info else None
        if i % 128 == 0:
            progress(i / max(1,len(targets)))
    return current


def _archive(z, tick, progress):
    items = z.infolist()
    if (not items or len(items) > 500000 or sum(i.file_size for i in items) > 128*1024**3
            or any(i.file_size > 4*1024**3 or i.flag_bits & 1 or
                   stat.S_ISLNK(i.external_attr >> 16) or i.filename != i.orig_filename for i in items)):
        raise ValueError('不支持的备份大小或文件类型')
    for info in items:
        if not info.filename.startswith(s.MATERIAL) and info.file_size > 512*1024**2:
            raise ValueError('配置文件过大')
    meta = s._validate(z, tick, progress)
    if meta['missing']:
        raise ValueError('备份缺少原始素材，已禁止恢复')
    names = {f for f,_,_ in meta['files']}
    saved = {n:z.read(n) for n in (*s.DATABASES, s.CATALOG, s.PREF_EXPORT) if n in names}
    if layout.parse(saved[s.TOOL])['version'] != 145:
        raise ValueError('只支持已验证的 145 版工具库')
    layers, _ = s._sources(saved.get)
    roots = s._roots(layers)
    for name in names:
        _scope(name, roots)
    return meta, saved, layers, roots


def prepare(root, home, path, tick, progress):
    _gate(root, home)
    s._check_path(path)
    stamp = io.stamp(path)
    progress('校验备份和原始图层', 1)
    with zipfile.ZipFile(path) as z:
        meta, saved, layers, roots = _archive(z, tick, lambda p:progress('校验备份和原始图层', 1+44*p))
        identity = io.sha(z.read('manifest.json'))
    # Index paths from the snapshot are authoritative for the referenced brush materials only.
    targets = {(s.PREF if n == s.PREF_EXPORT else n): sha for n,_,sha in meta['files']}
    _factory(targets)
    tick()
    progress('对比现有配置和素材', 46)
    before = _current(root, targets, tick, lambda p:progress('对比现有配置和素材',46+46*p))
    def existing(name):
        if not before.get(name):
            return None
        data = io.read_stable(root/name)
        if io.sha(data) != before[name]:
            raise ValueError('检查期间配置发生变化')
        return data
    current = existing(s.TOOL)
    warning = []
    if current:
        try:
            version = layout.parse(current)['version']
        except (ValueError, KeyError, IndexError):
            version = None
        if version is None:
            warning.append('现有工具库无法正常解析，恢复前会单独保留原文件。')
        elif version != 145:
            raise ValueError('当前工具库与备份版本不兼容')
    progress('核对素材映射及偏好设置', 94)
    special = {s.CATALOG:catalog_restore.merge(saved[s.CATALOG], existing(s.CATALOG), roots)}
    if s._sources({**saved, **special}.get)[0] != layers:
        raise ValueError('现有素材路径与备份冲突，已停止恢复')
    if s.PREF_EXPORT in saved:
        special[s.PREF] = _preferences(existing(s.PREF), saved[s.PREF_EXPORT])
    if before.get(_TAGS):
        # The global folder tree belongs to the current profile, not just its brushes.
        targets[_TAGS] = before[_TAGS]
    for name, data in special.items():
        targets[name] = io.sha(data)
    changes = [n for n,h in targets.items() if h != before[n]]
    changes.sort(key=lambda n: (n == s.TOOL, n == s.CATALOG, n))
    add = sum(before[n] is None for n in changes)
    amounts = dict(change=len(changes)-add, add=add, unchanged=len(targets)-len(changes))
    if any(n.startswith(s.MATERIAL) and before[n] for n in changes):
        warning.append('同路径素材的内容会更新，其他引用它们的工具也会受影响。')
    if any(n.startswith(s.PAINT+'WorkSpace/') or n == s.PREF for n in changes):
        warning.append('包含工作区、快捷键或笔输入设置。')
    if stamp != io.stamp(path):
        raise ValueError('校验期间备份已变化')
    _gate(root, home)
    result = dict(**s._summary(path, meta), **amounts, token=secrets.token_hex(24), warning=''.join(warning))
    return dict(path=path, identity=identity, stamp=stamp, result=result, before=before,
                targets=targets, changes=changes, special=special, expires=time.monotonic()+900)


def _unpack(plan, stage, tick, progress):
    path = plan['path']
    s._check_path(path)
    if io.stamp(path) != plan['stamp']:
        raise ValueError('备份已变化，请重新检查')
    changes = plan['changes']
    with zipfile.ZipFile(path) as z:
        if io.sha(z.read('manifest.json')) != plan['identity']:
            raise ValueError('备份校验清单已变化')
        for i, name in enumerate(changes):
            tick()
            dest = stage/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open('xb') as file:
                if name in plan['special']:
                    file.write(plan['special'][name])
                else:
                    with z.open(name) as src:
                        s._read(src, file.write, tick)
                file.flush()
                if not name.startswith(s.MATERIAL):
                    os.fsync(file.fileno())
            if _digest(dest) != plan['targets'][name]:
                raise ValueError('待恢复文件校验失败')
            if i % 100 == 0:
                progress('准备恢复文件', 5+45*(i+1)/len(changes))
    if io.stamp(path) != plan['stamp']:
        raise ValueError('备份已发生变化')


def _protect(root, home, plan, tick):
    """A durable undo archive contains every overwritten byte, plus hashes of all additions."""
    dest = home/'restore-points'
    s._check_path(dest, folder=True, optional=True)
    dest.mkdir(exist_ok=True)
    s._check_path(dest, folder=True)
    out = dest/('Before-'+io.stamp_name()+'-'+secrets.token_hex(4)+'.zip')
    old = {n:plan['before'][n] for n in plan['changes'] if plan['before'][n]}
    record = io.encode(dict(source=plan['path'].name, before=old,
                            installed={n:plan['targets'][n] for n in plan['changes']}))
    fd,temp = io.new_temp(dest)
    try:
        with os.fdopen(fd,'w+b') as fp:
            with zipfile.ZipFile(fp,'w',zipfile.ZIP_DEFLATED,compresslevel=1) as z:
                for n,h in old.items():
                    tick()
                    s._check_path(root/n)
                    with (root/n).open('rb') as src, z.open(n, 'w', force_zip64=True) as dst:
                        if s._read(src,dst.write,tick) != h:
                            raise ValueError('保护副本与检查时不同，已停止')
                z.writestr('rollback.json', record)
            fp.flush()
            os.fsync(fp.fileno())
            with zipfile.ZipFile(fp) as z:
                if z.read('rollback.json') != record or len(z.infolist()) != len(old)+1:
                    raise ValueError('保护副本清单错误')
                for n,h in old.items():
                    with z.open(n) as src:
                        if s._read(src,lambda _:None,tick) != h:
                            raise ValueError('保护副本未通过校验，已停止')
        temp.rename(out)
        return out
    finally:
        temp.unlink(missing_ok=True)


def _swap(path, new, expected):
    s._check_path(path)
    io.guard(path)
    with io.guarded_input(path) as f:
        info = os.fstat(f.fileno())
        if (not info.st_ino or info.st_ino != path.stat().st_ino or info.st_nlink != 1
                or hashlib.file_digest(f,'sha256').hexdigest() != expected):
            raise ValueError('目标文件在恢复期间发生变化')
        io.guard(path)
        io._replace_guarded(new,path)


def _parts(root, plan):
    # Publish each new tree with one same-volume, no-overwrite rename.
    groups = {}
    present = {root}
    for n in plan['changes']:
        if plan['before'][n] is not None:
            groups[n] = [n]
            continue
        part = root
        for item in Path(n).parts:
            part = part/item
            if part not in present:
                try:
                    st = part.lstat()
                except FileNotFoundError:
                    break
                s._plain(part,st,True)
                present.add(part)
        groups.setdefault(part.relative_to(root).as_posix(),[]).append(n)
    return sorted(groups.items(),key=lambda pair:(s.TOOL in pair[1],s.CATALOG in pair[1]))


def _undo(root, stage, plan, undo, done):
    """Revert our own files only. Never remove foreign additions or overwrite a later change."""
    _closed()
    with zipfile.ZipFile(undo) as z:
        for name, members in reversed(done):
            _closed()
            old = plan['before'].get(name)
            if old:
                dest = stage/name
                with dest.open('xb') as f, z.open(name) as src:
                    if s._read(src, f.write, lambda:None) != old:
                        raise ValueError('保护副本校验失败')
                _swap(root/name, dest, plan['targets'][name])
            else:
                directories = set()
                checked = {root}
                for n in members:
                    p = root/n
                    if not _existing(root,n,checked) or _digest(p) != plan['targets'][n]:
                        raise ValueError('新增文件在回退前已改变')
                    # Move back into our private staging directory, without moving the parent tree.
                    dest = stage/n
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    p.rename(dest)
                    for parent in p.parents:
                        if parent.is_relative_to(root/name):
                            directories.add(parent)
                        else:
                            break
                for folder in sorted(directories,key=lambda d:-len(d.parts)):
                    try:
                        folder.rmdir()
                    except OSError:
                        pass


def apply(root, home, plan, tick, progress, begin):
    _gate(root, home)
    if not plan['changes'] or time.monotonic() > plan['expires']:
        raise ValueError('没有变更或确认已过期，请重新检查')
    _closed()
    progress('核对磁盘空间', 1)
    _factory(plan['targets'])
    s._check_path(plan['path'])
    if io.stamp(plan['path']) != plan['stamp']:
        raise ValueError('备份文件已改变，请重新检查')
    changes = plan['changes']
    with zipfile.ZipFile(plan['path']) as z:
        needed = sum(len(plan['special'][n]) if n in plan['special'] else z.getinfo(n).file_size for n in changes)
    old_size = sum((root/n).stat().st_size for n in changes if plan['before'][n])
    reserve = 32*1024**2 + len(changes)*8192
    if (shutil.disk_usage(root).free < reserve + needed + (old_size if root.drive == home.drive else 0)
            or shutil.disk_usage(home).free < reserve + old_size):
        raise ValueError('恢复或保护副本磁盘空间不足')
    pending = home/'restore-pending.json'
    stage = root/('.csp-restore-'+secrets.token_hex(16))
    stage.mkdir()
    try:
        _unpack(plan, stage, tick, progress)
        progress('复核目标文件', 51)
        if _current(root,plan['targets'],tick,lambda p:progress('复核目标文件',51+12*p)) != plan['before']:
            raise ValueError('现有配置或素材已经变化，请重新检查')
        parts = _parts(root,plan)
        _gate(root, home)
        progress('创建并校验保护副本', 64)
        undo = _protect(root,home,plan,tick)
        done = []
        try:
            _gate(root,home)
            tick()
            begin()
            io.atomic(pending,io.encode(dict(rollback=str(undo),archive=plan['path'].name)))
        except BaseException:
            undo.unlink(missing_ok=True)
            raise
        try:
            last = 0
            for i,(name,members) in enumerate(parts):
                if time.monotonic()-last > .3 or s.TOOL in members or s.CATALOG in members:
                    _closed()
                    last = time.monotonic()
                progress('恢复配置和素材',68+15*(i+1)/len(parts))
                dest = root/name
                s._check_path(dest.parent,folder=True)
                previous = plan['before'].get(name)
                if previous:
                    _swap(dest,stage/name,previous)
                else:
                    if os.path.lexists(dest):
                        raise ValueError('恢复目标已被其他程序创建')
                    (stage/name).rename(dest)
                done.append((name,members))
            progress('逐项核验恢复结果',84)
            def monitor():
                nonlocal last
                if time.monotonic()-last > .5:
                    _closed()
                    last = time.monotonic()
            if _current(root,plan['targets'],monitor,lambda p:progress('逐项核验恢复结果',84+15*p)) != plan['targets']:
                raise ValueError('恢复后文件校验失败')
            _closed()
            pending.unlink()
        except BaseException as error:
            try:
                if done:
                    _undo(root,stage,plan,undo,done)
                pending.unlink()
            except BaseException as rollback_error:
                raise ValueError('恢复中断，请勿启动 CSP 或重复提交。请检查保护副本 '+str(undo)) from rollback_error
            raise ValueError('恢复未完成，已撤回本次改动。'+str(error)+' 保护副本位于 '+str(undo)) from error
    finally:
        # Never follow a replacement junction, or remove anything outside our own staging area.
        if stage.parent == root and stage.name.startswith('.csp-restore-'):
            s._check_path(stage,folder=True)
            shutil.rmtree(stage)
    return dict(**{k:v for k,v in plan['result'].items() if k!='token'},rollback=str(undo))
