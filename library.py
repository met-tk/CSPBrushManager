import json, os, sqlite3, threading, subprocess, time
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
import layout, stroke, safeio as io, csp_native, snapshots

ROOT=Path(__file__).resolve().parent
APPDATA=Path(os.environ['APPDATA'])
CELSYS=APPDATA/'CELSYSUserData/CELSYS'
DB=CELSYS/'CLIPStudioPaintVer1_5_0/Tool/EditImageTool.todb'
COMMON=CELSYS/'CLIPStudioCommon'
MATERIAL=COMMON/'Material'
CATALOG=COMMON/'MaterialDB/CatalogMaterial.cmdb'
CACHE=APPDATA/'CELSYS/CLIPStudioPaint/1.5.0/CacheData/SubToolPreview.sqlite'
PAINT=Path(os.environ.get('ProgramW6432', r'C:\Program Files'))/'CELSYS/CLIP STUDIO 1.5/CLIP STUDIO PAINT/CLIPStudioPaint.exe'

@contextmanager
def memory(data):
    db=sqlite3.connect(':memory:')
    try:
        db.deserialize(data)
        db.execute('PRAGMA temp_store=MEMORY')
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.row_factory=sqlite3.Row
        yield db
    finally:db.close()

def pressure_profile(path):
    """Read only the last saved global adjustment, independently of the brush DB."""
    def linear(status):
        return dict(points=[[0, 0], [1, 1]], source='csp' if status=='default' else 'linear',
                    status=status)

    try:
        info=snapshots._check_path(path)
        if not 0 < info.st_size <= 1024*1024:
            return linear('unsupported')
    except FileNotFoundError:
        return linear('missing')
    except ValueError:
        return linear('unsupported')
    except OSError:
        return linear('busy')
    try:
        data=io.read_stable(path)
    except (ValueError,OSError):
        return linear('busy')
    if not data.startswith(b'SQLite format 3\0') or data[18:20]!=b'\x01\x01':
        return linear('unsupported')
    try:
        with memory(data) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='Pressure'").fetchone():
                return linear('unsupported')
            rows=db.execute('SELECT Version, PressureGraphInitialized, PressureGraph FROM Pressure LIMIT 2').fetchall()
    except (sqlite3.Error,ValueError,OverflowError):
        return linear('unsupported')
    if len(rows)!=1:
        return linear('unsupported')
    version,initialized,graph=rows[0]
    if version!=1:
        return linear('unsupported')
    if initialized==0 and graph in (None,b''):
        return linear('default')
    if initialized!=1 or not isinstance(graph,bytes):
        return linear('unsupported')
    # A custom profile is only usable if it matches CSP's known XY graph format.
    points=stroke.decode_curve(graph)
    if not points:
        return linear('unsupported')
    return dict(points=points,source='csp',status='synced')

def operations(batches):
    return [op for b in batches for op in b['ops']]

def shape(tree):
    # Use the same identity check for live verification and draft reconciliation.
    return csp_native.fingerprint(tree)

def _legacy_shape(tree):
    # Only used to reopen an unchanged older draft, never to retire a step.
    return io.sha(io.encode([[n['id'],n['kind'],n['parent'],n['name'],n['hidden']] for n in tree['nodes']]))

def stamp_batch(batch, before, after):
    """Keep stable identity + before names for the live change checklist."""
    prev={n['id']:n for n in before['nodes']}
    batch['result']=shape(after)
    batch['names']={op['id']:prev[op['id']]['name'] for op in batch['ops']
                    if op['op']=='rename' and op['id'] in prev}

