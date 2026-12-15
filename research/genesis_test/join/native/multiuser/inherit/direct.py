"""Two disposable browser contexts. Disable raw HTTP during the direct read."""
import asyncio, json, os, sys, tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from build import build, base
from scenario import Relay, require
sys.path.insert(0,str(base))
from loopback_stun import sock

async def run(out,root):
    build(root)
    relay=Relay(root)
    relay.data=out/'blocks'
    app=web.Application()
    app.router.add_get('/mesh',relay.socket)
    app.router.add_get('/ipfs/{cid:bafkrei[a-z2-7]+}',relay.raw)
    app.router.add_static('/',root)
    runner=web.AppRunner(app)
    await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    origin='http://127.0.0.1:'+str(runner.addresses[0][1])
    anchor=json.loads((out/'anchor.json').read_bytes())
    cfg=dict(pins=anchor,direct=True,relays=[origin],ice=['stun:127.0.0.1:'+str(sock.getsockname()[1])])
    async with async_playwright() as p:
        browser=await p.webkit.launch() if os.getenv('WEBKIT') else await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        try:
            a,b=await asyncio.gather(browser.new_page(),browser.new_page())
            for w in [a,b]:
                await w.goto(origin+'/lab.html')
                await w.evaluate("cfg=>enablePeers(cfg,'observer')",cfg)
            async def replay(w):
                return await w.evaluate("""async pin=>{
                  const r=role()
                  try{
                    const data=await fetchParts(location.origin,pin.cid,1)
                    const rows=await r('recover',data.parts,pin)
                    await retainHistory(data)
                    return {tip:rows[0].receipt.block_hash,bytes:data.bytes,...await directPeer.report()}
                  }finally{r.close()}
                }""",anchor)
            first=await replay(a)
            for _ in range(50):
                if await b.evaluate('Array.from(directPeer.links.values()).some(x=>x.open)'):break
                await asyncio.sleep(.4)
            print(await b.evaluate('directPeer.report()'),flush=True)
            relay.online=False
            direct=await replay(b)
            require(direct['bytes']==0 and direct['chunkRx']==first['bytes'] and
                    any(x['path']=='direct' for x in direct['selected']),'no exclusive direct exchange')
            await a.close()
            await b.evaluate('directPeer.close()')
            relay.online=True
            fallback=await replay(b)
            require(fallback['bytes']==first['bytes'] and direct['tip']==fallback['tip']==anchor['tip'],'fallback')
            (out/'direct.json').write_text(json.dumps(dict(direct=direct,fallback=fallback),indent=2)+'\n')
        finally:
            await browser.close()
            await runner.cleanup()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(run(Path(sys.argv[1]),Path(tmp)))
