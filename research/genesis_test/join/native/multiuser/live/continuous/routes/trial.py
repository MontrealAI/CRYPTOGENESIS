"""Two local node listeners, a static site and real native wallet workers. No public routes."""
from contextlib import AsyncExitStack
from pathlib import Path
import asyncio
import json
import os
import sys
from aiohttp import web, ClientSession
from playwright.async_api import async_playwright
from directory import trust, signed, Ed25519PrivateKey
from node import node
from gateway import descriptor, sha


async def trial(site, work, chrome):
    spool=work/'spool'
    out=spool/'out'
    pins=json.loads((out/'pins').read_bytes())
    key=Ed25519PrivateKey.generate()
    home,a,b,c=['http://127.0.0.1:'+str(i) for i in (8764,8771,8772,8773)]
    room=sha(descriptor(pins,home))
    anchor=trust(pins,home,[a,b],key.public_key().public_bytes_raw())
    url=home+'/?net='+sha(anchor)
    path=work/'routes.json'
    def publish(version,gateways,proofs):
        path.write_bytes(signed(anchor,key,dict(gateways=gateways,proofs=proofs,signals=[b]),
                                version,1,pins['cid']))
    publish(1,[a,b],[a,b])
    print('Room',room,pins['chain'],flush=True)
    async with AsyncExitStack() as stack:
        async def start(app,origin):
            r=web.AppRunner(app,access_log=None)
            await r.setup()
            stack.push_async_callback(r.cleanup)
            await web.TCPSite(r,'127.0.0.1',int(origin.rsplit(':',1)[1])).start()
            return r

        async def root(req):
            return web.FileResponse(site/'index.html')
        async def file(req):
            return web.Response(body=anchor)
        app=web.Application()
        app.router.add_get('/',root)
        app.router.add_get('/trust.json',file)
        app.router.add_static('/',site)
        await start(app,home)
        first=await start(node(home,room,spool=spool,directory=path),a)
        await start(node(home,room,spool=spool,directory=path,signal=True),b)
        await start(node(home,room,spool=spool),c)
        driver=await stack.enter_async_context(async_playwright())
        browser=await driver.chromium.launch(executable_path=chrome,args=['--disable-gpu',
                '--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        stack.push_async_callback(browser.close)
        print('Browser',browser.version)
        async def fresh(target,phone=False):
            p=await browser.new_page(viewport=({'width':390,'height':844} if phone else {'width':1280,'height':900}))
            p.on('pageerror',lambda e:print('Page error',str(e)[:160]))
            p.set_default_timeout(90000)
            await p.goto(target)
            return p

        async def wait(p,expr,timeout=120000):
            try:
                await p.wait_for_function(expr,timeout=timeout)
            except Exception:
                print('Failed',expr,await p.locator('#status').inner_text(),await p.evaluate('routes.status()'))
                raise

        async def join(lang,phone=False):
            p=await fresh(url+'&'+lang,phone)
            await wait(p,"document.querySelector('#join').hasAttribute('href')")
            print('Join',lang,await p.locator('#status').inner_text(),await p.evaluate('routes.status()'))
            return p

        async def wallet(p):
            w=await fresh(home+await p.locator('#join').get_attribute('href'))
            await w.locator('#create').click()
            await wait(w,"!document.querySelector('#get').disabled")
            await w.locator('#get').click()
            await wait(w,"document.querySelector('#balance').textContent==='100'&&!document.querySelector('#pay').disabled")
            print('Grant',await w.locator('#balance').text_content())
            return w

        async def pay(w,amount,expected,pause=False):
            await w.locator('#pay').click()
            await w.locator('#to').fill('bob')
            await w.locator('#amount').fill(str(amount))
            if pause:
                (work/'pause').touch(exist_ok=False)
            async with w.expect_request(lambda r:r.method=='POST' and '/submit/' in r.url) as event:
                await w.locator('#send').click()
            req=await event.value
            body=req.post_data
            tx=json.loads(body)['id']
            print('Submitted',req.url.split('/submit/')[0],tx)
            if pause:
                try:
                    await wait(w,"!busy && pending?.queued===true",45000)
                    await w.locator('#refresh').click()
                    await wait(w,"msg==='closed'&&!busy",30000)
                    assert tx in await w.locator('#pendingid').text_content()
                    async with ClientSession() as s:
                        async with s.post(req.url,data=body,headers={'Origin':home,'Content-Type':'application/json'}) as r:
                            assert r.status==503
                    print('Paused',await w.locator('#status').inner_text(),tx,'HTTP 503')
                finally:
                    (work/'return').touch()
            await wait(w,f"document.querySelector('#balance').textContent==='{expected}'&&!document.querySelector('#verify').disabled",180000)
            await w.locator('#verify').click()
            await w.locator('#proof #link').wait_for(state='visible')
            assert tx in await w.locator('#ref').text_content()
            async with ClientSession() as s:
                async with s.post(req.url,data=body,headers={'Origin':home,'Content-Type':'application/json'}) as r:
                    assert (await r.json())=={'known':tx}
            root=await w.evaluate('receipt.cid')
            print('Verified',await w.locator('#cert').inner_text(),root,tx,expected,'identical POST known')
            return '#receipt/'+room+'/'+root+'/'+tx

        watcher=await join('en')
        one=await wallet(watcher)
        ref=await pay(one,7,84)
        await one.context.close()
        await watcher.context.close()
        await first.cleanup()
        print('A stopped before new browser contexts')
        second=await join('fr',True)
        old=await fresh(url+'&fr'+ref,True)
        await old.locator('#proof h2').wait_for()
        print('Cold receipt',await old.locator('#proof h2').inner_text(),await old.evaluate('routes.status()'))
        await old.context.close()
        publish(2,[c],[c])
        assert await second.evaluate('(async()=>{await routes.refresh();return routes.status().version})()')==2
        await wait(second,"routes.status().gateway?.endsWith(':8773')")
        print('Replacement learned',await second.evaluate('routes.status()'))
        two=await wallet(second)
        await pay(two,5,86,True)
        await two.context.close()
        await second.context.close()
        third=await join('en')
        old=await fresh(url+'&en'+ref)
        await old.locator('#proof h2').wait_for()
        print('Cold receipt',await old.locator('#proof h2').inner_text())
        await old.context.close()
        three=await wallet(third)
        await pay(three,3,88)
        await three.context.close()
        print('PASS · private shared-spool trial')


if __name__=='__main__':
    asyncio.run(trial(Path(sys.argv[1]),Path(sys.argv[2]),os.environ['CHROMIUM']))
