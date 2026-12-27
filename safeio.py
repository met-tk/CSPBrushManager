"""Strict snapshot I/O. No on-disk SQLite connections or shared live writers."""
from contextlib import contextmanager
import os, ctypes, hashlib, json, secrets
from pathlib import Path
from datetime import datetime
from ctypes import wintypes as win

import layout

def sha(data):
    return hashlib.sha256(data).hexdigest()

def _snapshot_pids(matches=None):
    """Return every CSP process, including instances with no desktop window."""
    if os.name!='nt':raise OSError('需要 Windows 进程快照')
    class Process(ctypes.Structure):
        _fields_=[('size',win.DWORD),('usage',win.DWORD),('pid',win.DWORD),
            ('heap',ctypes.c_size_t),('module',win.DWORD),('threads',win.DWORD),
            ('parent',win.DWORD),('priority',win.LONG),('flags',win.DWORD),('name',win.WCHAR*260)]
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateToolhelp32Snapshot.restype=win.HANDLE
    h=k.CreateToolhelp32Snapshot(2,0)
    if not h or h==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        found=set()
        info=Process()
        info.size=ctypes.sizeof(info)
        if not k.Process32FirstW(win.HANDLE(h),ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        while True:
            if (matches or _is_paint)(info.name):found.add(info.pid)
            if not k.Process32NextW(win.HANDLE(h),ctypes.byref(info)):
                error=ctypes.get_last_error()
                if error!=18:raise ctypes.WinError(error)
                return found
    finally:
        k.CloseHandle(win.HANDLE(h))

def _snapshot_running():
    return bool(_snapshot_pids())

def _is_paint(name):
    key=''.join(name.casefold().split())
    return key.startswith('clipstudiopaint') and key.endswith('.exe')

# Some machines expose only a subset of the desktop's processes through
# Toolhelp. Check window owners separately, including hidden/minimized windows.
# Remember an observed PID until it exits, even if it closes its windows first.
_seen_paint=set()

def _paint_window_pids(images=None):
    u=ctypes.WinDLL('user32',use_last_error=True)
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    owners=set(_seen_paint)
    callback=ctypes.WINFUNCTYPE(win.BOOL,win.HWND,win.LPARAM)
    u.GetWindowThreadProcessId.argtypes=(win.HWND,ctypes.POINTER(win.DWORD))
    u.EnumWindows.argtypes=(callback,win.LPARAM)

    @callback
    def collect(hwnd,_):
        pid=win.DWORD()
        if u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid)):
            owners.add(pid.value)
        return True

    if not u.EnumWindows(collect,0):
        raise ctypes.WinError(ctypes.get_last_error())
    k.OpenProcess.argtypes=(win.DWORD,win.BOOL,win.DWORD)
    k.OpenProcess.restype=win.HANDLE
    k.QueryFullProcessImageNameW.argtypes=(win.HANDLE,win.DWORD,win.LPWSTR,ctypes.POINTER(win.DWORD))
    k.CloseHandle.argtypes=(win.HANDLE,)
    image=ctypes.create_unicode_buffer(32768)
    checked=False
    found=set()
    for pid in owners:
        h=k.OpenProcess(0x1000,False,pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            if pid in _seen_paint:
                if ctypes.get_last_error()!=87: # ERROR_INVALID_PARAMETER means the PID is gone.
                    raise ctypes.WinError(ctypes.get_last_error())
                _seen_paint.discard(pid)
            continue
        try:
            n=win.DWORD(len(image))
            if not k.QueryFullProcessImageNameW(h,0,image,ctypes.byref(n)):
                if pid in _seen_paint:
                    raise ctypes.WinError(ctypes.get_last_error())
                continue
            checked=True
            if _is_paint(os.path.basename(image.value)):
                if images is not None:images.add(Path(image.value))
                _seen_paint.add(pid)
                found.add(pid)
            else:
                _seen_paint.discard(pid)
        finally:
            k.CloseHandle(h)
    if not checked:raise OSError('无法确认窗口所属进程')
    return found

def _paint_windows_running():
    return bool(_paint_window_pids())

def running():
    """Treat an unavailable or failed detection path as unsafe for writing."""
    if os.name!='nt':
        return True
    try:
        return _snapshot_running() or _paint_windows_running()
    except OSError:
        return True

def integrity_rid():
    """Query the current process only. No impersonation or token changes."""
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    a=ctypes.WinDLL('advapi32',use_last_error=True)
    k.GetCurrentProcess.restype=win.HANDLE
    a.OpenProcessToken.argtypes=(win.HANDLE,win.DWORD,ctypes.POINTER(win.HANDLE))
    a.GetTokenInformation.argtypes=(win.HANDLE,ctypes.c_int,win.LPVOID,win.DWORD,ctypes.POINTER(win.DWORD))
    a.GetSidSubAuthorityCount.argtypes=(win.LPVOID,)
    a.GetSidSubAuthorityCount.restype=ctypes.POINTER(ctypes.c_ubyte)
    a.GetSidSubAuthority.argtypes=(win.LPVOID,win.DWORD)
    a.GetSidSubAuthority.restype=ctypes.POINTER(win.DWORD)
    token=win.HANDLE()
    if not a.OpenProcessToken(k.GetCurrentProcess(),8,ctypes.byref(token)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        needed=win.DWORD()
        a.GetTokenInformation(token,25,None,0,ctypes.byref(needed))  # TokenIntegrityLevel
        if not 0 < needed.value <= 65536:
            raise OSError('无法读取运行权限')
        buf=ctypes.create_string_buffer(needed.value)
        if not a.GetTokenInformation(token,25,buf,len(buf),ctypes.byref(needed)):
            raise ctypes.WinError(ctypes.get_last_error())
        sid=ctypes.c_void_p.from_buffer(buf).value
        if not sid:
            raise OSError('无法识别完整性级别')
        count=a.GetSidSubAuthorityCount(sid)[0]
        if not count:
            raise OSError('无法识别完整性级别')
        return a.GetSidSubAuthority(sid,count-1)[0]
    finally:
        k.CloseHandle(token)

def _query_add_file(folder):
    # OPEN_EXISTING on the directory, FILE_ADD_FILE, full sharing, no
    # CREATE/DELETE disposition. This check never creates even a probe file.
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateFileW.argtypes=(win.LPCWSTR,win.DWORD,win.DWORD,win.LPVOID,win.DWORD,win.DWORD,win.HANDLE)
    k.CreateFileW.restype=win.HANDLE
    h=k.CreateFileW(str(folder),2,7,None,3,0x02000000,None)
    if not h or h==ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    k.CloseHandle(win.HANDLE(h))

def write_block(db):
    """Check access independently of os.access. A pass never authorizes a write."""
    if os.name!='nt':
        return '仅支持 Windows。'
    try:
        if any(p.is_symlink() or p.is_junction() for p in (db,*db.parents)):
            return '工具库路径包含链接，已停用应用和恢复。'
        _query_add_file(db.parent)
        return ''
    except OSError as exc:
        code=getattr(exc,'winerror',None)
        if code==5 or isinstance(exc,PermissionError):
            try:
                if integrity_rid() < 0x2000:
                    return ('管理器以低完整性运行，Windows 不允许写入工具目录。'
                            '请关闭管理器，再从 Windows 资源管理器打开项目目录中的 CSPBrushManager.exe。')
            except OSError:
                pass
            return 'Windows 拒绝在工具目录创建文件。请检查目录权限或安全软件的拦截记录。'
        return '无法确认工具目录的写入权限，已停止操作。' + (f' Windows {code}' if code else '')

def require_write_access(db):
    reason=write_block(db)
    if reason:
        raise ValueError(reason)

def guard(path):
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise ValueError('找不到普通文件 '+path.name)
    if any(Path(str(path)+s).exists() for s in ('-journal','-wal','-shm')):
        raise ValueError('CSP 正在保存数据，稍后会自动重试')

def stamp(path):
    try:
        st=path.stat()
        return (st.st_mtime_ns,st.st_size,st.st_ino)
    except OSError:
        return None

def read_stable(path):
    guard(path)
    t=stamp(path)
    blob=path.read_bytes()
    if not blob or t!=stamp(path) or blob!=path.read_bytes():
        raise ValueError('工具库正在更新，请稍后重试')
    guard(path)
    return blob

@contextmanager
def guarded_input(path):
    if os.name!='nt':
        raise ValueError('此版本仅支持 Windows')
    import msvcrt
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    k.CreateFileW.argtypes=(win.LPCWSTR,win.DWORD,win.DWORD,win.LPVOID,win.DWORD,win.DWORD,win.HANDLE)
    k.CreateFileW.restype=win.HANDLE
    # FILE_SHARE_DELETE allows the final atomic rename but denies concurrent readers and writers.
    h=k.CreateFileW(str(path),0x80000000,4,None,3,0,None)
    if h==ctypes.c_void_p(-1).value:
        raise ValueError('工具库被占用，未写入。请退出 CSP 并稍后重试')
    with os.fdopen(msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY),'rb') as f:
        yield f

def _replace_guarded(source, target):
    """Rename atomically while our verified handle still blocks other readers/writers.

    On Windows os.replace fails if we still hold the destination open. FileRenameInfoEx
    permits replacing the name while the old handle remains valid (Windows 10 1709+).
    Do not fall back to dropping protection on unsupported filesystems.
    """
    name = str(target.absolute())
    byte_count = len(name.encode('utf-16le'))
    class Rename(ctypes.Structure):
        _fields_ = [('flags', win.DWORD), ('root', win.HANDLE), ('length', win.DWORD),
                    ('name', win.WCHAR * (byte_count // 2 + 1))]
    info = Rename(3, None, byte_count, name)  # REPLACE_IF_EXISTS | POSIX_SEMANTICS
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.argtypes = (win.LPCWSTR, win.DWORD, win.DWORD, win.LPVOID, win.DWORD, win.DWORD, win.HANDLE)
    k.CreateFileW.restype = win.HANDLE
    k.SetFileInformationByHandle.argtypes = (win.HANDLE, win.DWORD, win.LPVOID, win.DWORD)
    k.SetFileInformationByHandle.restype = win.BOOL
    h = k.CreateFileW(str(source), 0x10000, 0, None, 3, 0, None)  # DELETE, OPEN_EXISTING
    if h == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not k.SetFileInformationByHandle(h, 22, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        k.CloseHandle(win.HANDLE(h))

def new_temp(directory):
    """Create a private sibling or fail immediately on access denial.

    On Windows tempfile.mkstemp may retry PermissionError up to TMP_MAX
    times when os.access claims a protected directory is writable. Only
    real name collisions warrant retries. Never truncate an existing file.
    """
    directory = Path(directory)
    flags = (os.O_RDWR | os.O_CREAT | os.O_EXCL | getattr(os,'O_BINARY',0)
             | getattr(os,'O_NOINHERIT',0) | getattr(os,'O_NOFOLLOW',0))
    for _ in range(8):
        candidate = directory / ('.brush-' + secrets.token_hex(16) + '.tmp')
        try:
            return os.open(candidate,flags,0o600),candidate
        except FileExistsError:
            continue
        except PermissionError as exc:
            raise ValueError('无法在以下目录创建临时文件，系统拒绝访问。未替换目标文件。'
                             + str(directory)) from exc
    raise ValueError('临时文件名称连续冲突，已停止。未替换目标文件。')

def atomic(path,blob,*,replace=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=new_temp(path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        if Path(tmp).read_bytes()!=blob:raise ValueError('文件校验失败')
        if replace:os.replace(tmp,path)
        else:os.rename(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

def encode(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()

def stamp_name():
    return datetime.now().strftime('%Y%m%d-%H%M%S-%f')

def ensure_closed():
    if running():raise ValueError('请完全退出 CLIP STUDIO PAINT 后再写入，草稿会保留')

def install(db,old,new,home):
    """Back up the complete original before replacing a closed library."""
    ensure_closed()
    guard(db)
    require_write_access(db)
    if any(p.is_symlink() or p.is_junction() for p in db.parents):
        raise ValueError('工具库目录使用了链接，已停止写入')
    if old==new:raise ValueError('布局没有变化，无需写入')
    if read_stable(db)!=old:raise ValueError('工具库已发生改变，未覆盖')
    for blob in (old,new):
        if layout.parse(blob)['version']!=145:raise ValueError('只允许向已验证的 145 版工具库写入')
    dest=home/'backups'/stamp_name()
    dest.mkdir(parents=True,exist_ok=False)
    backup=dest/db.name
    atomic(backup,old)
    # An attempt that stops on a stale source or sharing violation must not be
    # offered later as a successful, reversible write.
    pending=dest/'pending.json'
    atomic(pending,encode(dict(before=sha(old),after=sha(new),source=str(db))))
    try:
        fd,tmp=new_temp(db.parent)
    except (OSError,ValueError) as exc:
        raise ValueError(f'写入未开始，工具库未替换，草稿已保留。{exc} 备份位于 {backup}') from exc
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        if Path(tmp).read_bytes()!=new:raise ValueError('新文件校验失败')
        guard(db)
        with guarded_input(db) as f:
            if f.read()!=old:
                raise ValueError('工具库已发生改变，未覆盖')
            ensure_closed()
            guard(db)
            inode=os.fstat(f.fileno()).st_ino
            if not inode or inode!=db.stat().st_ino:
                raise ValueError('工具库文件已被替换，未覆盖')
            _replace_guarded(tmp,db)
        if sha(db.read_bytes())!=sha(new):
            raise ValueError('替换后文件发生变化，请检查备份 '+str(backup))
        try:
            pending.rename(dest/'record.json')
        except OSError as exc:
            raise ValueError('工具库已写入，备份记录未完成。原始文件保存在 '+str(backup)) from exc
        return str(backup)
    finally:
        Path(tmp).unlink(missing_ok=True)

def last_backup(home,db,key):
    for rec in sorted((home/'backups').glob('*/record.json'),reverse=True):
        try:
            j=json.loads(rec.read_bytes())
            if j['source']==str(db) and j['after']==key:
                return rec.parent/db.name,j['before']
        except (OSError,ValueError,KeyError,TypeError):pass
    return None
