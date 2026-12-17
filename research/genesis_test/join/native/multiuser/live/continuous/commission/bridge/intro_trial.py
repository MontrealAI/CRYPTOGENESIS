"""Private introduction trial. Loopback TLS only, no signing or deployment."""
import asyncio,hashlib,json,mimetypes,os,socket,sys,tempfile,time
from pathlib import Path
from urllib.parse import quote
from aiohttp import web
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from reader_trial import bundle,materialize,tls,ro
import archive_window as window


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


async def run(root,archive,assets,chrome):
    ctx,pin=tls(root)
    servers=[]
    hits=[]
    files={}
    shell={}
    start=time.time_ns()
    end=start+window.DURATION_NS
    async def host(app,v6=False,sock=None):
        runner=web.AppRunner(app,access_log=None)
        await runner.setup()
        servers.append(runner)
        if sock is None:
            await web.TCPSite(runner,'::1' if v6 else '127.0.0.1',0,ssl_context=ctx).start()
        else:
            await web.SockSite(runner,sock,ssl_context=ctx).start()
        authority=('[::1]' if v6 else '127.0.0.1')+':'+str(runner.addresses[0][1])
        return runner,'https://'+authority
    async def serve(req):
        if req.path not in shell:raise web.HTTPNotFound()
        return web.Response(body=shell[req.path],content_type='text/html' if req.path=='/' else 'text/javascript',
                            headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    trusted=web.Application()
    trusted.router.add_get('/{path:.*}',serve)
    initial,origin=await host(trusted)
    other=web.Application()
    other.router.add_get('/{path:.*}',serve)
    _,second=await host(other,True)
    def mirror(label):
        async def get(req):
            name=req.match_info['name']
            if name not in files or req.headers.get('Origin') not in (origin,second):raise web.HTTPForbidden()
            hits.append((label,name))
            data=files[name]
            if label=='damaged' and name=='verify.js':
                data=b'!'+data[1:]
            return web.Response(body=data,headers={'Access-Control-Allow-Origin':req.headers['Origin'],'Cache-Control':'no-store'})
        app=web.Application()
        app.router.add_get('/release/{name:.*}',get)
        return app
    publisher,old=await host(mirror('publisher'))
    impaired,alt=await host(mirror('damaged'))
    _,survivor=await host(mirror('replica'),True)
    public=root/'public'
    public.mkdir()
    pins=root/'pins'
    keys=materialize(archive,public,pins)
    async def proof(index,client):
        folder=root/str(index)
        folder.mkdir()
        for k in keys:(folder/k).write_bytes((public/k).read_bytes())
        state=root/('db'+str(index))
        ro.inventory(state,keys,36,36*ro.MAX)
        sock=socket.socket()
        sock.bind(('127.0.0.1',0))
        auth='127.0.0.1:'+str(sock.getsockname()[1])
        window.arm(state,auth,client,utc_window=(start,end))
        app=window.application(folder,state,auth,client)
        async def record(req,res):
            hits.append(('proof'+str(index),req.path))
        app.on_response_prepare.append(record)
        return await host(app,sock=sock)
    first,primary=await proof(1,origin)
    previous,replacement=await proof(2,origin)
    backup,third=await proof(3,second)
    files.update(bundle(assets,public,pins,keys,primary))
    files['index.html']=files['index.html'].replace(b'</body>',(HERE/'introduce.html').read_bytes()+b'</body>')
    worker=files['verify.js']
    src=b"const b=await bytes(config.origin+'/ipfs/'+k+'?format=raw',config.lengths[i])"
    assert worker.count(src)==1
    files['verify.js']=worker.replace(src,b"""let b
   for(const peer of [config.origin,"""+encode(replacement)+b","+encode(third)+b"""]){
     try{
       const candidate=await bytes(peer+'/ipfs/'+k+'?format=raw',config.lengths[i])
       const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',candidate))
       if(!hash.every((v,j)=>v===config.hashes[i][j]))continue
       b=candidate;config.origin=peer;break
     }catch{}
   }
   if(!b)throw Error('unavailable')""")
    info=json.loads(pins.read_bytes())
    intro=dict(version=1,sequence=1,scope='archive-2',chain=info['chain'],genesis=digest(encode(json.loads((public/keys[2]).read_bytes())['genesis'])),
               start=start//1000000,end=end//1000000,apps=[old,alt,survivor],proofs=[primary,replacement,third],entrances=[origin,second],
               files={name:[len(data),digest(data),mimetypes.guess_type(name)[0] or 'application/octet-stream']
                      for name,data in files.items()})
    raw=encode(intro)
    trust=dict(sequence=1,digest=digest(raw),chain=info['chain'],genesis=digest(encode(json.loads((public/keys[2]).read_bytes())['genesis'])))
    shell['/gate.js']=b'const TRUST='+encode(trust)+b';\n'+(HERE/'introduction.js').read_bytes()
    shell['/']=b'<!doctype html><meta charset=utf-8><p>Checking / Verification</p><script src="/gate.js"></script>'
    url=origin+'/#'+quote(raw)
    await publisher.cleanup()
    await first.cleanup()
    for k in keys:
        (root/'1'/k).unlink()
        (public/k).unlink()
    print('original listeners stopped, introduction bytes',len(raw),flush=True)
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=str(chrome),args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking'])
            page=await browser.new_page()
            await page.goto(url+'x')
            await page.get_by_text('Introduction refused',exact=False).wait_for(timeout=6000)
            assert not hits
            await page.close()
            page=await browser.new_page(locale='fr-CA',viewport=dict(width=375,height=667),is_mobile=True,has_touch=True)
            page.on('pageerror',lambda e:print('page error',str(e)[:180],flush=True))
            page.on('console',lambda m:print(m.text[:180],flush=True) if m.type=='error' else None)
            before=time.monotonic()
            await page.goto(url)
            await page.locator('#verify').click(timeout=20000)
            await page.wait_for_function("['failed','verified'].includes(document.body.dataset.state)",timeout=115000)
            print(await page.inner_text('#status'),round(time.monotonic()-before,3),flush=True)
            assert await page.get_attribute('body','data-state')=='verified'
            assert ('damaged','verify.js') in hits and ('replica','verify.js') in hits
            assert [p for label,p in hits if label=='proof2']==['/ipfs/'+k for k in keys]
            assert not any(label in ('publisher','proof1') for label,p in hits)
            print('PASS changed introduction rejected, alternate IPv6 application asset and nine IPv4 proofs',flush=True)
            await page.locator('#share').click()
            forwarded=await page.locator('#portable').input_value()
            assert forwarded.startswith(second+'/#')
            await browser.close()
            await initial.cleanup()
            await impaired.cleanup()
            await previous.cleanup()
            hits.clear()
            browser=await pw.chromium.launch(executable_path=str(chrome),args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking'])
            page=await browser.new_page(locale='en-CA')
            page.on('console',lambda m:print(m.text[:180],flush=True) if m.type=='error' else None)
            before=time.monotonic()
            await page.goto(forwarded)
            await page.locator('#verify').click(timeout=20000)
            await page.wait_for_function("['failed','verified'].includes(document.body.dataset.state)",timeout=115000)
            assert await page.get_attribute('body','data-state')=='verified'
            assert [p for label,p in hits if label=='proof3']==['/ipfs/'+k for k in keys]
            assert set(p for label,p in hits if label=='replica')==set(files)
            assert all(label in ('replica','proof3') for label,p in hits)
            await page.locator('#share').click()
            assert await page.locator('#portable').input_value()==forwarded
            print('Second cold participant',await page.inner_text('#status'),round(time.monotonic()-before,3),'identical introduction',flush=True)
            await browser.close()
    finally:
        print('requests',len(hits),[a for a,b in hits],flush=True)
        for runner in reversed(servers):await runner.cleanup()


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(Path(tmp),*map(Path,sys.argv[1:])))
