"""Local only. Serve a pinned test kit over loopback, never sign in the harness."""
import asyncio, hashlib, json, os, tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from build import build

async def run(out):
    with tempfile.TemporaryDirectory() as tmp, open(out/'build.json','x') as manifest:
        root=Path(tmp)
        json.dump(build(root),manifest,indent=2)
        app=web.Application()
        app.router.add_static('/',root)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        base='http://127.0.0.1:'+str(runner.addresses[0][1])
        async with async_playwright() as p:
            browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--disable-background-timer-throttling'])
            page=await browser.new_page()
            page.on('console',lambda m:print(m.text,flush=True) if m.text.startswith('CHECK') else None)
            await page.goto(base+'/lab.html')
            ev=page.evaluate
            await ev('async()=>{window.seats=await setup()}')
            await ev("async()=>{await block(await wallets[0]('payment','alice',7));await reconcile(pins.cid);await upgrade('compute')}")
            await ev("""async()=>{
            await block(await wallets[0]('operation','job_commission'))
            await block(await wallets[1]('operation','job_submit'))
            await change(3,4,seats)
            await upgrade('commerce')
            await block(await wallets[2]('operation','job_review'))
            await block(await wallets[0]('operation','job_accept'))
            const paid=await wallets[1]('operation','job_settle')
            await block(paid)
            checks.push(await gov('reject',paid))
            await change(2,5,seats)
            await block(await wallets[1]('payment','bob',5))
            }""")
            (out/'trial.json').write_text(await ev('JSON.stringify({history:doc,checks,states,work})'))
            await browser.close()
        await runner.cleanup()

if __name__=='__main__':
    import sys
    out=Path(sys.argv[1])
    out.mkdir(mode=0o700)
    asyncio.run(run(out))
