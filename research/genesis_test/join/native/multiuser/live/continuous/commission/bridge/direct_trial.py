"""Two independent loopback fixtures. No external service, signer or public bind."""
import asyncio, errno, os, socket, ssl, sys, tempfile, time
from pathlib import Path
from contextlib import closing
from aiohttp import ClientSession, web
from playwright.async_api import async_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent))
from entry_trial import build, listener, materialize, meter, ro, tls, window


async def trial(root,archive,assets,chrome,v6):
    host='::1' if v6 else '127.0.0.1'
    literal='[::1]' if v6 else host
    family=socket.AF_INET6 if v6 else socket.AF_INET
    public=root/'public'
    public.mkdir()
    pins=root/'pins'
    keys=materialize(archive,public,pins)
    ctx,pin=tls(root)
    trust=ssl.create_default_context(cafile=str(root/'cert'))
    a,p=listener(v6),listener(v6)
    ap,pp=a.getsockname()[1],p.getsockname()[1]
    origin=f'https://{literal}:{ap}'
    authority=f'{literal}:{pp}'
    db=root/'state'
    ro.inventory(db,keys,36,36*ro.MAX)
    runners=[]
    async def close():
        while runners:await runners.pop().cleanup()
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=str(chrome),args=[
            '--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking','--no-proxy-server'])
        page=await browser.new_page(locale='fr-CA' if v6 else 'en-CA',
            viewport=dict(width=390,height=844),is_mobile=True,has_touch=True)
        page.on("console",lambda m:print(host,m.text[:300],flush=True) if m.type=="error" else None)
        start=time.time_ns()
        end=start+360*10**9
        files,url=build(assets,public,pins,keys,origin,authority,start,end)
        meter.prepare(db,files)
        window.arm(db,authority,origin,utc_window=(start,end))
        args=db,authority,origin
        records=[]
        async def record(req,res):
            if res.status==200:records.append((req.raw_path,len(res.body)))
        gateway=window.application(public,*args)
        gateway.on_response_prepare.append(record)
        for app,sock in [(meter.application(*args,files),a),(gateway,p)]:
            runner=web.AppRunner(app,access_log=None)
            runners.append(runner)
            await runner.setup()
            await web.SockSite(runner,sock,ssl_context=ctx).start()
        monitor=asyncio.create_task(window.cutoff(*args,close))
        try:
            async with ClientSession() as client:
                async with client.get(origin+'/',ssl=trust) as r:
                    assert r.status==200 and await r.read()==files['/']
                async with client.get('https://'+authority+'/ipfs/'+keys[0]+'?format=raw',ssl=trust,
                                      headers={'Origin':'https://other.invalid'}) as r:
                    assert r.status==403
            before=time.monotonic()
            await page.goto(url)
            await page.locator('#verify').click(timeout=45000)
            await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",timeout=330000)
            print(host,await page.inner_text('#status'),round(time.monotonic()-before,3),flush=True)
            assert await page.get_attribute('body','data-state')=='verified'
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert [x for x,n in records]==['/ipfs/'+k+'?format=raw' for k in keys]
            assert sum(n for x,n in records)==1515347
            await page.locator('#share').click()
            assert (await page.locator('#portable').input_value()).startswith(origin+'/#')
            await browser.close()
            window.stop(db)
            await asyncio.wait_for(monitor,30)
            delta=(time.time_ns()-end)/1e6
            assert delta<0 and not window.allowed(*args)
            with closing(ro.connect(db)) as c:
                assert c.execute('select active,remaining from quota').fetchall()==[(0,27)]
                print(host,'static reads and bytes',c.execute('select reads,?-remaining from static_budget',(meter.LIMIT,)).fetchone())
            for port in (ap,pp):
                with socket.socket(family) as s:
                    assert s.connect_ex((host,port))==errno.ECONNREFUSED
            print(host,'PASS nine proofs, both listeners refused, manual cutoff ms from deadline',delta,flush=True)
        finally:
            window.stop(db)
            await monitor
            await close()


async def main():
    async def one(v6):
        with tempfile.TemporaryDirectory() as tmp:
            await trial(Path(tmp),*map(Path,sys.argv[1:]),v6)
    for flag in (True,False):
        await one(flag)


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    asyncio.run(main())
