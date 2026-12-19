"""Loopback-only #233 field budget. Test faults live outside the reader."""
import asyncio, json, mimetypes, os, socket, ssl, sys, tempfile, time
from contextlib import closing
from pathlib import Path
from aiohttp import ClientSession, web
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import archive_window as window
from reader_trial import bundle, materialize, tls, ro, witness, link


async def gateway(root,origin,port,mode):
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(root/'cert',root/'key')
    sock=socket.socket()
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    sock.bind(('127.0.0.1',port))
    port=sock.getsockname()[1]
    authority=f'127.0.0.1:{port}'
    state=root/'budget'
    if mode=='first':
        window.arm(state,authority,origin)
    service=ro if mode=='corrupt' else window
    app=service.application(root/'public',state,authority,origin)
    count=0
    @web.middleware
    async def observe(req,handler):
        nonlocal count
        res=await handler(req)
        count+=1
        size=len(res.body)
        if mode=='corrupt' and count==1:
            res.body=bytes([res.body[0]^1])+res.body[1:]
        if mode=='cut' and count==9:
            partial=web.StreamResponse(headers=res.headers)
            partial.content_length=size
            await partial.prepare(req)
            await partial.write(res.body[:16384])
            print(req.method,16384,'partial',flush=True)
            await asyncio.sleep(.1)
            req.transport.close()
            return partial
        print(req.method,size,flush=True)
        return res
    app.middlewares.append(observe)
    runner=web.AppRunner(app,access_log=None)
    await runner.setup()
    await web.SockSite(runner,sock,ssl_context=ctx).start()
    print(port,flush=True)
    if service is window:
        await window.cutoff(state,authority,origin,runner.cleanup)
    else:
        await asyncio.Event().wait()


async def run(root,archive,assets,chrome,negative):
    public=root/'public'
    public.mkdir()
    pins=root/'pins'
    keys=materialize(archive,public,pins)
    ctx,pin=tls(root)
    files={}
    sent=[]
    async def serve(req):
        name=req.match_info['name']
        if name not in files:raise web.HTTPNotFound()
        sent.append((name,len(files[name]),time.monotonic()))
        return web.Response(body=files[name],content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream')
    ui=web.Application()
    ui.router.add_get('/CRYPTOGENESIS/history/{name:.*}',serve)
    front=web.AppRunner(ui,access_log=None)
    await front.setup()
    await web.TCPSite(front,'127.0.0.1',0,ssl_context=ctx).start()
    origin='https://127.0.0.1:'+str(front.addresses[0][1])
    db=root/'budget'
    limit=10 if negative else 36
    ro.inventory(db,keys,limit,limit*ro.MAX)
    if negative:ro.enable(db,True)
    def remaining():
        with closing(ro.connect(db)) as c:
            n,b=c.execute('select remaining,bytes from quota').fetchone()
            assert b==n*ro.MAX
            return n
    child=None
    port=0
    records=[]
    async def stop():
        nonlocal child
        if child is not None:
            if child.returncode is None:child.terminate()
            out,_=await child.communicate()
            records.extend(out.decode().splitlines())
            child=None
            with socket.socket() as probe:
                assert probe.connect_ex(('127.0.0.1',port))!=0
    async def launch(mode):
        nonlocal child,port
        await stop()
        child=await asyncio.create_subprocess_exec(sys.executable,'-I','-B',str(HERE/'budget_trial.py'),
             'gateway',str(root),origin,str(port),mode,stdout=asyncio.subprocess.PIPE)
        port=int(await asyncio.wait_for(child.stdout.readline(),10))
    try:
        await launch('corrupt' if negative else 'first')
        base=f'https://127.0.0.1:{port}'
        files.update(bundle(assets,public,pins,keys,base))
        trust=ssl.create_default_context(cafile=str(root/'cert'))
        async with ClientSession(headers={'Origin':origin}) as c:
            for path in ('/','/admin','/feed','/validator','/submit','/ipfs/'+link.cid(b'other')):
                async with c.get(base+path,ssl=trust) as r:assert r.status==404
            async with c.post(base+'/ipfs/'+keys[0],ssl=trust) as r:assert r.status==(405 if negative else 404)
        assert remaining()==limit
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=str(chrome),
                args=['--disable-background-networking','--ignore-certificate-errors-spki-list='+pin])
            async def visit(lang,mode):
                sent.clear()
                page=await browser.new_page(locale=lang,service_workers='block',
                    **(dict(viewport=dict(width=375,height=667),is_mobile=True,has_touch=True) if lang=='fr-CA' else {}))
                calls=[]
                errors=[]
                page.on('request',lambda r:calls.append(r.url))
                page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
                start=time.monotonic()
                await page.goto(origin+'/CRYPTOGENESIS/history/index.html')
                assert await page.get_attribute('html','lang')==lang[:2]
                async def click(expected,n):
                    before=remaining()
                    t=time.monotonic()
                    await page.locator('#verify').click()
                    await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",timeout=120000)
                    state=await page.get_attribute('body','data-state')
                    now=time.monotonic()
                    print(json.dumps(dict(lang=lang,mode=mode,state=state,remaining=remaining(),
                        click_s=round(now-t,3),open_s=round(now-start,3),ui_body=sum(x[1] for x in sent),
                        ui_requests=len(sent),last_ui_request_s=round(sent[-1][2]-start,3))),flush=True)
                    assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    assert state==expected and before-remaining()==n,errors
                    assert await page.locator('code').text_content()==(witness.SPEC['tx'] if state=='verified' else '')
                if mode=='cut':
                    await click('failed',9)
                    assert remaining()==9
                    await launch('plain')
                    assert remaining()==9
                await click('failed' if negative else 'verified',1 if mode=='corrupt' else 9)
                if negative:
                    assert any(('digest' if mode=='corrupt' else 'Unverified TEST data') in m for m in errors),errors
                wanted=[base+'/ipfs/'+k+'?format=raw' for k in keys]
                assert [u for u in calls if not u.startswith(origin+'/')]==(wanted[:1] if mode=='corrupt' else wanted*(2 if mode=='cut' else 1))
                await page.close()
            if negative:
                await visit('en-CA','corrupt')
                files['verify.js']=files['verify.js'].replace(witness.SPEC['tx'].encode(),b'0'*64)
                await visit('fr-CA','wrong')
            else:
                await visit('en-CA','cold')
                await visit('fr-CA','cold')
                await launch('cut')
                assert remaining()==18
                await visit('fr-CA','cut')
            await browser.close()
        await launch('corrupt' if negative else 'plain')
        assert remaining()==0
        async with ClientSession(headers={'Origin':origin}) as c:
            async with c.get(base+'/ipfs/'+keys[0]+'?format=raw',ssl=trust) as r:assert r.status==503
        if not negative:
            window.stop(db)
            assert await asyncio.wait_for(child.wait(),5)==0
        await stop()
        assert len(records)==limit and all(x.startswith('GET ') for x in records)
        assert sum('partial' in x for x in records)==int(not negative)
        print('PASS',limit,'reads',sum(int(x.split()[1]) for x in records),'proof body bytes written, stop confirmed',flush=True)
    finally:
        ro.enable(db,False)
        await stop()
        await front.cleanup()


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    if sys.argv[1]=='gateway':
        asyncio.run(gateway(Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]),sys.argv[5]))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(run(Path(tmp),*map(Path,sys.argv[1:4]),negative=sys.argv[4]=='negative'))
