"""Public fixture only. Cold Chromium with an offline replica on loopback."""
import asyncio,json,lzma,sys,time,tempfile
from pathlib import Path
from unittest.mock import patch
from aiohttp import web
from playwright.async_api import async_playwright

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host'),str(HERE.parents[2]),str(HERE.parents[1])]
import edge
from edge import require, raw, digest
from proofs import Archive, PARTS
from indexed import Replica
from gateway import descriptor
from package_recovery import PIN, package

async def exercise(client,chromium,tmp):
    fixture=HERE.parent/'sustain/evidence'
    data=(fixture/'height13.json.xz').read_bytes()
    require(digest(data)=='af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7','Archive')
    docs=json.loads(lzma.decompress(data))
    rows=json.loads((fixture/'height13.json').read_bytes())['blocks']
    fetch=lambda k:json.loads(docs[k])
    m=fetch(rows[-1]['root'])
    profile=fetch(m['profile'])
    cp=fetch(m['checkpoints'][0])
    pins=dict(chain=profile['chain'],pin=profile['pin'],height=1,cid=rows[0]['root'],
              tip=cp['statement']['block_id'],head=digest(raw(cp)))
    wallet=package(client,tmp/'package')
    identity=PIN
    edge.linked_front.verify_client(wallet/'web',identity)
    a=Archive(tmp/'primary',profile,pins,None,budget=64<<20)
    b=Archive(tmp/'replica',profile,pins,None,budget=64<<20)
    for h in range(1,14):
        a.append(raw({p:fetch(m[p][h-1]) for p in PARTS}))
        blocks=a.objects(h)
        b.receive(next(iter(blocks)),blocks.__getitem__)
    floor=a.floor()
    a.close()
    a.path.unlink()
    b.close()
    docs.clear()
    b=Archive(tmp/'replica',profile,pins,floor,budget=64<<20)
    replica=Replica(b)
    tx=rows[3]['txid']
    stop=False
    prevented=0
    fault=None
    @web.middleware
    async def guard(req,handler):
        nonlocal prevented
        if req.host!=authority or req.method!='GET':
            raise web.HTTPForbidden()
        if stop and req.path.startswith('/ipfs/'):
            prevented+=1
            raise web.HTTPServiceUnavailable()
        if fault is not None and req.path=='/receipt/'+tx:
            return web.Response(body=fault)
        if req.path=='/trust.json':
            return web.Response(body=route.trust)
        if req.path=='/routes.json':
            return web.Response(body=route.routes(time.time_ns()//1000000))
        response=await handler(req)
        response.headers['Cache-Control']='no-store'
        return response
    app=web.Application(middlewares=[guard,replica.middleware()])
    app.router.add_static('/',wallet/'web')
    runner=web.AppRunner(app)
    await runner.setup()
    server=web.TCPSite(runner,'127.0.0.1',0)
    await server.start()
    authority='127.0.0.1:'+str(runner.addresses[0][1])
    base='http://'+authority
    # Reserve the absent route without running a listener.
    import socket
    with socket.socket() as unused,patch('edge.ORIGINS',[base]):
        unused.bind(('127.0.0.1',0))
        edge.ORIGINS.insert(0,'http://127.0.0.1:'+str(unused.getsockname()[1]))
        route=edge.Directory(json.loads(descriptor(pins,base)))
        url=base+'/wallet.html?fr&net='+digest(route.trust)+'#receipt/'+floor['link']+'/'+tx
        errors=[]
        async with async_playwright() as pw:
            for attempt in range(2):
                stop=attempt==0
                ctx=await pw.chromium.launch_persistent_context(str(tmp/'browser'),executable_path=str(chromium),
                    args=['--disable-background-networking','--no-proxy-server'],service_workers='block')
                try:
                    page=await ctx.new_page()
                    page.on('pageerror',lambda e:errors.append(str(e)[:200]))
                    start=time.monotonic()
                    await page.goto(url)
                    if stop:
                        for _ in range(200):
                            if prevented:break
                            await asyncio.sleep(.1)
                        require(prevented>0 and not await page.is_visible('#proof'),'Unverified display')
                        print('Interrupted and closed browser',prevented)
                    else:
                        await page.wait_for_selector('#proof:visible',timeout=180000)
                        require(tx in await page.text_content('#ref'),'Wrong receipt')
                        hit=await page.evaluate('id=>locatePending(id)',tx)
                        require(hit==replica.locate(tx) and hit['height']==4,'Wrong index result')
                        require(await page.evaluate("locatePending('0'.repeat(64))") is None,'False hit')
                        print('HISTORICAL',identity,tx,hit['height'],floor['height'],replica.reads,round(time.monotonic()-start,3))
                        for fault in (b'{}',b'{',b' '*1025,raw(dict(hit,chain='other')),
                                      raw(dict(hit,id='0'*64)),raw(dict(hit,height=3)),
                                      raw(dict(hit,cid=rows[0]['root']))):
                            require(await page.evaluate('id=>locatePending(id)',tx) is None,'False locator')
                        fault=None
                        states=await page.evaluate('''()=>{
                          const now=Date.now(),base={online:3,beat:now,until:now+30000,closed:false,entries:[{}]}
                          return [{},{online:2},{online:1},{beat:now-46000},{until:now}].map(x=>health({...base,...x},now))
                        }''')
                        require(states==['ready','quorum','quorum','stale','closed'],'Health guard')
                        print('Rejected seven bad locators plus miss. Wallet health',states)
                finally:
                    await ctx.close()
        require(not errors,str(errors))
    await runner.cleanup()
    b.close()

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:
        asyncio.run(exercise(*map(Path,sys.argv[1:]),Path(work)))
