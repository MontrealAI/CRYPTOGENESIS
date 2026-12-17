"""Acceptance through the real browser UI. No browser profile or wallet export is logged."""
import asyncio
import json
import secrets
import sys
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from gateway import gateway

async def run(client,spool,chrome,control):
    origin='http://127.0.0.1:8764'
    def read():
        return json.loads((spool/'out/feed').read_bytes())
    async def start():
        app=web.AppRunner(gateway(client,spool,origin,20),access_log=None)
        await app.setup()
        await web.TCPSite(app,'127.0.0.1',8764).start()
        return app
    async def wait(page,expr,timeout=140000):
        try:
            await page.wait_for_function(expr,timeout=timeout)
        except Exception:
            print('Failed at',expr,await page.locator('#status').inner_text(),flush=True)
            raise
    async def new(b):
        p=await b.new_page(viewport={'width':390,'height':844})
        p.on('pageerror',lambda e:print('Page error',str(e)[:100],flush=True))
        return p
    async def send(p,amount,expected):
        await p.locator('#pay').click()
        await p.locator('#to').fill('bob')
        await p.locator('#amount').fill(str(amount))
        await p.locator('#send').click()
        await wait(p,"document.querySelector('#pendingid').textContent.length>60")
        print('Submitted',await p.locator('#pendingid').inner_text(),flush=True)
        await wait(p,f"document.querySelector('#balance').textContent==='{expected}' && !document.querySelector('#verify').disabled")
        await p.locator('#verify').click()
        await p.locator('#proof #link').wait_for(state='visible',timeout=120000)
        print('Verified payment',expected,await p.locator('#cert').inner_text(),flush=True)
        return (await p.locator('#ref').text_content()).split()[0]
    server=await start()
    try:
        async with async_playwright() as driver:
            b=await driver.chromium.launch(executable_path=chrome,args=[
                '--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
            try:
                watcher=await new(b)
                await watcher.goto(origin+'/?en')
                await wait(watcher,"document.querySelector('#join').hasAttribute('href')")
                h=len(read()['entries'])
                href=await watcher.locator('#join').get_attribute('href')
                print('Connected',h,flush=True)
                p=await new(b)
                await p.goto(origin+href)
                await p.locator('#create').click()
                await wait(p,"!document.querySelector('#get').disabled")
                print('Created',flush=True)
                # The wallet stays open across multiple 20-second access leases.
                first_until=await p.evaluate("cfg.expiry")
                await wait(p,"Date.now()>"+str(first_until)+" && cfg.expiry>Date.now()")
                print('Access renewed past initial expiry',flush=True)
                await watcher.context.set_offline(True)
                await p.locator('#get').click()
                await wait(p,"document.querySelector('#balance').textContent==='100' && !document.querySelector('#pay').disabled")
                print('Claim certified',flush=True)
                for name,value in dict(job='reconciliation-study',worker='alice',reviewer='bob',
                                       arbiter='recipient',amount='15',spec='Reconcile the TEST payments').items():
                    await p.locator('#job-'+name).fill(value)
                await p.locator('#previewJob').click()
                await wait(p,"!document.querySelector('#signJob').hidden",30000)
                review=await p.locator('#review').text_content()
                assert 'Reconcile the TEST payments' not in review and '15' in review
                print('Job preview only, no escrow counted',flush=True)
                tx=await send(p,7,84)
                assert read()['entries'][h+1]['ids']==[tx]
                await p.locator('#recovery summary').click()
                password=secrets.token_hex(24)
                await p.locator('#savePass').fill(password)
                async with p.expect_download() as event:
                    await p.locator('#backup').click()
                downloaded=await event.value
                payload=(await downloaded.path()).read_bytes()
                await p.context.close()
                await watcher.context.set_offline(False)
                await wait(watcher,f"document.querySelectorAll('.row').length==={h+2} && document.querySelector('#join').hasAttribute('href')")
                print('Caught up',h+2,flush=True)
                await server.cleanup()
                await wait(watcher,"!document.querySelector('#join').hasAttribute('href')")
                print('Relay absent, join disabled',flush=True)
                (control/'restart').touch(exist_ok=False)
                async with asyncio.timeout(180):
                    while not (control/'continued').exists():
                        await asyncio.sleep(1)
                server=await start()
                await wait(watcher,"document.querySelector('#join').hasAttribute('href')")
                assert await watcher.locator('#join').get_attribute('href')==href
                print('Same room after relay restart',flush=True)
                await watcher.context.close()
                p=await new(b)
                await p.goto(origin+href.replace('?en','?fr'))
                await p.locator('#restore').click()
                await p.locator('#file').set_input_files(dict(name='backup.json',mimeType='application/json',buffer=payload))
                await p.locator('#pass').fill(password)
                await p.locator('#importNow').click()
                await wait(p,"document.querySelector('#balance').textContent==='84' && !document.querySelector('#verify').disabled")
                await p.locator('#verify').click()
                await p.locator('#proof #link').wait_for(state='visible',timeout=120000)
                assert (await p.locator('#ref').text_content()).startswith(tx)
                print('Restored and verified original ID',tx,flush=True)
                second=await send(p,5,70)
                assert read()['entries'][h+2]['ids']==[second] and tx!=second
                assert len(read()['entries'])==h+3
                print('Passed at',h+3,flush=True)
            finally:
                await b.close()
    finally:
        await server.cleanup()


if __name__=='__main__':
    asyncio.run(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4])))
