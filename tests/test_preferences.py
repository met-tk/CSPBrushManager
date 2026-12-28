"""Isolated profiles only. Never launch Paint, Explorer or a real picker."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_layout import fixture, uid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import library
import preferences as p
import server
import snapshots


class PreferencesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base/'manager'
        self.default = self.base/'first'/snapshots.TOOL
        self.other = self.base/'其他位置'/snapshots.TOOL
        for db in (self.default, self.other):
            db.parent.mkdir(parents=True)
            db.write_bytes(fixture())
        self.enterContext(patch.object(p, 'user_databases', return_value=[self.default, self.other]))
        self.enterContext(patch.object(p, 'programs', return_value=[]))
        self.enterContext(patch.object(library, 'DB', self.default))
        self.enterContext(patch.object(library.io, 'running', return_value=False))
        self.enterContext(patch.object(library, 'CACHE', self.base/'first'/snapshots.CACHE))
        self.enterContext(patch.object(library, 'PAINT', self.base/p.EXE))
        self.enterContext(patch.object(library.stroke, 'assemble', return_value={}))
        self.enterContext(patch.object(library.io, 'install', side_effect=AssertionError))
        prefs = p.Preferences(self.home)
        self.lib = prefs.open_library()
        self.http = server.LocalHTTP(self.lib, preferences=prefs)
        self.addCleanup(self.http.server_close)
        self.addCleanup(lambda: self.lib.snapshots.shutdown())
        self.send = lambda cmd, **k: self.http.command(dict(cmd=cmd, **k))
        self.send('load')

    def save(self, **settings):
        state = self.send('settings')
        return self.send('settings_save', settings={**state, **settings}, token=state['token'])

    def edit(self, name):
        self.send('edit', rev=self.lib.revision, label=name,
                  ops=[dict(op='rename', id=uid(10), name=name)])

    def test_switch_drafts_assets_snapshot_and_stale_request(self):
        self.edit('first')
        rev, preview = self.lib.revision, self.lib.preview_key
        original = self.lib.dfile.read_bytes()
        lock = self.lib.lock
        result = self.save(database=str(self.other.parents[2]), theme='forest', follow=True)
        self.assertTrue(result['changed'])
        self.assertIs(lock, self.lib.lock)
        self.assertFalse(self.lib.draft['steps'])
        self.assertEqual(self.lib.path, self.other)
        self.assertNotEqual(self.lib.preview_key, preview)
        self.assertEqual(self.lib.snapshots._profile(), self.base/'其他位置')
        self.assertEqual(self.http.workshop.material_root, self.base/'其他位置'/snapshots.MATERIAL)
        with self.assertRaises(ValueError):
            self.send('undo', rev=rev)
        self.edit('second')
        second = self.lib.dfile
        self.assertEqual(p.Preferences(self.home).open_library().dfile, second)
        self.assertTrue(self.save(database='')['changed'])
        self.assertEqual(self.lib.dfile.read_bytes(), original)
        self.assertEqual(self.lib.draft['steps'][0]['label'], 'first')
        self.save(database=str(self.other))
        self.assertEqual(self.lib.draft['steps'][0]['label'], 'second')
        for db in (self.default, self.other):
            self.assertEqual(db.read_bytes(), fixture())

    def test_invalid_file_busy_or_failed_save_keeps_previous_library(self):
        self.save(theme='ocean')
        token = self.send('settings')['token']
        fake = self.base/p.EXE
        fake.write_bytes(b'not an executable')
        self.other.write_bytes(b'not a database')
        for option in [dict(program=str(fake)), dict(theme='invalid'), dict(database=str(self.other)),
                       dict(database='relative'), dict(database=r'\\host\share\file')]:
            with self.assertRaises(ValueError):
                self.save(**option)
        self.other.write_bytes(fixture())
        with patch.object(self.lib.snapshots, 'busy', return_value=True), self.assertRaises(ValueError):
            self.save(database=str(self.other))
        with patch.object(library.io, 'atomic', side_effect=OSError), self.assertRaises(OSError):
            self.save(database=str(self.other))
        self.assertEqual(self.lib.path, self.default)
        self.assertEqual(token, self.send('settings')['token'])
        self.assertEqual(self.send('settings')['theme'], 'ocean')

    def test_creator_link_uses_only_the_published_profile(self):
        profile = 'https://space.bilibili.com/24340298'
        with patch.object(server.os, 'startfile') as launch:
            self.assertEqual(self.send('settings')['creatorUrl'], profile)
            launch.assert_not_called()
            self.assertEqual(self.send('settings_creator', url='https://example.invalid'), {})
            launch.assert_called_once_with(profile)
            launch.side_effect = OSError()
            with self.assertRaisesRegex(ValueError, '默认浏览器'):
                self.send('settings_creator')
        self.assertFalse((self.home/'preferences.json').exists())

    def test_missing_explicit_database_is_not_redirected(self):
        self.save(database=str(self.other))
        self.other.unlink()
        prefs = p.Preferences(self.home)
        library_copy = prefs.open_library()
        self.assertEqual(library_copy.path, self.other)
        with self.assertRaisesRegex(ValueError, '找不到工具库'):
            library_copy.refresh()
        self.assertFalse(self.save(theme='paper')['found']['database'])
        self.assertTrue(self.save(database='')['found']['database'])

    def test_auto_fallback_stale_token_and_reveal_target(self):
        self.default.unlink()
        state = self.send('settings', detect=True)
        self.assertEqual(state['detected']['database'], str(self.other))
        self.assertTrue(self.save()['changed'])
        with self.assertRaises(ValueError):
            self.send('settings_save', token=state['token'], settings=state)
        with patch.object(p.subprocess, 'Popen') as start:
            self.send('settings_reveal', key='database', path='ignored')
            self.assertEqual(start.call_args.args[0][-1], str(self.other))
        with self.assertRaises(ValueError):
            self.send('settings_browse', key='other')
        with patch.object(p.ctypes.windll.comdlg32, 'GetOpenFileNameW', return_value=0), \
                patch.object(p.ctypes.windll.comdlg32, 'CommDlgExtendedError', return_value=0):
            self.assertEqual(self.send('settings_browse', key='program'), dict(path=''))


if __name__ == '__main__':
    unittest.main()
