"""Continue the completed private trial once, using the worker's actual UI and earnings."""
import asyncio
from contextlib import asynccontextmanager
import json
import os
from pathlib import Path
import secrets
import sys

from aiohttp import web
from playwright.async_api import async_playwright
from check_work import audit,require,HERE
from gateway import descriptor,sha
from ingress import configure,pinned
from work_trial import ORIGIN,Trial
from service import authenticate,rebuild


def read(path):
    return json.loads(path.read_bytes())


def checkpoint(root,height,expected):
    body=authenticate(root/'state')
    _,tip,_=rebuild(body['saved'])
    require(tip['height']==height and tip['cid']==expected,'Wrong clean handoff')
    return body['identity']


@asynccontextmanager
async def signer(root,chrome,height):
    feed=root/'spool/out/feed'
    old=read(feed)
    require(old['closed'] and len(old['entries'])==height,'Expected paused prefix')
    identity=checkpoint(root,height,old['entries'][-1]['cid'])
    proc=await asyncio.create_subprocess_exec(sys.executable,'-u',HERE.parent/'restart/service.py',
        'resume',root/'kit',root/'state',chrome,'--exchange',root/'spool')
    try:
        async with asyncio.timeout(240):
            while True:
                require(proc.returncode is None,'Signer unavailable')
                f=read(feed)
                if not f['closed'] and f['online']==3:
                    require(f['entries']==old['entries'],'Prefix changed at restart')
                    break
                await asyncio.sleep(.5)
        yield
    finally:
        if proc.returncode is None:
            proc.terminate()
        require(await asyncio.wait_for(proc.wait(),300)==0,'Unclean exit')
    current=read(feed)
    require(current['closed'] and current['entries'][:-1]==old['entries'],'Expected exactly one block')
    require(checkpoint(root,height+1,current['entries'][-1]['cid'])==identity,'Different identity')


async def proof(page,h,tx):
    await page.locator('#verify').click()
    await page.locator('#proof #link').wait_for(state='visible')
    cert=await page.locator('#cert').inner_text()
    require(f' {h} · 3 ' in cert and (await page.locator('#ref').text_content()).split()[0]==tx,
            'Different receipt or certificate')
    print('Verified',cert,tx,flush=True)


async def pay(page,amount,balance,height):
    await page.click('#pay')
    await page.fill('#to','bob')
    await page.fill('#amount',str(amount))
    async with page.expect_response(lambda r:'/submit/' in r.url) as event:
        await page.click('#send')
    response=await event.value
    require(response.status==200,'Payment was not acknowledged')
    tx=(await response.json())['queued']
    await page.wait_for_function("id=>document.querySelector('#pendingid').textContent.includes(id)",arg=tx)
    print('Pending',tx,flush=True)
    await page.wait_for_function("n=>document.querySelector('#balance').textContent===n && !document.querySelector('#verify').disabled",arg=str(balance))
    await proof(page,height,tx)
    return tx


async def participants(root,chrome,room,driver,report):
    home=root/'home'
    trial=Trial(home,chrome,room,driver)
    password=secrets.token_hex(24)
    browser=await driver.chromium.launch(executable_path=chrome,env={**os.environ,'HOME':str(home)},
        args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
    try:
        async with signer(root,chrome,11):
            watcher=await browser.new_page()
            watcher.set_default_timeout(240000)
            await watcher.goto(ORIGIN+'/?en')
            await watcher.wait_for_function("document.querySelectorAll('#events .row').length===11 && document.querySelector('#join').hasAttribute('href')")
            href=await watcher.locator('#join').get_attribute('href')
            require(href=='/wallet.html?en#'+room,'Watcher room mismatch')
            await watcher.context.set_offline(True)
            async with trial.wallet('worker') as p:
                require(await p.locator('#balance').text_content()=='134','Expected settled worker')
                await proof(p,11,report['events'][-1]['tx'])
                first=await pay(p,7,118,12)
                await p.click('#recovery summary')
                await p.fill('#savePass',password)
                async with p.expect_download() as event:
                    await p.click('#backup')
                backup=await event.value
                payload=(await backup.path()).read_bytes()
                await backup.delete()
                require(set(json.loads(payload))=={'version','salt','iv','box'},'Unexpected backup')
        async with signer(root,chrome,12):
            p=await browser.new_page(viewport={'width':390,'height':844})
            p.set_default_timeout(240000)
            await p.goto(ORIGIN+href)
            await p.click('#restore')
            await p.locator('#file').set_input_files(dict(name='backup.json',mimeType='application/json',buffer=payload))
            await p.fill('#pass',password)
            await p.click('#importNow')
            await p.wait_for_function("document.querySelector('#balance').textContent==='118' && !document.querySelector('#verify').disabled")
            require(await p.locator('#account').text_content()==(home/'worker.address').read_text(),'Wrong wallet')
            await proof(p,12,first)
            second=await pay(p,5,104,13)
            require(second!=first,'New payment reused an ID')
            await p.context.close()
            await watcher.context.set_offline(False)
            await watcher.wait_for_function("document.querySelectorAll('#events .row').length===13 && document.querySelector('#join').hasAttribute('href')")
            require(await watcher.locator('#join').get_attribute('href')==href,'Room changed')
            links=await watcher.locator('#events .row').evaluate_all('rows=>rows.map(row=>row.href)')
            require(all(any(link.endswith('/'+tx) for link in links) for tx in (first,second)),'Missing payment')
            print('Watcher caught up from 11 to 13',flush=True)
    finally:
        await browser.close()


async def main(root,chrome):
    os.umask(0o077)
    data=read(root/'state/reader.json')
    report=audit(data)
    require(report['state']=='settled' and report==read(root/'final.json'),'Expected original settled Job')
    room=sha(descriptor(data['pins'],ORIGIN))
    require(checkpoint(root,11,data['root'])['pins']==data['pins'],'Room changed')
    (root/'earnings-trial').mkdir(mode=0o700)
    relay=pinned(root/'site/client',root/'spool',ORIGIN,room,work_ui=True)
    runner=web.AppRunner(relay,access_log=None)
    await runner.setup()
    try:
        home=root/'home'
        await web.TCPSite(runner,'127.0.0.1',8765,ssl_context=configure(home/'test.pem',home/'test.key')).start()
        async with async_playwright() as driver:
            await participants(root,chrome,room,driver,report)
    finally:
        await runner.cleanup()


if __name__=='__main__':
    require(__debug__,'Assertions required')
    asyncio.run(main(*map(Path,sys.argv[1:])))
