"""Locate CSP's user data independently from its executable. No registry writes."""
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import sqlite3
import subprocess

import i18n
import library as lib
import safeio as io
import snapshots

THEMES = ('graphite', 'ocean', 'forest', 'paper', 'mist', 'sage', 'rose', 'system')
LANGUAGES = i18n.LANGUAGES
TOOL = lib.DB.relative_to(lib.CELSYS)
EXE = lib.PAINT.name
DEFAULT = dict(theme='graphite', follow=False, lang=i18n.DEFAULT_LANG, database='', program='')


def user_databases():
    yield lib.DB
    documents = ctypes.create_unicode_buffer(260)
    if not ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, documents):
        yield Path(documents.value) / 'CELSYS' / TOOL
    yield Path.home() / 'Documents' / 'CELSYS' / TOOL
    for key in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
        if os.environ.get(key):
            yield Path(os.environ[key]) / 'Documents' / 'CELSYS' / TOOL


def programs():
    # A running copy also covers a non-standard drive or installation directory.
    images = set()
    try:
        io._paint_window_pids(images)
    except OSError:
        pass
    yield from sorted(images)
    yield lib.PAINT
    for key in ('ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)'):
        if os.environ.get(key):
            for version in ('CLIP STUDIO 1.5', 'CLIP STUDIO'):
                yield Path(os.environ[key]) / 'CELSYS' / version / 'CLIP STUDIO PAINT' / EXE


def is_paint(path):
    """Check the product resource without loading or running the chosen executable."""
    if path.name.lower() != EXE.lower() or not path.is_file() or path.is_symlink():
        return False
    version = ctypes.windll.version
    size = version.GetFileVersionInfoSizeW(str(path), None)
    if not 0 < size <= 4*1024*1024:
        return False
    data = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(str(path), 0, size, data):
        return False
    ptr, length = ctypes.c_void_p(), w.UINT()

    def query(key):
        return version.VerQueryValueW(data, key, ctypes.byref(ptr), ctypes.byref(length)) and ptr.value

    if not query(r'\VarFileInfo\Translation') or length.value < 4:
        return False
    lang, page = (w.WORD*2).from_address(ptr.value)
    prefix = f'\\StringFileInfo\\{lang:04x}{page:04x}\\'

    def field(name):
        return ctypes.wstring_at(ptr.value, length.value).rstrip('\0').upper() if query(prefix+name) else ''

    return field('ProductName') == 'CLIP STUDIO PAINT' and 'CELSYS' in field('CompanyName')


def locate(value, key):
    """Accept a file, the containing folder or a known parent, never scan a drive."""
    if key not in ('database', 'program') or not isinstance(value, str) or len(value) > 32760:
        raise ValueError('路径格式无效')
    value = value.strip().strip('"')
    if not value:
        return ''
    path = Path(os.path.expandvars(value))
    if not path.is_absolute() or len(path.drive) != 2 or ':' in str(path)[2:] or '\0' in value:
        raise ValueError('请指定本机磁盘上的完整路径')
    name = TOOL.name if key == 'database' else EXE
    if path.name.lower() != name.lower():
        choices = [Path(name)]
        if key == 'database':
            choices += [Path('Tool')/name, TOOL, Path('CELSYS')/TOOL, Path(snapshots.TOOL)]
        else:
            choices += [Path('CLIP STUDIO PAINT')/EXE, Path('CLIP STUDIO 1.5/CLIP STUDIO PAINT')/EXE]
        path = next((path/p for p in choices if (path/p).is_file()), None)
        if path is None:
            raise ValueError('所选位置没有找到 '+name)
    if path.is_symlink() or path.is_junction():
        raise ValueError('请选择原始文件')
    return str(path.resolve())


def choose_file(key, lang='zh-CN'):
    if key not in ('database', 'program'):
        raise ValueError('无效的位置')
    name = TOOL.name if key == 'database' else EXE

    class OpenFile(ctypes.Structure):
        _fields_ = [
            ('size', w.DWORD), ('owner', w.HWND), ('instance', w.HINSTANCE),
            ('filter', w.LPCWSTR), ('custom', w.LPWSTR), ('maxCustom', w.DWORD),
            ('index', w.DWORD), ('file', w.LPWSTR), ('maxFile', w.DWORD),
            ('fileTitle', w.LPWSTR), ('maxTitle', w.DWORD), ('folder', w.LPCWSTR),
            ('title', w.LPCWSTR), ('flags', w.DWORD), ('offset', w.WORD),
            ('extension', w.WORD), ('defaultExt', w.LPCWSTR), ('data', w.LPARAM),
            ('hook', w.LPVOID), ('template', w.LPCWSTR), ('reserved', w.LPVOID),
            ('reservedSize', w.DWORD), ('flagsEx', w.DWORD),
        ]

    buf = ctypes.create_unicode_buffer(32768)
    # Explorer, file/path must exist, no working-directory change, no Recent entry.
    title = i18n.backend.tr('be.pref.choose_file', lang, '选择 {name}', name=name)
    spec = OpenFile(size=ctypes.sizeof(OpenFile), filter=name+'\0'+name+'\0\0', index=1,
                    file=ctypes.cast(buf, w.LPWSTR), maxFile=len(buf), title=title,
                    flags=0x80000 | 0x1000 | 0x800 | 0x8 | 0x2000000 | 0x4)
    dialog = ctypes.windll.comdlg32
    if dialog.GetOpenFileNameW(ctypes.byref(spec)):
        return dict(path=locate(buf.value, key))
    if dialog.CommDlgExtendedError():
        raise ValueError('无法打开文件选择器，可直接粘贴路径')
    return dict(path='')


