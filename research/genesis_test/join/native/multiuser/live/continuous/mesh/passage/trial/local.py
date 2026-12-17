"""Local-only TEST browser fixture. Authenticated routes and browser checks, no field placement."""
import asyncio, json, os, re, secrets, ssl, subprocess, sys, time
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright

base='https://localhost:8871'
def read(p): return json.loads(p.read_bytes())
def atomic(p,data):
    tmp=p.with_suffix('.writing')
    tmp.write_bytes(data)
    os.link(tmp,p)
    tmp.unlink()

def setup(run,fronts):
    home=run/'home'
    os.environ['HOME']=str(home)
    db=home/'.pki/nssdb'
    if not db.exists():
        db.mkdir(mode=0o700,parents=True)
        subprocess.run(['certutil','-N','-d','sql:'+str(db),'--empty-password'],check=True)
        subprocess.run(['openssl','req','-x509','-newkey','rsa:3072','-nodes','-subj','/CN=localhost',
                        '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',run/'server.key',
                        '-out',run/'server.pem'],stderr=subprocess.DEVNULL,check=True)
        subprocess.run(['certutil','-A','-d','sql:'+str(db),'-n','loopback','-t','C,,',
                        '-i',run/'server.pem'],check=True)
    if not (run/'pin').exists():
        import hashlib
        sp=run/'spool'
        sp.mkdir(exist_ok=True)
        if not (sp/'out').exists(): (sp/'out').symlink_to(run/'public',target_is_directory=True)
        origin='https://localhost:8765'
        (sp/'origin').write_text(origin)
        session=dict(pins=read(run/'public/pins'),source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
            launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2',providers=[origin],
            relays=[origin],direct=False,ice=[],purpose='continuous-test')
        room=hashlib.sha256(json.dumps(session,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        (sp/'room').write_text(room)
        subprocess.run([sys.executable,fronts/'anchor.py',fronts,sp,run],check=True)
    return (run/'spool/room').read_text().strip(),(run/'pin').read_text().strip()

class Fixture:
    def __init__(self,run,fronts,client,compact):
        self.run,self.client,self.compact=run,client,compact
        self.public=run/'public'
        self.room,self.pin=setup(run,fronts)
        self.reads=Counter()
        self.turn=None
        self.transfer=0
        self.readonly=False
        self.log=[]
        self.block=None
    def url(self,lang):
        return base+'/wallet.html?'+lang+'&net='+self.pin+'#'+self.room
    async def serve(self,req):
        if req.host!='localhost:8871':
            raise web.HTTPForbidden()
        p=req.path
        if req.method=='POST':
            if req.headers.get('Origin')!=base or self.readonly:
                raise web.HTTPForbidden()
            token=req.headers.get('X-TEST-Turn')
            if p=='/turn/'+self.room:
                if token:
                    if token==self.turn:self.turn=None
                    return web.Response(status=204)
                if self.turn:raise web.HTTPTooManyRequests()
                self.turn=secrets.token_hex(24)
                return web.json_response(dict(turn=self.turn))
            if not self.turn or self.turn!=token or p!='/submit/'+self.room:
                raise web.HTTPForbidden()
            data=await req.read()
            rec=json.loads(data)
            name='payment' if self.compact else 'grant'
            if rec['key']!=('intent' if self.compact else 'request'):
                raise web.HTTPForbidden()
            target=self.run/name
            if target.exists() or self.log:raise web.HTTPConflict()
            self.log.append(rec['id'])
            atomic(target,data)
            print('forwarded',name,rec['id'],flush=True)
            return web.json_response(dict(queued=rec['id']))
        if req.method!='GET':raise web.HTTPForbidden()
        if p in ('/trust.json','/routes.json'):
            return web.Response(body=(self.run/p[1:]).read_bytes(),content_type='application/json')
        if p=='/feed/'+self.room:
            feed=read(self.public/'feed')
            if self.compact:
                from projection import envelope
                feed=envelope(feed)
            if self.readonly:
                feed.update(online=0,closed=True,renewal=None,until=0)
            return web.json_response(feed)
        if re.fullmatch('/ipfs/bafkrei[a-z2-7]{52}',p):
            key=p[6:]
            if self.block==key: raise web.HTTPServiceUnavailable()
            path=self.public/key
            if not path.is_file():raise web.HTTPNotFound()
            self.reads[key]+=1
            data=path.read_bytes()
            self.transfer+=len(data)
            return web.Response(body=data,content_type='application/octet-stream')
        path=self.client/(p[1:] or 'index.html')
        if not path.is_file() or not path.resolve().is_relative_to(self.client.resolve()):
            raise web.HTTPNotFound()
        return web.FileResponse(path)

@asynccontextmanager
async def start(run,fronts,client,chromium,compact):
    f=Fixture(run,fronts,client,compact)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(run/'server.pem',run/'server.key')
    app=web.Application(client_max_size=128001)
    app.router.add_route('*','/{path:.*}',f.serve)
    server=web.AppRunner(app,access_log=None)
    await server.setup()
    await web.TCPSite(server,'127.0.0.1',8871,ssl_context=tls).start()
    try:
        async with async_playwright() as pw:
            b=await pw.chromium.launch(executable_path=chromium,args=['--disable-gpu','--no-proxy-server','--disable-background-networking'])
            try:
                print('Chromium',b.version,flush=True)
                yield f,b
            finally:await b.close()
    finally:
        await server.cleanup()

def observe(p):
    p.set_default_timeout(65000)
    p.on('pageerror',lambda e:print('pageerror',str(e)[:280],flush=True))
    p.on('console',lambda m:print('browser',m.text[:260],flush=True) if m.type in ('warning','error') else None)
