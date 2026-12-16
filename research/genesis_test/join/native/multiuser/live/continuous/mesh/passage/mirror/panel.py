"""Private loopback dashboard. Only an operator-selected policy may start a mirror."""
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import signal
import stat
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from time import monotonic

HERE=Path(__file__).resolve().parent
ORIGIN='http://127.0.0.1:18741'
LIMIT=2**53-1

def require(ok):
    if not ok:
        raise ValueError('Invalid local mirror configuration')

def settings(v):
    require(type(v) is dict and set(v)=={'enabled','disk','traffic','through'})
    require(type(v['enabled']) is bool)
    for key in ('disk','traffic','through'):
        require(type(v[key]) is int and (0 if key=='through' else 1)<=v[key]<=LIMIT)
    return v

def atomic(path,b):
    tmp=path.with_name('.'+path.name+'-'+secrets.token_hex(8))
    with tmp.open('xb') as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

class Control:
    def __init__(self,root,approval):
        require(re.fullmatch('[0-9a-f]{64}',approval) or approval=='off')
        self.root,self.approval=root,approval
        self.key=secrets.token_urlsafe(32)
        self.path=root/'settings.json'
        self.prefs=settings(json.loads(self.path.read_bytes())) if self.path.exists() else dict(
            enabled=False,disk=512*2**20,traffic=1024*2**20,through=0)
        self.proc=None
        self.next=0
        self.retry=15
        self.status=dict(phase='off',serving=False)
        self.last=None

    def stop(self):
        if self.proc:
            pid=self.proc.pid
            if self.proc.poll() is None:
                try:
                    os.killpg(pid,signal.SIGTERM)
                    self.proc.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    os.killpg(pid,signal.SIGKILL)
                    self.proc.wait()
                except ProcessLookupError:
                    self.proc.wait()
            self.proc.stdout.close()
            self.proc=None
        self.status=dict(phase='off',serving=False)
        self.next=0

    def change(self,v):
        settings(v)
        require(not v['enabled'] or self.view()['authorized'])
        if (self.root/'ipfs/custody.sqlite').exists():
            require(v['through']==self.prefs['through'])
        require(not v['enabled'] or v['disk']>=self.status.get('disk',0))
        if v==self.prefs:
            return
        atomic(self.path,json.dumps(v).encode())
        self.stop()
        self.prefs=v
        self.retry=15
        self.tick()

    def tick(self):
        if self.approval=='off' or not self.prefs['enabled']:
            return
        if not self.proc and monotonic()>=self.next:
            self.status=dict(phase='replay',serving=False)
            self.proc=subprocess.Popen(['node',HERE/'mirror.mjs',self.root,self.approval],
                                       stdout=subprocess.PIPE,start_new_session=True,bufsize=0)
            self.last=monotonic()
        if not self.proc:
            return
        with selectors.DefaultSelector() as sel:
            sel.register(self.proc.stdout,selectors.EVENT_READ)
            while sel.select(0):
                line=self.proc.stdout.readline(4096)
                if not line:
                    break
                info=json.loads(line)
                require(info.get('writes') is False)
                self.status=info
                self.last=monotonic()
                if info.get('serving'):
                    self.retry=15
        if self.proc.poll() is not None or monotonic()-self.last>120:
            state=self.status.get('phase')
            self.stop()
            self.status=dict(phase=state if state in ('traffic','disk') else 'paused',serving=False)
            self.next=monotonic()+self.retry
            self.retry=min(self.retry*2,300)

    def view(self):
        data=self.status
        if self.last and monotonic()-self.last>15 and self.proc:
            data=dict(phase='paused',serving=False)
        files=('pins.json','target.json','trust.json','placement.json','policy.json','transport.key')
        ready=all((self.root/name).is_file() and not (self.root/name).is_symlink() for name in files)
        volume=os.statvfs(self.root)
        return dict(settings=self.prefs,authorized=self.approval!='off' and ready,status=data,
                    filesPresent=ready,free=volume.f_bavail*volume.f_frsize,
                    fixed=(self.root/'ipfs/custody.sqlite').exists())

class Panel(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def setup(self):
        super().setup()
        self.connection.settimeout(4)

    def respond(self,code,body=b'',kind='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        ctl=self.server.control
        if self.headers.get('Host')!=ORIGIN[7:]:
            return self.respond(403)
        if self.command=='GET' and self.path in ('/','/panel.js'):
            html=self.path=='/'
            return self.respond(200,(HERE/('index.html' if html else 'panel.js')).read_bytes(),
                                ('text/html' if html else 'text/javascript')+'; charset=utf-8')
        key=self.headers.get('X-Local-Control','')
        if self.path!='/state' or not key.isascii() or not secrets.compare_digest(key,ctl.key):
            return self.respond(403)
        if self.command=='POST':
            if self.headers.get('Origin')!=ORIGIN or self.headers.get('Content-Type')!='application/json':
                return self.respond(403)
            try:
                size=int(self.headers.get('Content-Length','0'))
                require(0<size<=512)
                ctl.change(json.loads(self.rfile.read(size)))
            except (TypeError,ValueError,RecursionError,OSError):
                return self.respond(409)
        self.respond(200,json.dumps(ctl.view()).encode())
    do_POST=do_GET

def main(root,approval):
    os.umask(0o077)
    require(root==root.resolve() and root.is_absolute() and not root.is_relative_to(HERE))
    for d in (root,root/'ipfs',root/'work',root/'routes',root/'run'):
        d.mkdir(mode=0o700,exist_ok=True)
        s=d.lstat()
        require(stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid() and not s.st_mode&0o077)
    fd=os.open(root,os.O_DIRECTORY)
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    c=Control(root,approval)
    def stop(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop)
    with HTTPServer(('127.0.0.1',18741),Panel) as server:
        server.control=c
        server.timeout=.5
        url=root/'dashboard.url'
        atomic(url,(ORIGIN+'/#'+c.key+'\n').encode())
        print('Local / Local seulement ·',url,flush=True)
        try:
            while True:
                c.tick()
                server.handle_request()
        finally:
            c.stop()
            url.unlink(missing_ok=True)

if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2])
