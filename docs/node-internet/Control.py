"""Loopback-only supervisor. The browser never chooses a path, process or network."""
import argparse, http.server, json, re, subprocess, sys, threading, webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parent

class Session:
    def __init__(self, command):
        self.command=command
        self.child=None
        self.last=None
        self.lock=threading.RLock()
    def start(self):
        with self.lock:
            if self.child and self.child.poll() is None: return
            self.last=None
            self.child=subprocess.Popen(self.command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            threading.Thread(target=self.observe,args=(self.child,),daemon=True).start()
    def observe(self,child):
        while True:
            line=child.stdout.readline(65537)
            if not line or len(line)>65536 or not line.endswith(b'\n'):break
            try:
                report=json.loads(line)
                if report.get('schema')!='omega.native.follower.v1' or report.get('signing') is not False: break
            except (ValueError,AttributeError):break
            with self.lock:
                if self.child is not child:return
                self.last=report
        if child.poll() is None:
            try:child.wait(2)
            except subprocess.TimeoutExpired:child.terminate()
    def stop(self):
        with self.lock:
            if self.child and self.child.poll() is None:
                self.child.terminate()
                try:self.child.wait(8)
                except subprocess.TimeoutExpired:self.child.kill();self.child.wait()
            self.child=None
            self.last=None
    def state(self):
        with self.lock:
            return dict(schema='omega.local.v1',running=bool(self.child and self.child.poll() is None),
                        report=self.last,permissions=['start','pause','retry'],signing=False)

def controller(session,page):
    class Handler(http.server.BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(4)
        def log_message(self,*args):pass
        def reply(self,code,body=b'',mime='application/json'):
            self.send_response(code)
            for k,v in [('Content-Type',mime),('Content-Length',str(len(body))),('Cache-Control','no-store'),
                        ('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),
                        ('Cross-Origin-Resource-Policy','same-origin'),('Content-Security-Policy',"frame-ancestors 'none'"),
                        ('X-Frame-Options','DENY'),('Connection','close')]:
                self.send_header(k,v)
            self.end_headers()
            self.wfile.write(body)
        def dispatch(self):
            authority='127.0.0.1:'+str(self.server.server_port)
            if self.headers.get_all('Host')!=[authority]:return self.reply(403)
            if self.command=='GET' and self.path=='/':return self.reply(200,page,'text/html; charset=utf-8')
            if self.headers.get('X-Omega-Local')!='1' or self.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
                return self.reply(403)
            if self.command=='POST':
                if self.headers.get_all('Origin')!=['http://'+authority] or self.headers.get('Content-Length')!='0' or 'Transfer-Encoding' in self.headers:
                    return self.reply(403)
                if self.path not in ('/v1/start','/v1/pause','/v1/retry'):return self.reply(404)
                if self.path!='/v1/start':session.stop()
                if self.path!='/v1/pause':session.start()
            elif self.path!='/v1/status':return self.reply(404)
            self.reply(200,json.dumps(session.state(),allow_nan=False).encode())
        do_GET=do_POST=dispatch
    return http.server.HTTPServer(('127.0.0.1',0),Handler)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('install',type=Path)
    parser.add_argument('settings',type=Path)
    parser.add_argument('pin')
    parser.add_argument('data',type=Path)
    parser.add_argument('--receipt')
    parser.add_argument('--loopback',action='store_true',help='only for the disposable test fixture')
    parser.add_argument('--no-browser',action='store_true')
    a=parser.parse_args()
    if not re.fullmatch('[0-9a-f]{64}',a.pin) or (a.receipt and not re.fullmatch('[0-9a-f]{64}',a.receipt)):
        parser.error('Expected 64 hex digits / 64 chiffres hexadécimaux requis')
    launch=a.install.resolve()/'launch.py'
    if not launch.is_file() or not a.settings.is_file():parser.error('Missing installation or profile / Installation ou profil absent')
    cmd=[sys.executable,'-IB',str(launch),'watch',str(a.settings.resolve()),a.pin,str(a.data.absolute())]
    if a.receipt:cmd+=['--receipt',a.receipt]
    if a.loopback:cmd+=['--loopback']
    session=Session(cmd)
    with controller(session,(ROOT/'Console.html').read_bytes()) as server:
        url='http://127.0.0.1:'+str(server.server_port)+'/'
        print(json.dumps(dict(local=url,signing=False)),flush=True)
        try:
            session.start()
            if not a.no_browser:webbrowser.open(url)
            server.serve_forever()
        except KeyboardInterrupt:pass
        finally:session.stop()

if __name__=='__main__':main()
