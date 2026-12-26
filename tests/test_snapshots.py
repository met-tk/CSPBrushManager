"""Synthetic configuration only. No installed CSP files or live server."""
import json
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
from test_layout import fixture
import library
import snapshots as snap


def database(source, modify):
    db = sqlite3.connect(':memory:')
    try:
        if source:
            db.deserialize(source)
        modify(db)
        db.commit()
        return db.serialize()
    finally:
        db.close()


def packed(n):
    return struct.pack('>I', n)


def ref(path, legacy=False):
    raw = path.encode('utf-16le')
    body = packed(len(raw)) + raw + packed(1) + packed(0) + packed(0)
    if not legacy:
        body += packed(0)
    return packed(8) + packed(1) + packed(len(body)+4) + body


def tool(*refs):
    def modify(db):
        for col in snap.stroke.cols:
            db.execute(f'ALTER TABLE Variant ADD COLUMN {col} BLOB')
        for idx, value in enumerate(refs):
            # Initial/disabled variant, not the active node.
            db.execute(f'UPDATE Variant SET {snap.stroke.cols[idx]}=? WHERE VariantID=109', (value,))
    return database(fixture(), modify)


def sql(code):
    return database(None, lambda db: db.executescript(code))


def noop(*args):
    pass


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix='brush-snapshot-', dir=ROOT)
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / 'profile'
        self.home = self.root.parent / 'manager'
        self.folder = self.home / 'snapshots'
        self.first, self.second = 'a'*36, 'b'*36
        self.layer = snap.MATERIAL + f'Install2/Paint112/{self.first}/data/material.layer'
        self.extra = snap.MATERIAL + f'03/11/{self.second}/' + 'c'*36 + '/data/material_2.layer'
        self.old = ref(f'.:Paint112:{self.first}:data:material.layer', True)
        self.tex = ref(f'.:03:11:{self.second}:' + 'c'*36 + ':data:material_2.layer')
        self.put(snap.TOOL, tool(self.old))
        self.put(snap.DATABASES[1], tool(None, self.tex, self.tex, self.old))
        self.put(snap.DATABASES[2], tool(None, self.old))
        self.put(snap.CATALOG, sql('CREATE TABLE MaterialModifier(CatalogUuid TEXT,Path TEXT);'
                                  f"INSERT INTO MaterialModifier VALUES('{self.first}','.:Install2:Paint112:{self.first}');"))
        self.put(self.layer, b'original tip')
        self.put(self.extra, b'original texture')
        self.put(snap.PAINT+'Tool/AdjustPressure.prgr', b'pressure')
        self.put(snap.PAINT+'WorkSpace/Modified/workspace.spws', b'shortcuts')
        self.put(snap.PAINT+'MixPalette/test.tga', b'private artwork')
        self.put(snap.COMMON+'Preference/LoginInfo.sqlite', b'login')
        self.put(snap.PREF, sql("CREATE TABLE Tool (Size,Data); INSERT INTO Tool VALUES(6,X'55');"
                                "CREATE TABLE PrivacySettings (Personal); INSERT INTO PrivacySettings VALUES('secret');"))
        self.put(snap.MATERIAL+'03/22/unrelated/data/material.layer', b'not used')
        self.running = patch.object(snap.io, 'running', return_value=False)
        self.mock = self.running.start()
        self.addCleanup(self.running.stop)
        self.lib = library.Library(self.root/snap.TOOL, self.home, self.root/snap.CACHE, self.root/snap.CATALOG)
        self.addCleanup(self.lib.snapshots.shutdown)

    def put(self, rel, blob):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(blob)

    def create(self, progress=noop):
        return snap.create(self.root, self.folder, noop, progress)

    def send(self, cmd, **args):
        return self.lib.command(dict(cmd=cmd, **args))

    def wait(self):
        self.lib.snapshots.worker.join(15)
        self.assertFalse(self.lib.snapshots.busy())
        return self.send('snapshot_status')['job']

    def test_complete_saved_data_not_draft(self):
        self.home.mkdir()
        draft = self.home / 'draft.json'
        draft.write_bytes(b'untouched pending draft')
        with patch.object(self.lib, 'refresh', side_effect=AssertionError('no draft handling')):
            self.assertIsNone(self.send('snapshot_status')['latest'])
            self.send('snapshot_start', confirm='snapshot_start')
            job = self.wait()
            self.assertEqual(job['state'], 'done', job)
            result = job['result']
            self.assertEqual((result['brushes'], result['materials'], result['missing']), (5,2,0))
            self.send('snapshot_verify', name=result['name'])
            self.assertEqual(self.wait()['result'], result)
        with zipfile.ZipFile(result['path']) as z:
            self.assertEqual(z.read(snap.TOOL), (self.root/snap.TOOL).read_bytes())
            self.assertEqual(z.read(self.layer), b'original tip')
            self.assertEqual(z.read(self.extra), b'original texture')
            self.assertEqual(z.read(snap.PAINT+'Tool/AdjustPressure.prgr'), b'pressure')
            self.assertEqual(z.read(snap.PAINT+'WorkSpace/Modified/workspace.spws'), b'shortcuts')
            self.assertEqual(json.loads(z.read('manifest.json'))['references'], 5)
            self.assertEqual(list(json.loads(z.read(snap.PREF_EXPORT))), ['Tool'])
            self.assertFalse(any(key in n for n in z.namelist() for key in
                                 ('LoginInfo', 'draft', 'unrelated', '.tga', 'Config.sqlite')))
        self.assertEqual(draft.read_bytes(), b'untouched pending draft')
        self.assertEqual(len(list(self.folder.iterdir())), 1)

    def test_missing_layers_persist_on_recheck(self):
        (self.root / self.extra).unlink()
        result = self.create()
        self.assertEqual(result['missing'], 1)
        self.assertEqual(snap.verify(Path(result['path']), noop, noop)['missing'], 1)
        with zipfile.ZipFile(result['path']) as z:
            self.assertEqual(json.loads(z.read('manifest.json'))['missing'], [self.extra])

    def test_running_before_and_during(self):
        self.mock.return_value = True
        with self.assertRaises(ValueError):
            self.send('snapshot_start', confirm='snapshot_start')
        self.mock.return_value = False
        with self.assertRaisesRegex(ValueError, '退出 CSP'):
            self.create(lambda phase, n: setattr(self.mock, 'return_value', n > 60))
        self.assertFalse(self.home.exists())

    def test_sidecar_and_invalid_reference(self):
        wal = self.root / (snap.CATALOG+'-wal')
        wal.touch()
        with self.assertRaises(ValueError):
            self.create()
        wal.unlink()
        self.put(snap.TOOL, tool(ref('.:..:secret:data:material.layer')))
        with self.assertRaises(ValueError):
            self.create()
        self.assertFalse(self.home.exists())

    def test_no_space_or_access(self):
        with patch.object(snap.shutil, 'disk_usage') as disk:
            disk.return_value.free = 1
            with self.assertRaisesRegex(ValueError, '空间'):
                self.create()
        with patch.object(snap.io, 'new_temp', side_effect=PermissionError) as denied:
            with self.assertRaises(PermissionError):
                self.create()
            denied.assert_called_once()
        self.assertFalse(self.home.exists())

    def test_mutation_and_midstream_disk_failure_keep_earlier_backup(self):
        good = Path(self.create()['path'])
        original = good.read_bytes()
        def change(phase, n):
            if n == 95:
                self.put(self.layer, b'changed midway')
        with self.assertRaisesRegex(ValueError, '变化'):
            self.create(change)
        with patch.object(snap, '_read', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.create()
        self.assertEqual(list(self.folder.iterdir()), [good])
        self.assertEqual(good.read_bytes(), original)

    def test_corrupt_and_duplicate_records_rejected(self):
        path = Path(self.create()['path'])
        self.assertRaises(ValueError, self.send, 'snapshot_verify', name='../archive.zip')
        with zipfile.ZipFile(path) as z:
            members = [(n,z.read(n)) for n in z.namelist()]
        with zipfile.ZipFile(path, 'w') as z:
            for name, content in members:
                z.writestr(name, b'changed data' if name == self.layer else content)
        self.send('snapshot_verify', name=path.name)
        self.assertEqual(self.wait()['state'], 'error')
        with zipfile.ZipFile(path, 'a') as z:
            z.writestr('unexpected', b'x')
        with self.assertRaises(ValueError):
            snap.verify(path, noop, noop)
        path.write_bytes(b'not a zip')
        self.send('snapshot_verify', name=path.name)
        self.assertEqual(self.wait()['state'], 'error')

    def test_no_foreign_destination_or_profile(self):
        with self.assertRaises(ValueError):
            self.send('snapshot_start')
        with self.assertRaises(ValueError):
            snap.create(self.root, self.root/snap.PAINT/'test', noop, noop)
        with self.assertRaises(ValueError):
            snap.create(self.root, self.root/'..'/'test', noop, noop)
        self.lib.snapshots.catalog = self.root / 'other.cmdb'
        with self.assertRaises(ValueError):
            self.send('snapshot_start', confirm='snapshot_start')
        self.assertFalse(self.home.exists())

    def test_cancel_busy_guards_and_shutdown(self):
        entered, release = threading.Event(), threading.Event()
        def hold(*args):
            entered.set()
            self.assertTrue(release.wait(8))
        original = snap._read
        def wait(*args):
            hold()
            return original(*args)
        with patch.object(snap, '_read', wait):
            try:
                job = self.send('snapshot_start', confirm='snapshot_start')['job']
                self.assertTrue(entered.wait(8))
                for cmd in ('snapshot_start','snapshot_verify','commit','restore','launch','native_apply'):
                    with self.assertRaises(ValueError):
                        self.send(cmd, confirm=cmd)
                self.send('snapshot_cancel', job='unrelated')
                self.assertFalse(self.lib.snapshots.stop.is_set())
                self.send('snapshot_cancel', job=job['id'])
            finally:
                release.set()
            self.assertEqual(self.wait()['state'], 'cancelled')
        self.assertFalse(self.home.exists())
        self.send('snapshot_start', confirm='snapshot_start')
        self.lib.snapshots.shutdown()
        self.assertFalse(self.lib.snapshots.busy())
        self.assertFalse(self.home.exists())

    def test_link_rejected_without_following(self):
        import stat
        st = type('Info', (), dict(st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT, st_mode=stat.S_IFDIR))
        with self.assertRaises(ValueError):
            snap._plain(self.root, st, True)

    def test_never_overwrite_same_name(self):
        with patch.object(snap.io, 'stamp_name', return_value='20260101-000000-000001'), \
             patch.object(snap.secrets, 'token_hex', return_value='01234567'):
            first = Path(self.create()['path'])
            original = first.read_bytes()
            with self.assertRaises(FileExistsError):
                self.create()
            self.assertEqual(first.read_bytes(), original)
            self.assertEqual(list(self.folder.iterdir()), [first])