def reconciled(draft,tree,key):
    """Acknowledge only exact prefix layouts. Never write to CSP from a watcher."""
    steps=draft['steps']
    start=0
    for i,b in enumerate(steps):
        if b.get('result')==key:start=i+1
    if start:
        return dict(draft,base=key,steps=steps[start:]),str(start)+' 步已由 CSP 完成'
    if not steps:return None
    batch=steps[0]
    ops=batch['ops']
    # Partial batch rename. Prove that reversing just the names restores the
    # exact baseline, including every UUID, parent, position and hidden flag.
    if not all(o['op']=='rename' for o in ops):return None
    targets={o['id']:o['name'] for o in ops}
    old=batch.get('names',{})
    if len(targets)!=len(ops) or targets.keys()!=old.keys():return None
    done=set()
    original=[]
    for n in tree['nodes']:
        uid=n['id']
        if uid in targets:
            if n['name']==targets[uid]:done.add(uid)
            elif n['name']!=old[uid]:return None
            n=dict(n,name=old[uid])
        original.append(n)
    if not done or shape(dict(nodes=original))!=draft['base']:return None
    rest=[o for o in ops if o['id'] not in done]
    todo=[]
    if rest:
        todo=[dict(batch,ops=rest,names={o['id']:old[o['id']] for o in rest},
                   label='重命名剩余 '+str(len(rest))+' 项')]
    return dict(draft,base=key,steps=todo+steps[1:]),str(len(done))+' 项名称已在 CSP 中更新'

