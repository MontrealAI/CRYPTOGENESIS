"""Private direct NODE entrance, separate local TLS app/proof sockets, one persistent window."""
import asyncio,json,mimetypes,os,socket,ssl,sys,tempfile,time
from contextlib import closing
from pathlib import Path
from urllib.parse import quote
from aiohttp import web,ClientSession
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from intro_trial import encode,digest,bundle,tls,materialize,window,ro
import entry_meter as meter


def build(assets,public,pins,keys,origin,authority,start,end):
    base='https://'+authority
    release=bundle(assets,public,pins,keys,base)
    release['index.html']=release['index.html'].replace(b'</body>',(HERE/'introduce.html').read_bytes()+b'</body>')
    chain=json.loads(pins.read_bytes())['chain']
    genesis=digest(encode(json.loads((public/keys[2]).read_bytes())['genesis']))
    intro=dict(version=1,sequence=1,scope='archive-2',chain=chain,genesis=genesis,
        start=start//1000000,end=end//1000000,apps=[origin],proofs=[base],entrances=[origin],
        files={name:[len(data),digest(data),mimetypes.guess_type(name)[0] or 'application/octet-stream']
               for name,data in release.items()})
    raw=encode(intro)
    trust=dict(sequence=1,digest=digest(raw),chain=chain,genesis=genesis)
    files={'/release/'+k:v for k,v in release.items()}
    files['/gate.js']=b'const TRUST='+encode(trust)+b';\n'+(HERE/'introduction.js').read_bytes()
    files['/']=b'<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1"><p>Checking / Verification</p><script src="/gate.js"></script>'
    return files,origin+'/#'+quote(raw)


def listener(v6,port=0):
    s=socket.socket(socket.AF_INET6 if v6 else socket.AF_INET)
    s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    s.bind(('::1' if v6 else '127.0.0.1',port))
    return s


async def trial(root,archive,assets,chrome):
    public=root/'public'
    public.mkdir()
    pins=root/'pins'
    keys=materialize(archive,public,pins)
    ctx,pin=tls(root)
    app_sock,proof_sock=listener(True),listener(False)
    ap,pp=app_sock.getsockname()[1],proof_sock.getsockname()[1]
    origin=f'https://[::1]:{ap}'
    authority=f'127.0.0.1:{pp}'
    start=time.time_ns()
    end=start+window.DURATION_NS
    db=root/'state'
    ro.inventory(db,keys,36,36*ro.MAX)
    files,url=build(assets,public,pins,keys,origin,authority,start,end)
    assert (files,url)==build(assets,public,pins,keys,origin,authority,start,end)
    meter.prepare(db,files)
    window.arm(db,authority,origin,utc_window=(start,end))
    def totals():
        with closing(ro.connect(db)) as c:
            return c.execute('select reads,?-static_budget.remaining,36-quota.remaining,deadline '
                     'from static_budget,quota,trial',(meter.LIMIT,)).fetchone()
    deadline=totals()[3]
    records=[]
    runners=[]
    async def launch(a,p):
        proof=window.application(public,db,authority,origin)
        @web.middleware
        async def fault(req,handler):
            res=await handler(req)
            if len(records)==26:
                partial=web.StreamResponse(headers=res.headers)
                partial.content_length=len(res.body)
                await partial.prepare(req)
                await partial.write(res.body[:16384])
                records.append(16384)
                await asyncio.sleep(.1)
                req.transport.close()
                return partial
            records.append(len(res.body))
            return res
        proof.middlewares.append(fault)
        for app,sock in [(meter.application(db,authority,origin,files),a),(proof,p)]:
            runner=web.AppRunner(app,access_log=None)
            runners.append(runner)
            await runner.setup()
            await web.SockSite(runner,sock,ssl_context=ctx).start()
    async def close():
        while runners:await runners.pop().cleanup()
    await launch(app_sock,proof_sock)
    monitor=asyncio.create_task(window.cutoff(db,authority,origin,close))
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=str(chrome),args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking'])
            for i,locale in enumerate(('en-CA','fr-CA','fr-CA')):
                page=await browser.new_page(locale=locale,**(dict(viewport=dict(width=375,height=667),is_mobile=True,has_touch=True) if i else {}))
                page.on('console',lambda m:print(m.text[:120],flush=True) if m.type=='error' else None)
                t=time.monotonic()
                await page.goto(url)
                for attempt in range(2 if i==2 else 1):
                    await page.locator('#verify').click()
                    await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",timeout=115000)
                    status=await page.get_attribute('body','data-state')
                    print(locale,status,round(time.monotonic()-t,3),totals()[:3],flush=True)
                    if i==2 and not attempt:
                        assert status=='failed' and totals()[2]==27
                        before=totals()
                        await close()
                        await launch(listener(True,ap),listener(False,pp))
                        assert before==totals()
                    else:
                        assert status=='verified'
                        await page.locator('#share').click()
                        url=await page.locator('#portable').input_value()
                        assert url.startswith(origin+'/#')
                await page.close()
            await browser.close()
        assert len(records)==totals()[2]==36 and deadline==totals()[3]
        assert totals()[1]<=meter.LIMIT
        window.stop(db)
        await asyncio.wait_for(monitor,5)
        for family,host,port in [(socket.AF_INET6,'::1',ap),(socket.AF_INET,'127.0.0.1',pp)]:
            with socket.socket(family) as s:assert s.connect_ex((host,port))!=0
        print('PASS proof bytes',sum(records),'static requests, bytes, proof reads',totals()[:3],'both listeners closed')
    finally:
        window.stop(db)
        await monitor
        await close()


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(trial(Path(tmp),*map(Path,sys.argv[1:])))
