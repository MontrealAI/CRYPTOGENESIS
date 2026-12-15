"""Explicit local-only TEST observer console. No validator voting or key import. Separate standby opt-in."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import webbrowser

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import control as ctl
import gateway
from engine import Node, connect, data, keyless, private, read, require


class Console:
    def __init__(self,peer,standby=None):
        self.joining=None
        self.standby=standby
        self.move=None
        self.peer=['--peer',*peer] if peer else []

    def run(self,*args,home=ctl.HOME):
        result=subprocess.run([sys.executable,'-IB',ROOT/'control.py',*args],cwd=ROOT,
            env=dict(os.environ,OMEGA_HOME=str(home)),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,check=True,text=True)
        return result.stdout

    def backup(self):
        # Offline copy, verified independently in a new private directory.
        # Never write over the source, activate a new writer or accept paths from HTTP.
        require(not ctl.running(),'stop first')
        out=ctl.HOME/'recovery'
        out.mkdir(mode=0o700,exist_ok=True)
        private(out)
        require(len(list(out.iterdir()))<3,'rotate old backups offline first')
        name='observer-'+secrets.token_hex(6)+'.sqlite'
        file=out/name
        _,digest,_,floor=self.run('backup',file).strip().split()
        with closing(connect(ctl.BASE)) as db:
            current=Node.load(db)
            require(current.floor()==floor,'state changed')
        options=[]
        if not current.identity['archive'] and 'discovery' not in current.identity:
            options=['--source',os.fsdecode(data(ctl.HOME/'source',4096)),*self.peer]
            for directory in ctl.sources.configured(ctl.HOME):
                options+=['--mirror',directory]
        with tempfile.TemporaryDirectory(dir=ctl.HOME) as tmp:
            dest=Path(tmp)/'copy'
            self.run('restore',file,digest,floor,*options,home=dest)
            with closing(connect(dest/'verified.sqlite')) as db:
                restored=Node.load(db)
                require(restored.chain.height>=current.chain.height,'missing prefix')
                tip=db.execute('SELECT cp FROM blocks WHERE height=?',(current.chain.height,)).fetchone()
                require(ctl.codec.loads(tip[0])['statement']['block_id']==current.chain.tip,'different block')
                return dict(file='recovery/'+name,sha=digest,floor=floor,height=restored.chain.height)

    def execute(self,action,approval=None):
        receipt=None
        # A first sync can span multiple read windows. Return promptly and
        # let the existing status poll report completion. Never start a
        # second operation against a directory being commissioned.
        if self.joining is not None:
            code=self.joining.poll()
            if code is None:
                require(action=='status','join in progress')
                return dict(stage='joining',writer=False)
            self.joining=None
            require(code==0,'join refused')
        if action in ('prepare','inspect','prove'):
            require(self.standby and not self.peer,'standby disabled')
            self.move=None
            args=[approval] if action=='prove' and approval else []
            self.move=json.loads(self.run('move',self.standby,action,*args))
        elif action=='gateway-off':
            gateway.manage('disable')
        elif action=='gateway-on':
            gateway.manage('enable',approval)
        elif action=='join':
            require(not self.peer and not ctl.HOME.exists(),'new observer only')
            self.joining=subprocess.Popen([sys.executable,'-IB',ROOT/'control.py','join'],
                cwd=ROOT,env=dict(os.environ,OMEGA_HOME=str(ctl.HOME)),
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return dict(stage='joining',writer=False)
        elif action=='setup':
            require(not self.peer and not ctl.HOME.exists(),'new archive only')
            self.run('setup')
        elif action=='start':
            self.run('start',*self.peer)
        elif action=='stop':
            self.run('stop')
        elif action=='backup':
            receipt=self.backup()
        else:
            require(action=='status','unknown action')
        if not ctl.HOME.exists():
            require(not self.peer and not ctl.HOME.is_symlink(),'configure live handoff first')
            try:
                ready=ctl.discovery.configured() is not None
            except (ValueError,KeyError,TypeError,OSError):
                ready=False
            return dict(stage='new',writer=False,join=ready,gateway=gateway.status())
        private(ctl.HOME)
        state=read(ctl.HOME/'status.json')
        state['writer']=ctl.running()
        if state['stage'] in ('following','starting','syncing','checking') and (
                not state['writer'] or not 0<=time.time()-state['updated']<=45):
            state['stage']='no heartbeat'
        if state['stage']!='refused' and not state.get('archive') and time.time()>=state.get('expires',float('inf')):
            state['stage']='stale'
        state['standby']=bool(self.standby and state.get('discovery') and not self.peer)
        if state['standby'] and self.move and self.move['checkpoint']==state.get('checkpoint'):
            state['move']=self.move
        state['gateway']=gateway.status()
        consent=ctl.HOME/'gateway-consent'
        state['restart_enabled']=consent.is_file() and consent.stat().st_size==64
        if receipt:
            state['recovery']=receipt
        return state


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def reply(self,status,body=b'',kind='application/json'):
        self.send_response(status)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get_all('Host')!=[self.server.host] or self.path not in ('/','/desk.js'):
            return self.reply(404)
        if self.path=='/':
            return self.reply(200,(ROOT/'desk.html').read_bytes(),'text/html; charset=utf-8')
        self.reply(200,(ROOT/'desk.js').read_bytes(),'text/javascript; charset=utf-8')

    def do_POST(self):
        if (self.headers.get_all('Host')!=[self.server.host] or
            self.headers.get_all('Origin')!=['http://'+self.server.host] or
            self.headers.get_all('Content-Length')!=['0'] or 'Transfer-Encoding' in self.headers or
            self.headers.get_all('X-Local')!=[self.server.access] or
            self.path not in ('/prepare','/inspect','/prove','/join','/setup','/status','/start','/stop','/backup','/gateway-on','/gateway-off')):
            return self.reply(403)
        try:
            body=json.dumps(self.server.console.execute(self.path[1:],self.headers.get('X-Approval'))).encode()
        except Exception:
            return self.reply(409)
        self.reply(200,body)


def serve(peer,open_local,standby=None):
    keyless()
    with HTTPServer(('127.0.0.1',0),Handler) as service:
        service.host='127.0.0.1:'+str(service.server_port)
        service.access=secrets.token_hex(32)
        service.console=Console(peer,standby)
        service.timeout=1
        open_local('http://'+service.host+'/#'+service.access)
        deadline=time.monotonic()+1800
        while time.monotonic()<deadline:
            service.handle_request()


def shortcut(peer):
    # Use fixed exec arguments, no shell expansion. Reject desktop metacharacters.
    import re
    args=[str(ROOT/'node'),'dashboard']
    if peer:
        args+=['--peer',*peer]
    require(all(re.fullmatch(r'[A-Za-z0-9_./ -]+',x) for x in [str(ctl.HOME),*args]),
            'use simple installation paths')
    menu=Path.home()/'.local/share/applications'
    menu.mkdir(parents=True,exist_ok=True)
    target=menu/'omega-test-observer.desktop'
    cmd='/usr/bin/env "OMEGA_HOME='+str(ctl.HOME)+'" /bin/bash '+' '.join('"'+x+'"' for x in args)
    with target.open('x') as f:
        f.write('[Desktop Entry]\nType=Application\nName=SOVEREIGN TEST Observer\nName[fr]=Observateur SOVEREIGN TEST\nTerminal=false\nExec='+cmd+'\n')
    target.chmod(0o700)
    print(target)


if __name__=='__main__':
    os.umask(0o077)
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['dashboard','shortcut'])
    parser.add_argument('--peer',nargs=2)
    parser.add_argument('--standby',type=Path)
    opt=parser.parse_args()
    if opt.standby and (opt.mode!='dashboard' or opt.peer):
        parser.error('standby requires a commissioned dashboard')
    if opt.mode=='shortcut':
        shortcut(opt.peer)
    else:
        # Do not put the temporary authorization in the browser command line.
        with tempfile.TemporaryDirectory() as directory:
            def launch(url):
                page=Path(directory)/'local.html'
                page.write_text('<meta http-equiv="refresh" content="0;url='+url+'">')
                require(webbrowser.open(page.as_uri()),'local browser required')
            serve(opt.peer,launch,opt.standby)