class Library:
    def __init__(self,path=DB,home=ROOT/'data',cache=CACHE,catalog=CATALOG):
        self.lock=threading.RLock()
        self.path,self.home,self.cache,self.catalog=map(Path,(path,home,cache,catalog))
        self.material,self.paint,self.check_program=MATERIAL,PAINT,Path.is_file
        self.snapshots=snapshots.Manager(self.path,self.home,self.catalog,self.cache)
        self.dfile=self.home/'draft.json'
        self.data=None
        self.stamps=None
        self.params={}
        self.native={}
        self.warnings=[]
        self.revision=''
        self.draft=None
        self.run_state=True
        self.draft_stamp=None
        self.dir_cache=None
        self.retry=0
        self.notice=''
        self.can_launch=False
        self.live_plan=None

    def refresh(self,force=False):
        self.run_state=io.running()
        stamps=tuple(map(io.stamp,(self.path,self.cache,self.catalog,self.dfile)))
        if self.stamps==stamps and not force and (not self.warnings or time.monotonic()<self.retry):
            return False
        if not stamps[0]:raise ValueError('找不到工具库 '+str(self.path))
        data=io.read_stable(self.path)
        live=layout.parse(data)
        if self.dfile.exists():
            draft=json.loads(io.read_stable(self.dfile))
            if draft.get('source')!=str(self.path):raise ValueError('草稿来自另一套工具库，请检查 data 目录')
        else:draft=dict(source=str(self.path),steps=[],redo=[],base='')
        warnings=[]
        ids={n['variant']:n for n in live['nodes'] if n['variant']}
        try:
            with memory(io.read_stable(self.cache)) as c:native=stroke.original(c,ids)
        except (ValueError,OSError,sqlite3.Error):
            native={}
            warnings.append('原生预览暂不可用')
        if self.dir_cache and self.dir_cache[0]==stamps[2]:
            dirs=self.dir_cache[1]
        else:
            dirs={}
            try:
                with memory(io.read_stable(self.catalog)) as m:dirs=stroke.catalog(m)
                self.dir_cache=stamps[2],dirs
            except (ValueError,OSError,sqlite3.Error):
                warnings.append('素材索引暂不可用')
        with memory(data) as c:params=stroke.assemble(c,ids,self.material,dirs)
        for n in ids.values():
            n['native']=n['id'] in native
        self.live,self.data,self.params,self.native,self.draft=live,data,params,native,draft
        display_fields = {'refs', 'native', 'style', 'size', 'unit', 'opacity', 'flow', 'dual',
                          'toolType', 'paintable', 'selectShape', 'gradientStops', 'gradientMixing', 'gradientBrightness'}
        self.meta={n['id']:{k:v for k,v in n.items() if k in display_fields} for n in ids.values()}
        self.warnings=warnings
        self.key=io.sha(data)
        self.layout_key=shape(live)
        self.restore=io.last_backup(self.home,self.path,self.key)
        self.preview_key=io.sha(io.encode([str(self.path),str(self.material),self.key,stamps[1:3]]))[:24]
        self.image.cache_clear()
        stroke.plane.cache_clear()
        self.stamps=stamps
        self.draft_stamp=stamps[3]
        self.retry=time.monotonic()+15
        self.revise()
        if self.conflict:
            match=reconciled(draft,live,self.layout_key)
            if match:
                change,notice=match
                layout.project(data,operations(change['steps']))
                self.archive('matched')
                self.save(change)
                self.notice=notice
        return True

    def revise(self):
        self.revision=io.sha(io.encode([self.preview_key,self.draft,self.warnings]))[:32]
        self.conflict=bool((self.draft['steps'] or self.draft['redo'])
                           and self.draft['base']!=self.layout_key
                           and self.draft['base']!=_legacy_shape(self.live))

    def view(self):
        batches=self.draft['steps']
        if self.conflict or not batches:return self.live
        tree=layout.project(self.data,operations(batches))
        for n in tree['nodes']:n.update(self.meta.get(n['id'],{}))
        return tree

    def state(self,short=False):
        common=dict(rev=self.revision,running=self.run_state,writeBlock=io.write_block(self.path))
        if short:return common
        note,self.notice=self.notice,''
        return dict(**common,**self.view(),steps=self.draft['steps'],redo=len(self.draft['redo']),
                matched=note,launchable=self.can_launch and self.path==DB and self.check_program(self.paint),
                conflict=self.conflict,restore=self.restore[0].parent.name if self.restore else None,
                warnings=self.warnings,preview=self.preview_key,test=self.path!=DB,source=str(self.path))

    def save(self,draft):
        if self.draft_stamp!=io.stamp(self.dfile):
            raise ValueError('草稿被另一个窗口修改，请先刷新')
        io.atomic(self.dfile,io.encode(draft),replace=True)
        self.draft=draft
        self.draft_stamp=io.stamp(self.dfile)
        if self.stamps:self.stamps=(*self.stamps[:3],self.draft_stamp)
        self.revise()

    def archive(self,reason):
        io.atomic(self.home/reason/(io.stamp_name()+'.json'),io.encode(self.draft))

    def command(self,body):
        with self.lock:
            cmd=body['cmd']
            if cmd=='paint_settings':
                # No refresh, reconciliation or writes. Recheck the small settings
                # file even when the tool database revision has not changed.
                response=pressure_profile(self.path.with_name('AdjustPressure.prgr'))
                uid=body.get('uid')
                response['brush']=None
                if (isinstance(uid,str) and uid in self.params
                        and body.get('rev',self.revision)==self.revision):
                    response['brush']=stroke.paint_settings(self.params,uid)
                return response
            if cmd.startswith('snapshot_'):
                response=self.snapshots.command(body)
                if cmd=='snapshot_restore':
                    self.stamps=self.dir_cache=self.live_plan=None
                return response
            if self.snapshots.restoring():
                if cmd=='poll' and self.data is not None:
                    return self.state(True)
                raise ValueError('正在恢复笔刷配置，请稍后再试')
            if cmd in ('commit','restore','launch','native_plan','native_apply') and (self.home/'restore-pending.json').exists():
                raise ValueError('发现未完成的恢复，请先检查保护副本')
            if cmd in ('commit','restore','launch','native_plan','native_apply') and self.snapshots.busy():
                raise ValueError('正在备份或校验，请稍后再试')
            if cmd in ('native_plan','native_apply') and os.name=='nt':
                import ctypes
                if not ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4)):
                    raise ValueError('无法确认屏幕缩放，请使用离线草稿')
            self.refresh(force=cmd in ('refresh','commit','restore','export','rebase'))
            if cmd in ('load','refresh','poll'):
                return self.state(cmd=='poll' and body.get('rev')==self.revision)
            if body.get('rev')!=self.revision:
                if cmd=='native_apply':self.live_plan=None
                raise ValueError('工具库或草稿刚发生变化，请刷新后重试')
            if cmd=='launch':
                if (not self.can_launch or self.path!=DB or not self.check_program(self.paint)
                        or self.paint.is_symlink() or self.run_state):
                    raise ValueError('CSP 正在运行或启动路径不可用')
                subprocess.Popen([str(self.paint)],cwd=str(self.paint.parent),close_fds=True,
                                 stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                self.can_launch=False
                return dict(**self.state(),notice='已请求启动 CSP')
            if cmd in ('native_plan','native_apply'):
                if self.path!=DB or self.path.resolve()!=DB.resolve() or not self.run_state:
                    raise ValueError('仅支持正在运行的 CSP 和当前用户的工具库')
                reason=io.write_block(self.path)
                if reason:
                    self.live_plan=None
                    raise ValueError(reason)
                if cmd=='native_plan':
                    self.live_plan=None
                    self.live_plan=csp_native.prepare(self,self.paint)
                    return csp_native.summary(self.live_plan)
                import native_execute
                return native_execute.execute(self,body,self.paint)
            if cmd in ('commit','restore') and self.run_state:
                raise ValueError('请完全退出 CSP 后再写入或恢复，草稿会保留')
            if cmd in ('commit','restore'):
                io.require_write_access(self.path)
            self.live_plan=None
            steps=self.draft['steps'][:]
            redo=self.draft['redo'][:]
            notice=''
            if self.conflict and cmd not in ('discard','rebase'):
                raise ValueError('CSP 布局已改变，请先核对草稿')
            if cmd=='edit':
                ops=body.get('ops')
                if not isinstance(ops,list) or not 1<=len(ops)<=5000:raise ValueError('操作数量无效')
                steps.append(dict(ops=ops,label=str(body['label'])[:180]))
                redo=[]
            elif cmd=='undo' and steps:redo.append(steps.pop())
            elif cmd=='redo' and redo:steps.append(redo.pop())
            elif cmd=='discard':
                if steps or redo:
                    io.atomic(self.home/'discarded'/(io.stamp_name()+'.json'),io.encode(self.draft))
                steps,redo=[],[]
            elif cmd=='rebase' and self.conflict:
                self.archive('rebased')
                if not steps:raise ValueError('只剩重做记录。请先核对并放弃旧草稿')
                redo=[]
                notice='已在最新布局重新预演，尚未写回'
            elif cmd in ('export','commit','restore'):
                if cmd=='restore':
                    if steps or redo or not self.restore:raise ValueError('需要无草稿和重做记录，且工具库须与上次写入时一致')
                    oldpath,expected=self.restore
                    candidate=io.read_stable(oldpath)
                    if io.sha(candidate)!=expected:raise ValueError('备份文件校验失败')
                else:
                    candidate=layout.apply(self.data,operations(steps))
                    if shape(layout.parse(candidate))!=shape(self.view()):
                        raise ValueError('生成结果与预览不同')
                if cmd=='export':
                    out=self.home/'copies'/io.stamp_name()/self.path.name
                    io.atomic(out,candidate)
                    return dict(**self.state(),result=str(out))
                if body.get('confirm')!=cmd or (cmd=='commit' and not steps):
                    raise ValueError('请先核对变更并确认')
                if steps or redo:self.archive('applied')
                backup=io.install(self.path,self.data,candidate,self.home)
                self.can_launch=True
                try:
                    self.save(dict(source=str(self.path),steps=[],redo=[],base=''))
                    self.refresh(force=True)
                except Exception as exc:
                    self.stamps=None
                    raise ValueError('工具库已写入。草稿清理或刷新失败，请勿重复提交。备份位于 '+backup) from exc
                return dict(**self.state(),result=backup)
            else:raise ValueError('没有可用的操作')
            if len(steps)>1000:raise ValueError('草稿已达 1000 步，请先处理已有草稿')
            tree=layout.project(self.data,operations(steps))
            if cmd=='edit':
                before=self.view()
                if shape(before)==shape(tree):raise ValueError('布局没有变化')
                stamp_batch(steps[-1],before,tree)
            elif cmd=='rebase':
                # The previous checkpoints no longer describe the current base.
                steps=[dict(b,result='',names={}) for b in steps]
                steps[-1]['result']=shape(tree)
            self.save(dict(source=str(self.path),steps=steps,redo=redo,base=self.layout_key))
            return dict(**self.state(),notice=notice)

    @lru_cache(maxsize=1800)
    def image(self,version,uid,slot=-1,index=0):
        if version!=self.preview_key:raise ValueError('预览已过期')
        if slot==-1:
            if uid in self.native:return self.native[uid]
            return stroke.preview(self.params[uid])
        if not 0<=slot<=3 or not 0<=index<4096:raise ValueError('素材下标无效')
        p=self.params[uid]['active'][slot][index]
        return stroke.png(stroke.Image.fromarray(stroke.readref(p)))
