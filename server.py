"""Single-user loopback transport. Only the updater contacts external release sources."""
import json, os, secrets, sys, re, threading, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from library import Library, ROOT
from preferences import Preferences, choose_file
import brushworkshop
import i18n
from safeio import encode
from updater import Manager as UpdateManager, distribution, VERSION

ASSETS={'':'text/html; charset=utf-8','app.js':'text/javascript; charset=utf-8',
        'app.css':'text/css; charset=utf-8','mark.svg':'image/svg+xml'}
PICTURE=re.compile(r'img/([a-f0-9]{24})/([a-f0-9]{32})(?:/([0-3])/(\d{1,4}))?')
CREATOR_URL='https://space.bilibili.com/24340298'

# On Windows a customised dynamic port range can include ports that
# WebView2 and Chromium refuse even on loopback (Fetch: port blocking).
BROWSER_BLOCKED_PORTS=frozenset((1719,1720,1723,2049,3659,4045,4190,5060,5061,6000,
                                 6566,6665,6666,6667,6668,6669,6679,6697,10080))

class LocalHTTP(ThreadingHTTPServer):
    request_queue_size=32
    allow_reuse_address=False
    def __init__(self,lib,marker=None,preferences=None):
        self.lib=lib
        self.preferences=preferences or Preferences(lib.home,lib)
        self.workshop=brushworkshop.Workshop(lib,lib.material)
        self.updates=UpdateManager(lib.home,marker)
        self.prefix='/'+secrets.token_urlsafe(32)+'/'
        self.draw=threading.Semaphore(2)
        for _ in range(12):
            super().__init__(('127.0.0.1',0),Handler)
            if self.server_port>=1024 and self.server_port not in BROWSER_BLOCKED_PORTS:
                break
            self.server_close()
        else:
            raise OSError('无法分配浏览器可用的本地端口')
        self.host='127.0.0.1:'+str(self.server_port)
        self.url='http://'+self.host+self.prefix
        if marker:self.updates.start()

    def active_lang(self):
        return i18n.normalize_lang(self.preferences.values.get('lang', i18n.DEFAULT_LANG))

    def _dispatch(self,body):
        cmd=body['cmd']
        if cmd.startswith('update_') and cmd!='update_install':
            return self.updates.command(body)
        if cmd=='settings_browse':
            lang=body.get('lang') if body.get('lang') in i18n.LANGUAGES else self.active_lang()
            return choose_file(body.get('key'),lang)
        if cmd=='settings_creator':
            # WebView2 blocks new windows. Never use a client-provided URL here.
            try:
                os.startfile(CREATOR_URL)
            except OSError as err:
                raise ValueError('无法打开默认浏览器，请访问 '+CREATOR_URL) from err
            return {}
        with self.lib.lock:
            if self.updates.phase=='installing':
                raise ValueError('正在更新并重启管理器')
            if cmd=='settings':
                if body.get('detect'):self.preferences.detect()
                return dict(self.preferences.info(self.lib),creatorUrl=CREATOR_URL,current=VERSION)
            if cmd=='settings_reveal':
                return self.preferences.reveal(self.lib,body.get('key'))
            if cmd=='settings_save':
                result=self.preferences.save(self,body)
                if result['changed']:
                    self.workshop.material_root=self.lib.material
                    result['library']=self.lib.state()
                return result
            if cmd=='update_install':
                if self.lib.snapshots.busy() or (self.lib.home/'restore-pending.json').exists():
                    raise ValueError('请先完成备份、校验或恢复')
                return self.updates.command(body)
            if cmd.startswith('workshop_'):
                if self.lib.snapshots.restoring():
                    raise ValueError('正在恢复笔刷配置，请稍后再试')
                if body.get('rev',self.lib.revision)!=self.lib.revision:
                    raise ValueError('工具库刚发生变化，请刷新后重试')
                return self.workshop.command(body)
            return self.lib.command(body)

    def command(self,body):
        if not isinstance(body,dict) or not isinstance(body.get('cmd'),str):
            raise ValueError('请求格式无效')
        result=self._dispatch(body)
        return i18n.localize_response(body['cmd'],result,self.active_lang())

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def reply(self,data=b'',mime='application/json; charset=utf-8',code=200):
        try:
            self.send_response(code)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','private, max-age=1800' if mime=='image/png' else 'no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cross-Origin-Resource-Policy','same-origin')
            self.send_header('Content-Security-Policy',"default-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(data)
        except (ConnectionError,TimeoutError):pass

    def route(self):
        path=urlsplit(self.path).path
        if self.headers.get('Host')==self.server.host and path.startswith(self.server.prefix):
            return path[len(self.server.prefix):]
        return None

    def do_GET(self):
        resource=self.route()
        if resource in ASSETS:
            data=(ROOT/'ui'/(resource or 'index.html')).read_bytes()
            if not resource:
                # Only validated enum/boolean values go into the initial page.
                prefs=self.server.preferences
                values=prefs.values
                lang=self.server.active_lang()
                attrs=('lang="%s" data-theme="%s" data-follow="%d" data-config-error="%d" data-lang="%s"' %
                       (lang,values['theme'],values['follow'],bool(prefs.warning),lang))
                if b'<html lang="zh-CN">' in data:
                    data=data.replace(b'<html lang="zh-CN">',b'<html '+attrs.encode('ascii')+b'>',1)
                else:
                    fallback=('data-theme="%s" data-follow="%d" data-config-error="%d" data-lang="%s"' %
                              (values['theme'],values['follow'],bool(prefs.warning),lang))
                    data=data.replace(b'<html ',b'<html '+fallback.encode('ascii')+b' ',1)
            return self.reply(data,ASSETS[resource])
        if resource=='i18n-boot.js':
            return self.reply(i18n.boot_script(self.server.active_lang()),'text/javascript; charset=utf-8')
        if resource in i18n.ASSETS:
            path=i18n.ROOT/resource
            if not path.is_file():
                return self.reply(code=404)
            return self.reply(path.read_bytes(),i18n.ASSETS[resource])
        if resource in brushworkshop.ASSETS:
            return self.reply((brushworkshop.ROOT/resource).read_bytes(),brushworkshop.ASSETS[resource])
        preview=re.fullmatch(r'workshop-image/([a-f0-9]{32})',resource or '')
        if preview:
            try:
                with self.server.lib.lock:
                    png=self.server.workshop.image(preview[1])
                return self.reply(png,'image/png')
            except KeyError:
                return self.reply(code=404)
        m=PICTURE.fullmatch(resource or '')
        if m:
            try:
                version,uid,slot,index=m.groups()
                with self.server.draw:
                    png=self.server.lib.image(version,uid,int(slot or -1),int(index or 0))
                return self.reply(png,'image/png')
            except Exception:
                return self.reply(code=404)
        self.reply(code=404)

    def do_POST(self):
        route=self.route()
        mime={'api':'application/json','workshop-import':'application/octet-stream'}.get(route)
        if (not mime or self.headers.get('Origin')!='http://'+self.server.host
            or self.headers.get('Content-Type')!=mime or self.headers.get('X-Brush')!='1'
            or self.headers.get('Transfer-Encoding')):
            return self.reply(code=403)
        lang=self.server.active_lang()
        try:
            size=int(self.headers.get('Content-Length','0'))
            if route=='workshop-import':
                if not 0<size<=brushworkshop.sut.MAX_FILE:
                    raise ValueError(f'单个笔刷文件最大为 {brushworkshop.sut.MAX_FILE // brushworkshop.sut.MIB} MiB')
                with self.server.draw:
                    data=self.rfile.read(size)
                    if len(data)!=size:raise ValueError('文件传输不完整')
                    with self.server.lib.lock:
                        if self.server.updates.phase=='installing' or self.server.lib.snapshots.restoring():
                            raise ValueError('正在更新或恢复，请稍后再试')
                        result=self.server.workshop.import_file(data)
                return self.reply(encode(result))
            if not 0<size<=4200000:raise ValueError('请求大小无效')
            body=json.loads(self.rfile.read(size))
            if isinstance(body,dict):
                cmd=body.get('cmd')
                if cmd=='settings_save' and isinstance(body.get('settings'),dict) and body['settings'].get('lang') in i18n.LANGUAGES:
                    lang=body['settings']['lang']
                elif cmd=='settings_browse' and body.get('lang') in i18n.LANGUAGES:
                    lang=body['lang']
            result=self.server.command(body)
            self.reply(encode(result))
            if body['cmd']=='update_install' and result['phase']=='installing':
                print('restart-for-update',flush=True)
        except (OSError,ValueError) as err:
            self.reply(encode({'error':i18n.localize_backend(str(err),lang)}),code=409)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            self.reply(encode({'error':i18n.localize_backend('操作未完成，请检查工具库、素材索引或草稿格式',lang)}),code=500)

def start(lib,marker=None,preferences=None):
    server=LocalHTTP(lib,marker,preferences)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server

if __name__=='__main__':
    preferences=Preferences(distribution()[1]/'data')
    lib=preferences.open_library()
    marker=sys.argv[2] if len(sys.argv)==3 and sys.argv[1]=='--launcher' else None
    server=start(lib,marker,preferences)
    print(server.url,flush=True)
    try:
        if '--console' in sys.argv:threading.Event().wait()
        else:sys.stdin.readline()
    finally:
        server.shutdown()
        with lib.lock:
            server.updates.shutdown()
            lib.snapshots.shutdown()
            server.server_close()
