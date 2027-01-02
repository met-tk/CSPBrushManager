"""Isolated profiles only. Never launch Paint, Explorer or a real picker."""
import http.client
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from test_layout import fixture, uid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import i18n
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

    def test_lang_persistence_legacy_fallback_and_validation(self):
        self.assertEqual(p.LANGUAGES, ('zh-CN', 'ja', 'en', 'ko'))
        self.assertEqual(self.send('settings')['lang'], 'zh-CN')
        for code in ('ja', 'en', 'ko', 'zh-CN'):
            saved = self.save(lang=code)
            self.assertEqual(saved['lang'], code)
            self.assertEqual(p.Preferences(self.home).values['lang'], code)
        for bad in ('', 'fr', 123, ['en']):
            with self.assertRaisesRegex(ValueError, '设置格式无效'):
                self.save(lang=bad)
        # Legacy preferences.json without "lang" must default cleanly to zh-CN.
        legacy = dict(theme='paper', follow=True, database='', program='')
        (self.home / 'preferences.json').write_text(json.dumps(legacy), encoding='utf-8')
        reloaded = p.Preferences(self.home)
        self.assertEqual(reloaded.warning, '')
        self.assertEqual(reloaded.values['lang'], 'zh-CN')
        self.assertEqual(reloaded.values['theme'], 'paper')
        self.assertTrue(reloaded.values['follow'])
        # Invalid lang in persisted preferences.json triggers fallback warning.
        (self.home / 'preferences.json').write_text(
            json.dumps({**legacy, 'lang': 'xx'}), encoding='utf-8')
        broken = p.Preferences(self.home)
        self.assertIn('设置文件无法读取', broken.warning)
        self.assertEqual(broken.values['lang'], 'zh-CN')

    def test_choose_file_dialog_title_localization(self):
        titles = []

        def fake_dialog(spec_ptr):
            titles.append(spec_ptr._obj.title)
            return 0

        with patch.object(p.ctypes.windll.comdlg32, 'GetOpenFileNameW', side_effect=fake_dialog), \
                patch.object(p.ctypes.windll.comdlg32, 'CommDlgExtendedError', return_value=0), \
                patch.object(i18n, 'load_catalog',
                             side_effect=lambda lang: {'be.pref.choose_file': 'Select {name}'} if lang == 'en' else {}):
            self.assertEqual(p.choose_file('database'), dict(path=''))
            self.assertEqual(p.choose_file('database', 'en'), dict(path=''))
            self.save(lang='en')
            self.assertEqual(self.send('settings_browse', key='program'), dict(path=''))
        self.assertEqual(titles, [
            '选择 EditImageTool.todb',
            'Select EditImageTool.todb',
            'Select CLIPStudioPaint.exe',
        ])

    def test_i18n_http_routes_boot_script_and_error_localization(self):
        i18n_dir = self.base / 'i18n_stub'
        locales = i18n_dir / 'locales'
        locales.mkdir(parents=True)
        (i18n_dir / 'i18n.js').write_text('window.I18N={};', encoding='utf-8')
        zh_cat = {
            'be.pref.require_local_full_path': '请指定本机磁盘上的完整路径',
            'be.pref.cannot_read_selected_db': '无法读取所选工具库，请核对 EditImageTool.todb。{error}',
            'be.layout.invalid_sqlite': '工具库不是有效的 SQLite 快照',
            'html.safe': '</script>\u2028\u2029',
        }
        en_cat = {
            'be.pref.require_local_full_path': 'Specify a full path on a local drive',
            'be.pref.cannot_read_selected_db': 'Cannot read selected tool library. {error}',
            'be.layout.invalid_sqlite': 'Not a valid SQLite snapshot',
            'html.safe': '</script>\u2028\u2029',
        }
        (locales / 'zh-CN.json').write_text(json.dumps(zh_cat, ensure_ascii=False), encoding='utf-8')
        (locales / 'en.json').write_text(json.dumps(en_cat, ensure_ascii=False), encoding='utf-8')

        thread = threading.Thread(target=self.http.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.http.shutdown)

        def get(path):
            conn = http.client.HTTPConnection(self.http.host, timeout=5)
            try:
                conn.request('GET', self.http.prefix + path, headers={'Host': self.http.host})
                res = conn.getresponse()
                return res.status, res.getheader('Content-Type'), res.read()
            finally:
                conn.close()

        def post(body):
            raw = json.dumps(body).encode('utf-8')
            conn = http.client.HTTPConnection(self.http.host, timeout=5)
            try:
                conn.request('POST', self.http.prefix + 'api', body=raw, headers={
                    'Host': self.http.host,
                    'Origin': 'http://' + self.http.host,
                    'Content-Type': 'application/json',
                    'X-Brush': '1',
                    'Content-Length': str(len(raw)),
                })
                res = conn.getresponse()
                return res.status, json.loads(res.read().decode('utf-8'))
            finally:
                conn.close()

        with patch.object(i18n, 'ROOT', i18n_dir):
            code, _, html = get('')
            self.assertEqual(code, 200)
            self.assertIn(b'<html lang="zh-CN" data-theme="graphite" data-follow="0" data-config-error="0" data-lang="zh-CN">', html)

            self.save(lang='en')
            code, _, html = get('')
            self.assertEqual(code, 200)
            self.assertIn(b'<html lang="en" data-theme="graphite" data-follow="0" data-config-error="0" data-lang="en">', html)

            code, mime, boot = get('i18n-boot.js')
            self.assertEqual(code, 200)
            self.assertEqual(mime, 'text/javascript; charset=utf-8')
            boot_text = boot.decode('utf-8')
            self.assertTrue(boot_text.startswith('window.__I18N_BOOT__ = '))
            self.assertNotIn('</script>', boot_text)
            self.assertNotIn('\u2028', boot_text)
            self.assertNotIn('\u2029', boot_text)
            self.assertIn('<\\/script>', boot_text)
            payload = json.loads(boot_text[len('window.__I18N_BOOT__ = '):-2].replace('<\\/', '</'))
            self.assertEqual(payload['lang'], 'en')
            self.assertEqual(payload['messages']['be.layout.invalid_sqlite'], 'Not a valid SQLite snapshot')

            code, mime, js_body = get('i18n.js')
            self.assertEqual((code, mime, js_body), (200, 'text/javascript; charset=utf-8', b'window.I18N={};'))
            code, mime, en_body = get('locales/en.json')
            self.assertEqual((code, mime), (200, 'application/json; charset=utf-8'))
            self.assertEqual(json.loads(en_body)['be.layout.invalid_sqlite'], 'Not a valid SQLite snapshot')
            # Missing locale file returns 404 gracefully, staging files are not exposed.
            self.assertEqual(get('locales/ko.json')[0], 404)
            self.assertEqual(get('locales/_src_be.json')[0], 404)

            # Error localization over HTTP POST in non-zh language.
            state = self.send('settings')
            code, err = post(dict(cmd='settings_save', token=state['token'],
                                  settings={**state, 'database': 'relative'}))
            self.assertEqual(code, 409)
            self.assertEqual(err['error'], 'Specify a full path on a local drive')

            # Compound error recursive localization over HTTP POST.
            self.other.write_bytes(b'not sqlite')
            code, err = post(dict(cmd='settings_save', token=state['token'],
                                  settings={**state, 'database': str(self.other)}))
            self.assertEqual(code, 409)
            self.assertEqual(err['error'], 'Cannot read selected tool library. Not a valid SQLite snapshot')

    def test_backend_response_localization_and_zh_identity(self):
        # zh-CN must return input strings completely unchanged.
        sample_err = '无法读取所选工具库，请核对 EditImageTool.todb。工具库不是有效的 SQLite 快照'
        self.assertEqual(i18n.localize_backend(sample_err, 'zh-CN'), sample_err)

        mock_en = {
            'be.pref.config_unreadable': 'Config unreadable',
            'be.update.dev_use_git': 'Use Git in dev folder',
            'be.update.http_error': 'HTTP error {code}',
            'be.snap.phase_verify': 'Verifying backup',
            'be.restore.warn_unparseable_db': 'DB unparseable.',
            'be.restore.warn_shared_materials': 'Materials updated.',
            'be.restore.warn_workspace_prefs': 'Includes workspace.',
            'be.native.instructions': 'Docked dark list only.',
            'be.native.role_brush_move': 'Brush to move',
            'be.native.item_index': 'Item {index}',
            'be.lib.native_preview_unavailable': 'Native preview unavailable',
            'be.lib.steps_matched': '{count} steps matched',
            'be.lib.rename_remaining': 'Rename remaining {count}',
            'be.ws.unnamed_tip': 'Unnamed tip',
            'be.ws.custom_tip': 'Custom tip',
            'be.model.round_tip': 'Round tip',
            'be.sut.primary_tip_seq_limit': 'Primary tip exceeds 64 KiB',
        }
        with patch.object(i18n, 'load_catalog', side_effect=lambda lang: mock_en if lang == 'en' else {}):
            upd = i18n.localize_response('update_status', {'error': '无法获取更新（HTTP 503）',
                                                           'installBlock': '开发目录请通过 Git 更新'}, 'en')
            self.assertEqual(upd, {'error': 'HTTP error 503', 'installBlock': 'Use Git in dev folder'})

            snap_in = {'job': {'phase': '逐项校验备份', 'error': '',
                               'result': {'warning': '现有工具库无法正常解析，恢复前会单独保留原文件。包含工作区、快捷键或笔输入设置。'}}}
            snap_out = i18n.localize_response('snapshot_status', snap_in, 'en')
            self.assertEqual(snap_out['job']['phase'], 'Verifying backup')
            self.assertEqual(snap_out['job']['result']['warning'], 'DB unparseable. Includes workspace.')
            # Input dict must not be mutated.
            self.assertEqual(snap_in['job']['phase'], '逐项校验备份')

            plan = i18n.localize_response('native_plan', {
                'instructions': '仅支持停靠的深色笔触列表。排序时两行须同时可见，跨组时两个标签须同时可见。',
                'targets': [{'role': '要移动的笔刷', 'label': '要移动的笔刷 · GroupA / MyBrush  ·  第 3 项'}],
            }, 'en')
            self.assertEqual(plan['instructions'], 'Docked dark list only.')
            self.assertEqual(plan['targets'][0]['role'], 'Brush to move')
            self.assertEqual(plan['targets'][0]['label'], 'Brush to move · GroupA / MyBrush  ·  Item 3')

            lib_out = i18n.localize_response('load', {
                'warnings': ['原生预览暂不可用'], 'matched': '2 步已由 CSP 完成',
                'steps': [{'label': '重命名剩余 3 项'}, {'label': 'User custom label'}],
            }, 'en')
            self.assertEqual(lib_out['warnings'], ['Native preview unavailable'])
            self.assertEqual(lib_out['matched'], '2 steps matched')
            self.assertEqual([s['label'] for s in lib_out['steps']], ['Rename remaining 3', 'User custom label'])

            pal = i18n.localize_response('workshop_palette', {
                'items': [{'name': '未命名笔尖'}, {'name': 'KeepName'}],
            }, 'en')
            self.assertEqual([x['name'] for x in pal['items']], ['Unnamed tip', 'KeepName'])

            prev = i18n.localize_response('workshop_preview', {
                'exportWarning': '主笔尖引用超过 64 KiB，请精简序列后再导出',
                'baseName': '圆形笔尖', 'partnerName': 'UserBrush',
                'labels': [['自绘笔尖'], [], [], []],
            }, 'en')
            self.assertEqual(prev['exportWarning'], 'Primary tip exceeds 64 KiB')
            self.assertEqual(prev['baseName'], 'Round tip')
            self.assertEqual(prev['partnerName'], 'UserBrush')
            self.assertEqual(prev['labels'][0], ['Custom tip'])

    def test_locale_catalogs_integrity(self):
        locales_dir = ROOT / 'i18n' / 'locales'
        self.assertEqual(
            sorted(p.name for p in locales_dir.glob('*.json')),
            sorted(f'{code}.json' for code in i18n.LANGUAGES),
        )
        placeholder = re.compile(r'\{([a-zA-Z0-9_]+)\}')
        emoji = re.compile(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]')
        catalogs = {
            code: json.loads((locales_dir / f'{code}.json').read_text(encoding='utf-8'))
            for code in i18n.LANGUAGES
        }
        zh = catalogs['zh-CN']
        expected_be = i18n.backend.source_catalog()
        for key, text in expected_be.items():
            self.assertEqual(zh.get(key), text, key)
        for code, cat in catalogs.items():
            self.assertEqual(set(cat.keys()), set(zh.keys()), code)
            for key, val in cat.items():
                self.assertIsInstance(val, str, (code, key))
                self.assertTrue(val.strip(), (code, key))
                self.assertFalse(emoji.search(key) or emoji.search(val), (code, key, val))
                self.assertEqual(
                    sorted(placeholder.findall(val)),
                    sorted(placeholder.findall(zh[key])),
                    (code, key),
                )
        for code in ('en', 'ko'):
            han = [k for k, v in catalogs[code].items() if re.search(r'[\u4e00-\u9fff]', v)]
            self.assertEqual(han, [], (code, han[:10]))


if __name__ == '__main__':
    unittest.main()
