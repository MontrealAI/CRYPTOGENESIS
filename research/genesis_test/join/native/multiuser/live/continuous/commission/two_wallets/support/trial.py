"""Private rehearsal. Only disposable directory and TLS identities."""
import asyncio, base64, hashlib, json, ssl, subprocess, tempfile, time, os
from pathlib import Path
from contextlib import AsyncExitStack, closing
from aiohttp import web, ClientSession
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from playwright.async_api import async_playwright
from node_access.access import access, ORIGINS
from follow import Follower
import reader
from proof_mirror import cid, raw
from verify_receipt import PINS

def b64(b): return base64.b64encode(b).decode()
def read(k): return json.loads(Path(k).read_bytes())

class Pipe:
    def __init__(self,p):
        self.p=p
        self.lock=asyncio.Lock()
        self.left=64*2**20
    async def read(self,key):
        async with self.lock:
            if self.left<2**20 or self.p.returncode is not None: raise ValueError()
            self.left-=2**20
            self.p.stdin.write((key+'\n').encode())
            try: line=await asyncio.wait_for(self.p.stdout.readline(),5)
            except BaseException:
                self.p.kill()
                raise
            data=base64.b64decode(line.strip(),validate=True)
            if not data or len(data)>2**20 or cid(data)!=key: raise ValueError()
            self.left+=2**20-len(data)
            return data

def wake(port):
    limit=asyncio.Semaphore(4)
    @web.middleware
    async def middleware(req,handler):
        if req.path!='/wake': return await handler(req)
        if (req.raw_path!='/wake' or req.method!='GET' or req.can_read_body or
            req.headers.getall('Host',[])!=[f'localhost:{port}'] or
            len(req.headers.getall('Origin',[]))!=1 or req.headers['Origin'] not in ORIGINS or
            any(k in req.headers for k in ('Authorization','Cookie','Content-Encoding'))):
            raise web.HTTPForbidden()
        if limit.locked(): raise web.HTTPServiceUnavailable()
        async with limit,asyncio.timeout(3):
            ws=web.WebSocketResponse(compress=False,max_msg_size=32)
            await ws.prepare(req)
            await ws.send_str('refresh')
            await ws.close()
            return ws
    return middleware

async def start(app,port,ctx,stack):
    r=web.AppRunner(app,access_log=None,shutdown_timeout=1)
    await r.setup()
    stack.push_async_callback(r.cleanup)
    await web.TCPSite(r,'127.0.0.1',port,ssl_context=ctx).start()

async def stop(p):
    p.stdin.close()
    await asyncio.wait_for(p.wait(),10)
    assert p.returncode==0

class Received(Follower):
    def get(self,peer,key,limit=1048576):
        assert reader.ref(key)
        data=(peer/key).read_bytes()
        assert len(data)<=limit and cid(data)==key
        value=json.loads(data)
        assert raw(value)==data
        return value

