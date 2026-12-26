"""Only use a private extracted snapshot under the disposable test root, never APPDATA."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import catalog_restore as cat
import snapshots as snap


class UnsafeCatalogTest(unittest.TestCase):
    def test_rejects_unknown_schema(self):
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE MaterialModifier(CatalogUuid,Path)')
            with self.assertRaisesRegex(ValueError, '版本'):
                cat.merge(db.serialize(), None, set())

    def test_no_escaping_roots(self):
        for bad in ('../Material', snap.MATERIAL+'03/../'+'a'*36, '/absolute/path'):
            with self.assertRaisesRegex(ValueError, '目录'):
                cat.merge(b'', None, {bad})


class CopiedCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = ROOT/'profile'
        if not fixture.is_dir():
            raise unittest.SkipTest('Requires an isolated extracted snapshot under profile/')
        data = {}
        for name in (*snap.DATABASES, snap.CATALOG):
            path = fixture/name
            snap._check_path(path)
            if not path.resolve().is_relative_to(ROOT) or path.stat().st_nlink != 1:
                raise AssertionError('Unsafe test fixture')
            data[name] = path.read_bytes()
        cls.data = data
        cls.saved = data[snap.CATALOG]
        cls.layers, cls.counts = snap._sources(data.get)
        cls.roots = snap._roots(cls.layers)
        cls.fresh = cat.merge(cls.saved, None, cls.roots)

    def assert_same_layers(self, catalog):
        data = {**self.data, snap.CATALOG:catalog}
        self.assertEqual(snap._sources(data.get), (self.layers, self.counts))

    def test_new_database_contains_only_matching_rows(self):
        self.assert_same_layers(self.fresh)
        paths = {'.:'+n.removeprefix(snap.MATERIAL).replace('/', ':') for n in self.roots}
        with closing(snap._database(self.saved)) as src, closing(snap._database(self.fresh)) as dest:
            query = 'SELECT * FROM MaterialModifier ORDER BY _PW_ID'
            self.assertEqual([row for row in src.execute(query) if row[14] in paths],
                             dest.execute(query).fetchall())
            self.assertEqual(dest.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            cat._check(dest)

    def test_identity_when_complete(self):
        for current in (self.saved, self.fresh):
            self.assertEqual(cat.merge(self.saved, current, self.roots), current)

    def test_newer_bundled_tip_keeps_existing_identity_and_tags(self):
        with closing(snap._database(self.fresh)) as db:
            db.execute('PRAGMA query_only=OFF')
            row=db.execute("SELECT _PW_ID,Path FROM MaterialModifier WHERE Path LIKE '.:Install2:%' LIMIT 1").fetchone()
            self.assertIsNotNone(row)
            key,path=row
            db.execute('UPDATE MaterialModifier SET Path=? WHERE _PW_ID=?',
                       (path.replace('.:Install2:', '.:Install:', 1),key))
            db.commit()
            current=db.serialize()
        merged=cat.merge(self.saved,current,self.roots)
        with closing(snap._database(current)) as before, closing(snap._database(merged)) as after:
            self.assertEqual(after.execute('SELECT Path FROM MaterialModifier WHERE _PW_ID=?',(key,)).fetchone(),(path,))
            self.assertEqual(before.execute('SELECT count(*) FROM MaterialModifier').fetchone(),
                             after.execute('SELECT count(*) FROM MaterialModifier').fetchone())
            for tag in cat._TAGS:
                query=f'SELECT * FROM Table{tag}ElementMap ORDER BY _PW_ID'
                self.assertEqual(before.execute(query).fetchall(),after.execute(query).fetchall())
        self.assert_same_layers(merged)

    def test_paint_adds_frequency_on_first_material_update(self):
        with closing(snap._database(self.fresh)) as db:
            db.execute('PRAGMA query_only=OFF')
            db.execute('ALTER TABLE MaterialModifier ADD COLUMN Frequency NULL DEFAULT NULL')
            extended=db.serialize()
        self.assertEqual(cat.merge(self.saved, extended, self.roots), extended)
        self.assert_same_layers(cat.merge(extended, None, self.roots))
        self.assertEqual(cat.merge(extended, self.fresh, self.roots), self.fresh)

    def test_first_run_requires_known_empty_target_and_complete_source(self):
        # A minimal substitute for the first-launch table. The released whitelist
        # uses the separately measured Windows Sandbox schema fingerprint.
        with closing(sqlite3.connect(':memory:')) as db:
            db.execute('CREATE TABLE FolderTag (_PW_ID INTEGER PRIMARY KEY AUTOINCREMENT, Title TEXT)')
            rows = db.execute('SELECT type,name,sql FROM sqlite_master ORDER BY type,name').fetchall()
            stub = db.serialize()
            with self.assertRaises(ValueError):
                cat.merge(self.saved, stub, self.roots)
            with patch.object(cat, '_FIRST_RUN', hashlib.sha256(repr(rows).encode()).hexdigest()):
                self.assert_same_layers(cat.merge(self.saved, stub, self.roots))
                with self.assertRaises(ValueError):
                    cat.merge(stub, None, self.roots)
                db.execute("INSERT INTO FolderTag(Title) VALUES('existing')")
                db.commit()
                with self.assertRaisesRegex(ValueError, '已有文件夹标签'):
                    cat.merge(self.saved, db.serialize(), self.roots)

    def test_other_materials_unchanged_and_tags_reused(self):
        with closing(snap._database(self.saved)) as src:
            extra = {snap.MATERIAL+name[2:].replace(':','/') for name, in
                     src.execute('SELECT DISTINCT Path FROM MaterialModifier')
                     if cat._PATH.fullmatch(name)} - self.roots
        subset = set(sorted(self.roots)[::2]) | extra
        baseline = cat.merge(self.saved, None, subset)
        merged = cat.merge(self.saved, baseline, self.roots)
        self.assert_same_layers(merged)
        with closing(snap._database(baseline)) as before, closing(snap._database(merged)) as after:
            for _, name, _ in cat._schema(before):
                if name != 'sqlite_sequence':
                    self.assertTrue(set(before.execute('SELECT * FROM '+name)) <=
                                    set(after.execute('SELECT * FROM '+name)), name)
            for tag in cat._TAGS:
                self.assertEqual(after.execute(
                    f'SELECT COUNT(*)-COUNT(DISTINCT Title) FROM {tag}').fetchone()[0], 0)
        self.assertEqual(cat.merge(self.saved, merged, self.roots), merged)

    def test_schema_or_link_conflict_rejected(self):
        for sql in ('CREATE TABLE Unexpected (n)',
                    'UPDATE MaterialInterpret SET ModifierID=0 WHERE _PW_ID=(SELECT MIN(_PW_ID) FROM MaterialInterpret)'):
            with closing(snap._database(self.fresh)) as modified:
                modified.execute('PRAGMA query_only=OFF')
                modified.execute(sql)
                modified.commit()
                with self.assertRaises(ValueError):
                    cat.merge(self.saved, modified.serialize(), self.roots)
