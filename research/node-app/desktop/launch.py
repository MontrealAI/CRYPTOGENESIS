"""Local signer-free TEST app. Admin and public proof ports have disjoint capabilities."""
import argparse
import asyncio
import contextlib
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import sqlite3
import stat
import sys
import tempfile
import time

from aiohttp import web

APP = Path(__file__).resolve().parent
ENGINE = APP/'engine'
TX = '6585849f8ef5a27764a94d09bb02a68ee16b5164d1ce6f75f4bd9fd3a2814f41'
CID = 'bafkreiayg4wdojqxgvqymdidzb3mb6gg3yoetun7asas5nu67gxy3zduue'
ROOT = 'bafkreidr4y6r7bisjpzagavnwgarobwhsw6v6nilhi3ikj3iuzv75jboh4'
HASH = 'b5bafddc1812515c82c1ea62560b8e3aed0c840b972b57a89437dd860ae6e391'
SIZE = 7246153
MIB = 1 << 20
PROFILE_BUILD = 3
HOST = '127.0.0.1'
HEADERS = {'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff',
           'Referrer-Policy':'no-referrer','Cross-Origin-Resource-Policy':'same-origin',
           'Content-Security-Policy':"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}


def private(p):
    p.mkdir(mode=0o700,exist_ok=True)
    st = p.lstat()
    if p.resolve()!=p or not p.is_dir() or st.st_uid!=os.getuid() or st.st_mode & 0o077:
        raise ValueError('Private directory required')


def check_profile(home):
    # Before any SQLite write, reject foreign, older or linked directories.
    # The exclusive directory lock is already held. Keep all existing files.
    db = home/'settings.sqlite'
    if not any(home.iterdir()):
        return True
    if db.is_symlink() or not db.is_file():
        raise ValueError('Unrecognized directory')
    with db.open('rb') as f:
        header = f.read(100)
    if (header[:16]!=b'SQLite format 3\0' or header[68:72]!=b'NSM1' or
        int.from_bytes(header[60:64],'big') not in (1,2)):
        raise ValueError('Unrecognized settings. Preserve the directory.')
    for path in home.rglob('*'):
        entry = path.lstat()
        if entry.st_uid!=os.getuid() or not (stat.S_ISDIR(entry.st_mode) or
                (stat.S_ISREG(entry.st_mode) and entry.st_nlink==1)):
            raise ValueError('Unsafe state entry')
    return False


def now():
    return datetime.datetime.now(datetime.timezone.utc)


async def bind(application):
    runner = web.AppRunner(application, access_log=None, shutdown_timeout=0.3)
    await runner.setup()
    try:
        site = web.TCPSite(runner, HOST, 0, backlog=8)
        await site.start()
        return runner, runner.addresses[0][1]
    except BaseException:
        await runner.cleanup()
        raise


def environment(work):
    base = ENGINE/'reader'
    mesh = base/'research/genesis_test/join/native/multiuser/live/continuous/mesh'
    paths = [ENGINE,mesh,mesh.parent,mesh.parents[1],mesh.parents[2],mesh.parents[3]/'web',base]
    env = {k:os.environ[k] for k in ('LD_LIBRARY_PATH','CRYPTOGENESIS_LIBSODIUM') if k in os.environ}
    env.update(PATH=str(Path(sys.executable).parent)+os.pathsep+os.environ['PATH'],
               PYTHONPATH=os.pathsep.join(map(str,paths)),PYTHONDONTWRITEBYTECODE='1',
               PYTHONNOUSERSITE='1',BEACON_MESH=str(mesh),OPENSSL_CONF='/dev/null',
               LANG='C.UTF-8',HOME=str(work),TMPDIR=str(work))
    return env


class App:
    def __init__(self,home):
        self.package = None
        self.home = home
        self.key = secrets.token_urlsafe(32)
        self.stop = asyncio.Event()
        self.mutex = asyncio.Lock()
        self.active = None
        self.peer = None
        self.port = None
        self.connections = set()
        self.pending = {}
        self.since = time.monotonic()
        self.receipts = []
        self.retained_now = False
        self.verified = False
        self.state = 'idle'
        self.error = self.reads = None
        self.busy = False
        fresh = check_profile(home)
        self.db = sqlite3.connect(home/'settings.sqlite', isolation_level=None,timeout=.5)
        self.db.execute('PRAGMA synchronous=FULL')
        if fresh:
            self.initialize()
        choice,cap,day,used,count,lang,_,retained = self.db.execute(
            'SELECT choice,cap,day,used,delivered,lang,last,retained FROM prefs WHERE id=1').fetchone()
        if (choice not in ('off','paused','limit') or cap not in (16,64,256) or
            type(used)!=int or used<0 or type(count)!=int or count<0 or
            lang not in (None,'en','fr') or retained not in (0,1)):
            raise ValueError('Unknown stored preference')
        self.adopt_build()
        self.sharing = self.row()[0]

    def adopt_build(self):
        # A test2 profile has the same marker and prefs schema but no software
        # floor. Adopt it in one transaction. Never grant sharing on upgrade.
        self.db.execute('BEGIN IMMEDIATE')
        try:
            self.db.execute('CREATE TABLE IF NOT EXISTS installed(id INTEGER PRIMARY KEY CHECK(id=1),build INTEGER NOT NULL)')
            row = self.db.execute('SELECT build FROM installed WHERE id=1').fetchone()
            version=self.db.execute('PRAGMA user_version').fetchone()[0]
            if (version==1 and row) or (version==2 and not row):
                raise ValueError('Inconsistent profile. Preserve this directory.')
            if row and (type(row[0])!=int or row[0]>PROFILE_BUILD or row[0]<1):
                raise ValueError('Incompatible software version. Preserve this directory.')
            if not row or row[0]<PROFILE_BUILD:
                self.db.execute("UPDATE prefs SET choice='off' WHERE id=1")
                self.db.execute("PRAGMA user_version=2")
                self.db.execute('INSERT OR REPLACE INTO installed VALUES(1,?)',(PROFILE_BUILD,))
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def initialize(self):
        self.db.executescript("""
          BEGIN IMMEDIATE;
          PRAGMA application_id=0x4e534d31;
          PRAGMA user_version=1;
          CREATE TABLE IF NOT EXISTS prefs(id INTEGER PRIMARY KEY,choice TEXT,cap INTEGER,
            day TEXT,used INTEGER,delivered INTEGER,lang TEXT,last TEXT,retained INTEGER);
          INSERT INTO prefs VALUES(1,'off',16,'',0,0,NULL,NULL,0);
          COMMIT;
        """)

    def row(self):
        day = now().date().isoformat()
        self.db.execute("UPDATE prefs SET day=?,used=0 WHERE id=1 AND day<?",(day,day))
        return self.db.execute('SELECT choice,cap,day,used,delivered,lang,last,retained FROM prefs WHERE id=1').fetchone()

    def status(self):
        _,cap,_,used,count,lang,last,retained = self.row()
        size = 0
        try:
            for root,dirs,files in os.walk(self.home/'proofs'):
                for name in files:
                    entry = (Path(root)/name).lstat()
                    if stat.S_ISREG(entry.st_mode):
                        size += entry.st_size
        except OSError:
            size = None
        return dict(saved=self.retained_now,external=False,state=self.state,sharing=self.sharing,verified=self.verified,port=self.port,
          lastVerified=last,sourceReads=self.reads,language=lang,limitMiB=cap,used=used,
          deliveries=count,bytes=size,objects=46 if retained else 0,
          receipts=self.receipts if self.verified else [],error=self.error)

    async def detach(self):
        peer,self.peer = self.peer,None
        self.port = None
        self.pending.clear()
        for stream in list(self.connections):
            stream.close()
        if peer:
            await peer.cleanup()

    async def halt(self,choice=None):
        # Stop must be durable before any await. Never leave a live endpoint
        # if storage has failed. Quit does not need a working database.
        self.sharing = choice or 'off'
        failed = False
        if choice:
            try:
                self.db.execute('UPDATE prefs SET choice=? WHERE id=1',(choice,))
            except sqlite3.Error:
                failed = True
                self.stop.set()
        task,self.active = self.active,None
        if task and (self.state=='checking' or task.get_name()=='mirror' and self.state=='ready'):
            task.cancel()
        try:
            await self.detach()
        finally:
            if task:
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        if self.state=='checking':
            self.state = 'idle'
        if failed:
            raise web.HTTPInsufficientStorage()

    async def verify(self, keep, serve=False):
        ready = False
        proc = None
        work = None
        try:
            if shutil.disk_usage(self.home).free < 128*MIB:
                raise OSError('disk')
            work = Path(tempfile.mkdtemp(dir=self.home,prefix='session-'))
            store = self.home/'proofs' if keep else work/'proofs'
            private(store)
            proc = await asyncio.create_subprocess_exec(
                'node', ENGINE/'worker.mjs',APP,store,work,cwd=ENGINE,env=environment(work),
                stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,start_new_session=True)
            line = await asyncio.wait_for(proc.stdout.readline(),120)
            info = json.loads(line)
            if (info['tx'],info['receipt'],info['root'],info['height'],info['objects'],info['bytes']) != (
                    TX,CID,ROOT,11,46,7249097):
                raise ValueError('Wrong result')
            self.receipts = info['payments']
            if [r['block'] for r in self.receipts]!=[5,6,7,8,9,11] or self.receipts[2]['tx']!=TX:
                raise ValueError('Incomplete payments')
            ready = True
            self.reads = info['reads']
            self.db.execute('UPDATE prefs SET last=?,retained=max(retained,?) WHERE id=1',
                            (now().isoformat(),int(keep)))
            self.state,self.verified = 'ready',True
            self.retained_now = keep
            if not serve:
                if keep:
                    self.sharing = 'off'
                return
            _,cap,day,used,*_ = self.row()
            if day!=now().date().isoformat() or used+SIZE>cap*MIB:
                self.sharing = 'limit'
                self.db.execute("UPDATE prefs SET choice='limit' WHERE id=1")
                return
            app = web.Application(client_max_size=256)
            app.router.add_get('/proof/'+TX,self.proof,allow_head=False)
            app.router.add_post('/received',self.ack)
            self.process = proc
            self.peer,self.port = await bind(app)
            self.sharing = 'serving'
            await proc.wait()
            raise RuntimeError('Engine stopped')
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.state,self.verified = 'error',False
            self.error = 'disk' if isinstance(exc,OSError) and (str(exc)=='disk' or exc.errno==28) else 'verify'
            if keep:
                self.sharing = 'paused' if serve else 'off'
                await self.detach()
        finally:
            if ready and proc.returncode is None and not self.busy:
                with contextlib.suppress(asyncio.TimeoutError,ConnectionError,RuntimeError):
                    await asyncio.wait_for(proc.communicate(b'quit\n'),2)
            if proc and proc.returncode is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(proc.pid,signal.SIGTERM)
                try:
                    await asyncio.wait_for(proc.communicate(),3)
                except asyncio.TimeoutError:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(proc.pid,signal.SIGKILL)
                    await proc.wait()
            if proc and proc.stdin:
                proc.stdin.close()
                with contextlib.suppress(ConnectionError):
                    await proc.stdin.wait_closed()
            if work:
                shutil.rmtree(work,ignore_errors=True)

    def check_peer(self,request,receipt=False):
        states = ('serving','draining') if receipt else ('serving',)
        if (self.sharing not in states or request.host!=f'{HOST}:{self.port}' or
            'Origin' in request.headers or request.query_string or request.remote!=HOST):
            raise web.HTTPForbidden()

    async def budget_stop(self,port,failed=False):
        async with self.mutex:
            if self.port == port and self.sharing in ('serving','draining'):
                await self.halt('paused' if failed else 'limit')
                if failed:
                    self.state,self.error,self.verified = 'error','store',False

    async def expire(self,port,key):
        await asyncio.sleep(60)
        if self.port==port and self.pending.pop(key,None) and not self.pending and self.sharing=='draining':
            await self.budget_stop(port)

    async def proof(self,request):
        self.check_peer(request)
        if not self.current():
            raise web.HTTPServiceUnavailable()
        if self.busy or request.can_read_body:
            raise web.HTTPConflict()
        port = self.port
        _,cap,day,used,*_ = self.row()
        if day!=now().date().isoformat() or used+SIZE>cap*MIB:
            asyncio.create_task(self.budget_stop(port))
            raise web.HTTPTooManyRequests()
        worker_ok = False
        self.busy = True
        stream = request.transport
        self.connections.add(stream)
        try:
            # Reserve before I/O. An interrupted or failed attempt keeps its charge.
            self.db.execute('UPDATE prefs SET used=used+? WHERE id=1',(SIZE,))
            proc = self.process
            proc.stdin.write(b'read\n')
            data = await asyncio.wait_for(proc.stdout.readexactly(SIZE),20)
            if hashlib.sha256(data).hexdigest()!=HASH or self.port!=port:
                raise ValueError('Proof unavailable')
            worker_ok = True
            challenge = secrets.token_hex(24)
            ack = hashlib.sha256(challenge.encode()+data).hexdigest()
            response = web.StreamResponse(headers={**HEADERS,'Content-Type':'application/octet-stream',
                        'Content-Length':str(SIZE),'X-Proof-Challenge':challenge})
            await response.prepare(request)
            await asyncio.wait_for(response.write(data),15)
            await response.write_eof()
            if self.port==port:
                self.pending[ack] = time.monotonic()+60
                asyncio.create_task(self.expire(port,ack))
            return response
        except (ConnectionError,asyncio.IncompleteReadError,ValueError,asyncio.TimeoutError,OSError):
            if not worker_ok:
                asyncio.create_task(self.budget_stop(port,True))
            raise web.HTTPServiceUnavailable()
        finally:
            self.connections.discard(stream)
            self.busy = False
            if self.port==port and used+2*SIZE>cap*MIB:
                self.sharing = 'draining'
                if not self.pending:
                    asyncio.create_task(self.budget_stop(port))

    async def ack(self,request):
        self.check_peer(request,True)
        if request.content_length != 64:
            raise web.HTTPBadRequest()
        key = (await asyncio.wait_for(request.read(),3)).decode('ascii','ignore')
        self.check_peer(request,True)
        if self.pending.get(key,0)<time.monotonic():
            raise web.HTTPConflict()
        del self.pending[key]
        self.db.execute('UPDATE prefs SET delivered=delivered+1 WHERE id=1')
        # Only proof() can finish the final reserved response. An ACK for
        # the previous one may arrive while that write is still in flight.
        if not self.pending and self.sharing=='draining':
            asyncio.create_task(self.budget_stop(self.port))
        return web.Response(status=204,headers=HEADERS)

    def current(self):
        if self.package is None:
            return True
        try:
            if package_state()==self.package:
                return True
        except OSError:
            pass
        self.stop.set()
        return False

    async def control(self,request):
        if not self.current():
            raise web.HTTPServiceUnavailable()
        if request.host!=self.authority or request.remote!=HOST or request.query_string:
            raise web.HTTPForbidden()
        if request.method=='GET':
            allowed = {'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),
                       '/style.css':('style.css','text/css')}
            if request.path not in allowed:
                raise web.HTTPNotFound()
            name,kind = allowed[request.path]
            return web.Response(body=(APP/'ui'/name).read_bytes(),content_type=kind,headers=HEADERS)
        if (request.method!='POST' or request.path!='/api' or request.content_type!='application/json'
            or request.headers.get('Origin')!='http://'+self.authority
            or not secrets.compare_digest(request.headers.get('Authorization','').encode(),('Bearer '+self.key).encode())):
            raise web.HTTPForbidden()
        try:
            body = await asyncio.wait_for(request.json(),3)
            action = body['action']
        except (ValueError,TypeError,KeyError,asyncio.TimeoutError):
            raise web.HTTPBadRequest()
        async with self.mutex:
            if action=='language' and body.get('language') in ('en','fr'):
                self.db.execute('UPDATE prefs SET lang=? WHERE id=1',(body['language'],))
            elif action in ('pause','stop','quit'):
                if action=='pause' and self.sharing not in ('serving','starting'):
                    raise web.HTTPConflict()
                if action=='quit':
                    await self.halt()
                    self.stop.set()
                    return web.json_response({'quit':True},headers=HEADERS)
                await self.halt('off' if action=='stop' else 'paused')
            elif action in ('verify','retain','preserve','resume'):
                if body.get('external', False) is not False:
                    raise web.HTTPForbidden()
                if self.sharing in ('serving','starting','draining','saving') or self.state=='checking':
                    raise web.HTTPConflict()
                if action=='retain':
                    if body.get('consent') is not True or body.get('local',False) is not False:
                        raise web.HTTPBadRequest()
                    self.db.execute("UPDATE prefs SET choice='off' WHERE id=1")
                elif action=='preserve':
                    if body.get('local') is not True:
                        raise web.HTTPBadRequest()
                    cap=body.get('limitMiB')
                    if body.get('consent') is not True or type(cap)!=int or cap not in (16,64,256):
                        raise web.HTTPBadRequest()
                    self.db.execute("UPDATE prefs SET choice='paused',cap=? WHERE id=1",(cap,))
                elif action=='resume' and self.row()[0] not in ('paused','limit'):
                    raise web.HTTPConflict()
                if self.active:
                    await self.active
                self.state,self.verified,self.error,self.reads = 'checking',False,None,None
                self.retained_now = False
                serve = action in ('resume','preserve')
                if action=='retain':
                    self.sharing = 'saving'
                if serve:
                    self.sharing = 'starting'
                    self.db.execute("UPDATE prefs SET choice='paused' WHERE id=1")
                self.active = asyncio.create_task(self.verify(action!='verify',serve),name='mirror' if serve else 'check')
            elif action!='status':
                raise web.HTTPBadRequest()
            response = web.json_response(self.status(),headers=HEADERS)
            self.since = time.monotonic()
            return response

    async def run(self,test):
        app = web.Application(client_max_size=1024)
        app.router.add_route('*','/{tail:.*}',self.control)
        runner,port = await bind(app)
        self.authority = f'{HOST}:{port}'
        url = f'http://{self.authority}/#{self.key}'
        try:
            if test:
                print(url,flush=True)
            else:
                env = {k:v for k,v in os.environ.items() if k not in ('LD_LIBRARY_PATH','OPENSSL_CONF','CRYPTOGENESIS_LIBSODIUM')}
                env['PATH']='/usr/bin:/bin'
                await asyncio.create_subprocess_exec('/usr/bin/xdg-open',url,env=env,
                    stdout=asyncio.subprocess.DEVNULL,stderr=asyncio.subprocess.DEVNULL)
            while not self.stop.is_set() and self.current() and time.monotonic()-self.since<120:
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(self.stop.wait(),1)
        finally:
            await runner.cleanup()
            await self.halt()
            self.db.close()


def package_state():
    # A running controller must retire when its package is removed/replaced.
    return tuple((s.st_dev,s.st_ino,s.st_mtime_ns) for s in (
        p.stat() for p in (APP/'launch.py',APP.parent/'run',ENGINE/'worker.mjs')))


async def main():
    if os.getuid()==0 or not sys.flags.isolated or not __debug__:
        raise SystemExit('Run unprivileged with python -I -B')
    os.umask(0o077)
    args=argparse.ArgumentParser()
    args.add_argument('--test-state',type=Path)
    root=args.parse_args().test_state
    home = root or Path.home().resolve()/'.sovereign-node-test-mirror'
    private(home)
    lock = os.open(home,os.O_DIRECTORY|os.O_NOFOLLOW)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    installed = package_state()
    controller = App(home)
    controller.package = installed
    for sig in (signal.SIGTERM,signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig,controller.stop.set)
    await controller.run(bool(root))


if __name__=='__main__':
    asyncio.run(main())