async def trial(tmp):
    crt,key=tmp/'test.crt',tmp/'test.key'
    subprocess.run(['openssl','req','-x509','-nodes','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',key,'-out',crt],check=True,stderr=subprocess.DEVNULL)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt,key)
    cert=x509.load_pem_x509_certificate(crt.read_bytes())
    pin=b64(hashlib.sha256(cert.public_key().public_bytes(Encoding.DER,PublicFormat.SubjectPublicKeyInfo)).digest())
    peers=['https://localhost:8891','https://localhost:8892']
    start11=read('data/target-11.json')
    later=read('target33.json')
    signer=Ed25519PrivateKey.generate()
    cfg=dict(start=start11,later=later,seeds=peers,pub=b64(signer.public_key().public_bytes_raw()))
    body=json.dumps(dict(chain=start11['chain'],version=1,exp=int(time.time()*1000)+540000,peers=peers))
    directory=raw(dict(body=body,sig=b64(signer.sign(body.encode()))))
    async with AsyncExitStack() as stack:
        first=await stack.enter_async_context(AsyncExitStack())
        site=await stack.enter_async_context(AsyncExitStack())
        for n,port,s in [('A',8891,first),('B',8892,stack)]:
            p=await asyncio.create_subprocess_exec('node','serve.mjs',n,stdin=-1,stdout=-1,limit=1500000)
            s.push_async_callback(stop,p)
            assert await p.stdout.readline()==b'ready\n'
            app=web.Application(middlewares=[wake(port),access(port,'test',directory,mirror=Pipe(p))])
            await start(app,port,ctx,s)
        html='<meta charset=utf-8><title>TEST</title>Archive TEST · Read only / Lecture seule<script>const config='+json.dumps(cfg)+';\n'+Path('route.js').read_text()+'</script>'
        async def index(req): return web.Response(text=html,content_type='text/html')
        ui=web.Application()
        ui.router.add_get('/CRYPTOGENESIS/',index)
        await start(ui,8873,ctx,site)
        async with ClientSession() as client:
            for path,origin in [('/'+x,'https://invalid.example') for x in ['wake','ipfs/'+start11['root'],'routes.json','submit/test','admin']]+[('/'+x,'https://localhost:8873') for x in ['admin','submit/test','feed/test','wake?bad']]:
                async with client.get(peers[0]+path,ssl=ssl.create_default_context(cafile=str(crt)),headers={'Origin':origin}) as r:
                    assert r.status==403
        pw=await stack.enter_async_context(async_playwright())
        browser=await pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking','--no-proxy-server'])
        stack.push_async_callback(browser.close)
        page=await browser.new_page(service_workers='block')
        def retain(base,k,text):
            assert base in peers and reader.ref(k) and cid(text.encode())==k
            (tmp/str(peers.index(base))/k).write_text(text)
        for n in ['0','1','nativeA','nativeB']: (tmp/n).mkdir()
        await page.expose_function('retain',retain)
        await page.goto('https://localhost:8873/CRYPTOGENESIS/')
        run=page.evaluate
        async def bad_directory(route):
            altered=json.loads(directory)
            altered['body']+=' '
            await route.fulfill(status=200,body=raw(altered),headers={'Access-Control-Allow-Origin':'https://localhost:8873'})
        async def damaged(route):
            await route.fulfill(status=200,body=b'{}',headers={'Access-Control-Allow-Origin':'https://localhost:8873'})
        await page.route('**/routes.json',bad_directory)
        assert await run('discover().then(()=>false,e=>e.message==="No verified directory")')
        await page.unroute('**/routes.json')
        assert await run('discover()')==peers
        await page.route('**/ipfs/**',damaged)
        assert await run('proof(config.start.root).then(()=>false,e=>e.message==="No verified copy")')
        assert not list((tmp/'0').iterdir()) and not list((tmp/'1').iterdir())
        await page.unroute('**/ipfs/**')
        print('PASS altered directory and corrupt proofs rejected',flush=True)
        assert await run('hint()')==peers[0]
        await site.aclose()
        assert await run('sync(config.start)')==peers[0]
        row=read(tmp/'0'/start11['root'])
        receipt=row['receipts']
        pins=reader.pinned(Path('data/pins.json'),PINS)
        with closing(Received(tmp/'nativeA',pins,64*2**20,receipt)) as a:
            proof=a.accept(tmp/'0',start11)['proof']
            assert proof['height']==11 and proof['ids']==['f2bb0a032f6ec213239e02a84f7da9dc1b2aca51d380b150c610e444c2455ce0']
            tx=read(tmp/'0'/row['seals'])['native_block']['body']['transactions'][0]['body']
            assert tx['kind']=='transfer' and tx['payload']['amount']==1
            print('Chromium',browser.version,'A verified',proof['ids'][0],flush=True)
        await first.aclose()
        assert await run('sync(config.start)')==peers[1]
        assert await run('hint()')==peers[1]
        assert await run('discover()')==peers
        with closing(Received(tmp/'nativeB',pins,64*2**20,receipt)) as b:
            assert b.accept(tmp/'1',start11)['proof']==proof
            assert await run('sync(config.later,config.start)')==peers[1]
            result=b.accept(tmp/'1',later)
            assert result['proof']==proof and result['executed']==22 and not result['writes']
            try: b.accept(tmp/'1',start11)
            except ValueError as error: assert 'Stale head' in str(error)
            else: raise AssertionError('Rollback accepted')
            print('B verified same 1 TEST transfer and 22 further archived blocks through 33. Stale head rejected.')
            print('PASS',*[len(list((tmp/n).iterdir())) for n in ['0','1']],'distinct browser objects, nine denied requests')
if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    with tempfile.TemporaryDirectory() as d: asyncio.run(trial(Path(d)))
