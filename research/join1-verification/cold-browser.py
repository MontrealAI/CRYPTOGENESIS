"""Start only a replacement gateway on a cold, recovered NODE archive."""
import asyncio, json, os, sys, tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from directory import trust, signed, Ed25519PrivateKey, raw, sha
from node import node

async def exercise(website, kit, work):
    evidence=kit/'research/genesis_test/join/native/multiuser/live/continuous/evidence/earnings.json'
    history=json.loads(evidence.read_bytes())
    events=history['events']
    pins=history['pins']
    origin='http://127.0.0.1:8875'
    first='http://127.0.0.1:8876'
    second='http://127.0.0.1:8877'
    key=Ed25519PrivateKey.generate()
    anchor=trust(pins,origin,[first,second],key.public_key().public_bytes_raw())
    room=sha(raw(json.loads(anchor)['session']))
    directory=work/'routes.json'
    directory.write_bytes(signed(anchor,key,dict(gateways=[second],proofs=[second],signals=[]),2,13,events[-1]['root']))
    del key
    async def root(req):
        return web.FileResponse(website/'index.html')
    async def file(req):
        return web.Response(body=anchor)
    app=web.Application()
    app.router.add_get('/',root)
    app.router.add_get('/trust.json',file)
    app.router.add_static('/',website)
    async def start(app,port):
        runner=web.AppRunner(app,access_log=None)
        await runner.setup()
        await web.TCPSite(runner,'127.0.0.1',port).start()
        return runner
    site=await start(app,8875)
    try:
        async with async_playwright() as driver:
            browser=await driver.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--disable-gpu'])
            for mode,h,lang in [('direct',11,'fr'),('relay',13,'en')]:
                folder=kit/'received'/mode
                assert json.loads((folder/'head').read_bytes())['root']==events[-1]['root']
                server=await start(node(origin,room,mirror=folder,directory=directory),8877)
                try:
                    page=await browser.new_page()
                    reads=set()
                    failed=[]
                    def response(r):
                        if r.url.startswith(second+'/ipfs/') and r.status==200:
                            reads.add(r.url.split('/ipfs/')[1].split('?')[0])
                    page.on('response',response)
                    page.on('requestfailed',lambda req:failed.append(req.url))
                    row=events[h-1]
                    await page.goto(f"{origin}/?{lang}&net={sha(anchor)}#receipt/{room}/{row['root']}/{row['tx']}")
                    await page.locator('#proof h2').wait_for(timeout=180000)
                    result=await page.locator('#proof').text_content()
                    assert all(row[k] in result for k in ('tx','settlement','root','block'))
                    assert first+'/routes.json' in failed and row['receipt'] in reads and len(reads)>=h*3+2
                    print(browser.version,mode,h,lang,'CIDs',len(reads),row['tx'],row['receipt'],row['settlement'],flush=True)
                    await page.close()
                finally:
                    await server.cleanup()
            await browser.close()
    finally:
        await site.cleanup()
with tempfile.TemporaryDirectory() as work:
    asyncio.run(exercise(Path(sys.argv[1]),Path(sys.argv[2]),Path(work)))