class Preferences:
    def __init__(self, home, original=None):
        self.home = Path(home)
        self.file = self.home / 'preferences.json'
        self.original = (original.path, original.cache, original.catalog, original.material,
                         original.paint) if original else None
        self.values = DEFAULT.copy()
        self.warning = ''
        if self.file.exists():
            try:
                self.values = self.normalize(json.loads(io.read_stable(self.file)))
            except (OSError, ValueError, TypeError):
                self.warning = '设置文件无法读取，请重新确认工具库位置'
        self.stamp = io.stamp(self.file)
        self.detect()

    def detect(self):
        if self.original:
            self.database, self.program = self.original[0], self.original[-1]
        else:
            self.database = next((p for p in user_databases() if p.is_file()), lib.DB)
            self.program = next((p for p in dict.fromkeys(programs()) if is_paint(p)), lib.PAINT)

    @staticmethod
    def normalize(values):
        if (not isinstance(values, dict) or values.get('theme') not in THEMES
                or type(values.get('follow')) is not bool):
            raise ValueError('设置格式无效')
        lang = values.get('lang')
        if lang is None:
            lang = i18n.DEFAULT_LANG
        if not isinstance(lang, str) or lang not in LANGUAGES:
            raise ValueError('设置格式无效')
        return dict(theme=values['theme'], follow=values['follow'], lang=lang,
                    database=locate(values.get('database'), 'database'),
                    program=locate(values.get('program'), 'program'))

    def open_library(self, values=None):
        values = values or self.values
        db = Path(values['database']) if values['database'] else self.database
        if self.original and db == self.original[0]:
            cache, catalog, material = self.original[1:4]
        else:
            root = db.parents[2] if len(db.parents) >= 3 and Path(*db.parts[-3:]) == TOOL else db.parent
            common = root / 'CLIPStudioCommon'
            material = common / 'Material'
            catalog = common / 'MaterialDB/CatalogMaterial.cmdb'
            cache = root / snapshots.CACHE
            if db == lib.DB or (not self.original and db == self.database):
                cache = lib.CACHE
            elif len(db.parents) >= 5 and db == db.parents[4]/snapshots.TOOL:
                cache = db.parents[4]/snapshots.CACHE
        library = lib.Library(db, self.home, cache, catalog)
        library.material = material
        library.paint = Path(values['program']) if values['program'] else self.program
        library.check_program = is_paint
        if db != (self.original[0] if self.original else lib.DB):
            library.dfile = self.home/'libraries'/io.sha(str(db).casefold().encode())/'draft.json'
        return library

    def info(self, library):
        return dict(**self.values, detected=dict(database=str(self.database), program=str(self.program)),
                    found=dict(database=library.path.is_file(), program=is_paint(library.paint)),
                    material=str(library.material), source=str(library.path), warning=self.warning,
                    token=io.sha(io.encode([self.values, self.stamp, str(library.path), str(library.paint)])))

    @staticmethod
    def reveal(library, key):
        path = {'database': library.path, 'program': library.paint}.get(key)
        if not path or not path.is_file() or not path.is_absolute():
            raise ValueError('找不到已保存的文件')
        explorer = Path(os.environ['WINDIR']) / 'explorer.exe'
        subprocess.Popen([str(explorer), '/select,', str(path)], close_fds=True)
        return {}

    def save(self, server, body):
        active = server.lib
        if body.get('token') != self.info(active)['token'] or self.stamp != io.stamp(self.file):
            raise ValueError('设置已更改，请重新打开设置或重启管理器')
        values = self.normalize(body.get('settings'))
        paint = Path(values['program']) if values['program'] else self.program
        if values['program'] and values['program'] != self.values['program'] and not is_paint(paint):
            raise ValueError('请选择 CELSYS 的 CLIPStudioPaint.exe')
        db = Path(values['database']) if values['database'] else self.database
        changed = db != active.path
        candidate = None
        if changed:
            if active.snapshots.busy() or (self.home/'restore-pending.json').exists():
                raise ValueError('请先完成备份、校验或恢复')
            candidate = self.open_library(values)
            try:
                candidate.refresh(force=True)
            except (OSError, ValueError, sqlite3.Error, KeyError) as error:
                raise ValueError('无法读取所选工具库，请核对 EditImageTool.todb。'+str(error)) from error
        if db == active.path and values['database'] != self.values['database'] and values['database']:
            if active.snapshots.busy():
                raise ValueError('请先完成备份、校验或恢复')
            active.refresh(force=True)
        io.atomic(self.file, io.encode(values), replace=True)
        self.values, self.stamp, self.warning = values, io.stamp(self.file), ''
        if candidate:
            active.snapshots.shutdown()
            # Keep the lock and identity used by the server, shutdown and queued requests.
            active.__dict__.update({k:v for k,v in vars(candidate).items() if k != 'lock'})
        if active.paint != paint:
            active.paint, active.live_plan = paint, None
        return dict(**self.info(active), changed=changed)
