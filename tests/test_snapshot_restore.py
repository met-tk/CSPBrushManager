"""Offline restore safety. All writes use a new synthetic tree under the test project's root."""
from pathlib import Path
import json
import os
import sys
import time
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
sys.path.insert(0, str(ROOT))
import test_snapshots as base
import snapshots as s
import snapshot_restore as r
import safeio as io
import layout


@unittest.skipUnless(os.name=='nt', 'Windows restore only')
class RestoreTests(unittest.TestCase):
    put = base.SnapshotTest.put
    send = base.SnapshotTest.send
    create = base.SnapshotTest.create
    wait = base.SnapshotTest.wait

    def setUp(self):
        base.SnapshotTest.setUp(self)
        # Replace the simplified fixture's nonstandard names with real, allowed subpaths.
        self.workspace = s.PAINT+'WorkSpace/Modified/workspace_0.spws'
        (self.root/s.PAINT/'WorkSpace/Modified/workspace.spws').rename(self.root/self.workspace)
        self.saved = (self.root/s.TOOL).read_bytes()
        self.path = Path(self.create()['path'])
        self.current = layout.apply(self.saved,[dict(op='rename',id=(9).to_bytes(16,'big').hex(),name='before')])
        self.put(s.TOOL,self.current)
        self.put(self.workspace,b'changed')
        (self.root/self.layer).unlink()
        self.patch = patch.object(r.catalog_restore, 'merge', side_effect=lambda saved,old,roots:old or saved)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.check = patch.object(io,'_snapshot_pids',return_value=set())
        self.check.start()
        self.addCleanup(self.check.stop)

    def plan(self):
        self.send('snapshot_plan',name=self.path.name)
        job = self.wait()
        self.assertEqual(job['state'],'done',job)
        return job['result']

    def apply(self, info, expected='done'):
        self.send('snapshot_restore',name=info['name'],token=info['token'],confirm='snapshot_restore')
        job = self.wait()
        self.assertEqual(job['state'],expected,job)
        return job

    def intact(self):
        self.assertEqual((self.root/s.TOOL).read_bytes(), self.current)
        self.assertFalse((self.root/self.layer).exists())
        self.assertEqual((self.root/self.workspace).read_bytes(), b'changed')
        self.assertFalse(list(self.root.glob('.csp-restore-*')))
        self.assertFalse((self.home/'restore-pending.json').exists())

    def test_roundtrip_protection_history_and_replay(self):
        other = Path(self.create()['path'])
        self.assertEqual(self.send('snapshot_status')['history'][0]['name'],other.name)
        plan = self.plan()
        self.assertEqual((plan['change'],plan['add']),(2,1))
        self.intact()
        job = self.apply(plan)
        self.assertEqual((self.root/s.TOOL).read_bytes(),self.saved)
        self.assertEqual((self.root/self.layer).read_bytes(),b'original tip')
        self.assertEqual((self.root/self.workspace).read_bytes(),b'shortcuts')
        self.assertTrue((self.root/s.MATERIAL/'03/22/unrelated/data/material.layer').is_file())
        with zipfile.ZipFile(job['result']['rollback']) as z:
            self.assertEqual(z.read(s.TOOL),self.current)
            self.assertEqual(z.read(self.workspace),b'changed')
            self.assertEqual(len(json.loads(z.read('rollback.json'))['installed']),3)
        with self.assertRaises(ValueError):
            self.apply(plan)
        new = self.plan()
        self.assertEqual(new['change']+new['add'],0)
        self.assertFalse(list(self.root.glob('.csp-restore-*')))

    def test_restore_missing_tool_db(self):
        (self.root/s.TOOL).unlink()
        self.apply(self.plan())
        self.assertEqual((self.root/s.TOOL).read_bytes(),self.saved)

    def test_missing_or_wrong_confirmation(self):
        info = self.plan()
        with self.assertRaises(ValueError):
            self.send('snapshot_restore',name=self.path.name,token=info['token'])
        with self.assertRaises(ValueError):
            self.apply(info)
        with self.assertRaises(ValueError):
            self.send('snapshot_plan',name='../'+self.path.name)
        self.intact()

    def test_restore_midwrite_failure_undoes_previous_swaps_and_additions(self):
        info = self.plan()
        original = r._swap
        def fail(db,new,digest):
            if db == self.root/s.TOOL:
                raise PermissionError('locked at final swap')
            original(db,new,digest)
        with patch.object(r,'_swap',fail):
            job = self.apply(info,'error')
        self.assertIn('已撤回',job['error'])
        self.intact()

    def test_failed_recovery_blocks_another_restore(self):
        def fail(db,new,digest):
            if db == self.root/s.TOOL:
                raise PermissionError('locked')
            original(db,new,digest)
        original=r._swap
        with patch.object(r,'_swap',fail), patch.object(r,'_undo',side_effect=PermissionError):
            job=self.apply(self.plan(),'error')
        self.assertIn('中断',job['error'])
        self.assertTrue((self.home/'restore-pending.json').exists())
        self.send('snapshot_plan',name=self.path.name)
        self.assertEqual(self.wait()['state'],'error')
        with self.assertRaises(ValueError):
            self.send('commit')

    def test_guard_rechecks_source_and_old_files_after_approval(self):
        info=self.plan()
        self.put(self.workspace,b'external')
        self.apply(info,'error')
        self.assertEqual((self.root/self.workspace).read_bytes(),b'external')
        self.put(self.workspace,b'changed')
        info=self.plan()
        self.path.write_bytes(b'truncated')
        self.apply(info,'error')
        self.intact()

    def test_paint_draft_sync_or_journal_blocks(self):
        plan=self.plan()
        self.mock.return_value=True
        with self.assertRaises(ValueError):
            self.apply(plan)
        self.mock.return_value=False
        draft=self.home/'draft.json'
        draft.write_text('{"steps":[],"redo":[1]}')
        self.apply(plan,'error')
        draft.unlink()
        for p in (self.root/s.TOOL,self.root/s.CATALOG):
            f=Path(str(p)+'-wal')
            f.touch()
            self.send('snapshot_plan',name=self.path.name)
            self.assertEqual(self.wait()['state'],'error')
            f.unlink()
        with patch.object(io,'_snapshot_pids',return_value={7}):
            self.send('snapshot_plan',name=self.path.name)
            self.assertEqual(self.wait()['state'],'error')
        self.intact()

    def test_expiry_space_and_backup_error(self):
        info=self.plan()
        self.lib.snapshots.plan['expires']=time.monotonic()-1
        self.apply(info,'error')
        with patch.object(r.shutil,'disk_usage') as disk:
            disk.return_value.free=0
            self.apply(self.plan(),'error')
        with patch.object(r,'_protect',side_effect=PermissionError):
            self.apply(self.plan(),'error')
        self.intact()

    def test_incomplete_or_unexpected_entry_fails_closed(self):
        self.path=Path(self.create()['path'])
        self.send('snapshot_plan',name=self.path.name)
        self.assertEqual(self.wait()['state'],'error')
        for name in ('../outside.exe',s.PAINT+'Tool/evil.cmd',s.MATERIAL+'03/22/unrelated/data/material.layer',
                     s.COMMON+'Preference/LoginInfo.sqlite',s.TOOL+':other',s.PAINT+'Tool/../RecentFiles/a'):
            with self.assertRaises(ValueError):
                r._scope(name,set())
        self.intact()

    def test_preferences_preserve_other_tables_and_reject_unknown_columns(self):
        old=base.sql('CREATE TABLE Tool (_PW_ID INTEGER PRIMARY KEY AUTOINCREMENT);'
                     'CREATE TABLE PrivacySettings (K); INSERT INTO PrivacySettings VALUES(27);')
        prefs=dict(Tool=dict(columns=['_PW_ID','UseToolShift'],rows=[[1,42]]))
        merged=r._preferences(old,io.encode(prefs))
        self.assertEqual(json.loads(s._preferences(merged)),prefs)
        with s._database(merged) as db:
            self.assertEqual(db.execute('select K from PrivacySettings').fetchone(),(27,))
        prefs['Tool']['columns'][1]='unexpected'
        with self.assertRaises(ValueError):
            r._preferences(old,io.encode(prefs))

    def test_factory_requires_valid_common_location_and_matching_layers(self):
        name='Paint001/'+'c'*36+'/data/material.layer'
        target={s.MATERIAL+'Install/'+name:io.sha(b'original tip')}
        common = self.root/'CELSYS/CLIPStudio/Common'
        with patch.dict(os.environ,{'ProgramData':str(self.root)}):
            with self.assertRaisesRegex(ValueError,'内置素材'):
                r._factory(target)
            self.put('CELSYS/CLIPStudio/InstallPath/common.txt',('"CommonPath"="'+str(common)+'\\";').encode())
            self.put('CELSYS/CLIPStudio/Common/Material/Install/CatalogMaterial.cmdb',b'catalog')
            self.put('CELSYS/CLIPStudio/Common/Material/Install/'+name,b'wrong')
            with self.assertRaisesRegex(ValueError,'版本'):
                r._factory(target)
            self.put('CELSYS/CLIPStudio/Common/Material/Install/'+name,b'original tip')
            r._factory(target)

    def test_cancellation_before_publish_removes_staging(self):
        info=self.plan()
        def stop(*args):
            self.lib.snapshots.stop.set()
        with patch.object(r,'_protect',wraps=r._protect),patch.object(r,'_parts',side_effect=stop):
            self.apply(info,'cancelled')
        self.intact()
