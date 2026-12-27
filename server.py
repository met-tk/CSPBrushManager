"""Single-user loopback transport. Only the updater contacts external release sources."""
import json, secrets, sys, re, threading, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from library import Library, ROOT
from safeio import encode
from updater import Manager as UpdateManager, distribution

ASSETS={'':'text/html; charset=utf-8','app.js':'text/javascript; charset=utf-8',
        'app.css':'text/css; charset=utf-8','mark.svg':'image/svg+xml'}
PICTURE=re.compile(r'img/([a-f0-9]{24})/([a-f0-9]{32})(?:/([0-3])/(\d{1,4}))?')

class LocalHTTP(ThreadingHTTPServer):
    request_queue_size=32
    allow_reuse_address=False
    def __init__(self,lib,marker=None):
        self.lib=lib
        self.updates=UpdateManager(lib.home,marker)
        self.prefix='/'+secrets.token_urlsafe(32)+'/'
        self.draw=threading.Semaphore(2)
        super().__init__(('127.0.0.1',0),Handler)
        self.host='127.0.0.1:'+str(self.server_port)
        self.url='http://'+self.host+self.prefix
        if marker:self.updates.start()

    def command(self,body):
        if not isinstance(body,dict) or not isinstance(body.get('cmd'),str):
            raise ValueError('请求格式无效')
        cmd=body['cmd']
        if cmd.startswith('update_') and cmd!='update_install':
            return self.updates.command(body)
        with self.lib.lock:
            if self.updates.phase=='installing':
                raise ValueError('正在更新并重启管理器')
            if cmd=='update_install':
                if self.lib.snapshots.busy() or (self.lib.home/'restore-pending.json').exists():
                    raise ValueError('请先完成备份、校验或恢复')
                return self.updates.command(body)
            return self.lib.command(body)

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
            return self.reply((ROOT/'ui'/(resource or 'index.html')).read_bytes(),ASSETS[resource])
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
        if (self.route()!='api' or self.headers.get('Origin')!='http://'+self.server.host
            or self.headers.get('Content-Type')!='application/json' or self.headers.get('X-Brush')!='1'):
            return self.reply(code=403)
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4200000:raise ValueError('请求大小无效')
            body=json.loads(self.rfile.read(size))
            result=self.server.command(body)
            self.reply(encode(result))
            if body['cmd']=='update_install' and result['phase']=='installing':
                print('restart-for-update',flush=True)
        except (OSError,ValueError) as err:self.reply(encode({'error':str(err)}),code=409)
        except Exception:
            traceback.print_exc(file=sys.stderr)
            self.reply(encode({'error':'操作未完成，请检查工具库、素材索引或草稿格式'}),code=500)

def start(lib,marker=None):
    server=LocalHTTP(lib,marker)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server

if __name__=='__main__':
    lib=Library(home=distribution()[1]/'data')
    marker=sys.argv[2] if len(sys.argv)==3 and sys.argv[1]=='--launcher' else None
    server=start(lib,marker)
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
