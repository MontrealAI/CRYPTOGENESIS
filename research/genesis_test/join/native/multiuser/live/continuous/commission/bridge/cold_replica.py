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
    import shutil
    report=json.loads(Path(sys.argv[3]).read_text())
    rows=report['events']
    public=Path(sys.argv[4])
    def fetch(k):
        require(edge.linked_front.CID.fullmatch(k),'CID')
        data=(public/k).read_bytes()
        require(edge.linked_front.cid(data)==k,'Different public bytes')
        return json.loads(data)
    m=fetch(report['root'])
    profile=fetch(m['profile'])
    cp=fetch(m['checkpoints'][0])
    pins=dict(chain=profile['chain'],pin=profile['pin'],height=1,cid=rows[0]['root'],
              tip=cp['statement']['block_id'],head=digest(raw(cp)))
    link=None
    for i,row in enumerate(rows):
        link=edge.linked_front.cid(raw(dict(schema='node-native-chunk-1',height=i+1,
            profile=m['profile'],previous=link,**{k:m[k][i] for k in PARTS})))
    floor=dict(chain=report['chain'],height=len(rows),link=link,tip=report['tip'])
    wallet=package(client,tmp/'package')
    identity=PIN
    edge.linked_front.verify_client(wallet/'web',identity)
    shutil.copyfile(sys.argv[5],tmp/'replica')
    b=Archive(tmp/'replica',profile,pins,floor,budget=256<<20)
    replica=Replica(b)
    tx=rows[31]['txid']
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
                        await page.wait_for_selector('#proof:visible',timeout=360000)
                        require(tx in await page.text_content('#ref'),'Wrong receipt')
                        hit=await page.evaluate('id=>locatePending(id)',tx)
                        require(hit==replica.locate(tx) and hit['height']==32,'Wrong index result')
                        require(await page.evaluate("locatePending('0'.repeat(64))") is None,'False hit')
                        print('HISTORICAL',identity,tx,hit['height'],floor['height'],replica.reads,round(time.monotonic()-start,3))
                        for fault in (b'{}',b'{',b' '*1025,raw(dict(hit,chain='other')),
                                      raw(dict(hit,id='0'*64)),raw(dict(hit,height=31)),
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
        asyncio.run(exercise(*map(Path,sys.argv[1:3]),Path(work)))
