"""After the scenario shuts down, read only from a restarted local Helia store."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from aiohttp import web, ClientSession
from playwright.async_api import async_playwright
from build import build


async def exercise(data, provider, dest):
    pins = json.loads((data/'continuity.json').read_bytes())
    log = []
    async with ClientSession() as http:
        async def fetch(request):
            cid = request.match_info['cid']
            async with http.get(provider+'/ipfs/'+cid+'?format=raw') as response:
                response.raise_for_status()
                body = await response.read()
                log.append((cid,len(body)))
                return web.Response(body=body,headers={'Cache-Control':'no-store'})

        async def anchor(request):
            return web.json_response({'pins':pins['anchor'],'providers':[base]})

        app = web.Application()
        app.router.add_get('/chain.json',anchor)
        app.router.add_get('/ipfs/{cid:bafkrei[a-z2-7]+}',fetch)
        build(dest)
        app.router.add_static('/',dest)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        base='http://127.0.0.1:'+str(runner.addresses[0][1])
        try:
            async with async_playwright() as p:
                browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
                for h in (5,14,21):
                    root=pins['roots'][h-1]
                    async with http.get(provider+'/ipfs/'+root+'?format=raw') as r:
                        manifest=json.loads(await r.read())
                    async with http.get(provider+'/ipfs/'+manifest['seals'][-1]+'?format=raw') as r:
                        seal=json.loads(await r.read())
                    from cryptogenesis.submission import transaction_id
                    tx=transaction_id(seal['native_block']['body']['transactions'][0])
                    log.clear()
                    page=await browser.new_page()
                    await page.goto(base+'/index.html#receipt/'+root+'/'+tx)
                    await page.wait_for_function("!busy && (checking || msg==='missing' || msg==='fail')",timeout=180000)
                    expected={root,manifest['profile'],*manifest['seals'],*manifest['receipts'],*manifest['checkpoints']}
                    valid=await page.evaluate('id=>checking && !db && !channel && receipt.id===id',tx)
                    if not valid or set(c for c,_ in log)!=expected or len(log)!=len(expected):
                        raise ValueError('cold read or coverage')
                    print(json.dumps(dict(height=h,blocks=len(log),bytes=sum(n for _,n in log),tx=tx)),flush=True)
                    await page.close()
                await browser.close()
        finally:
            await runner.cleanup()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(exercise(Path(sys.argv[1]),'http://127.0.0.1:'+str(int(sys.argv[2])),Path(tmp)))
