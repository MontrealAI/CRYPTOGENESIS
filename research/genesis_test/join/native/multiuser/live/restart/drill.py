"""Loopback TEST only. Start a fresh private fixture, never operate a hosted room."""
from exercise import asyncio, raw, sha, Path, sys
from contextlib import asynccontextmanager
import json
from aiohttp import web
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent


@asynccontextmanager
async def laboratory(kit):
    app = web.Application()
    feed,blocks={},{}
    async def head(request):
        return web.json_response(feed,headers={'Cache-Control':'no-store'})
    async def get(request):
        return web.Response(text=blocks[request.match_info['cid']],headers={'Cache-Control':'no-store'})
    app.router.add_get('/tip',head)
    app.router.add_get('/ipfs/{cid}',get)
    app.router.add_static('/',kit)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',0).start()
    try:
        async with async_playwright() as p:
            b = await p.webkit.launch()
            try:
                page = await b.new_page()
                url = f'http://127.0.0.1:{runner.addresses[0][1]}/lab.html'
                await page.goto(url)
                panels = {}

                async def call(i,args):
                    if i not in range(4):
                        raise ValueError('unknown seat')
                    if i not in panels:
                        if args[0] != 'seat':
                            raise ValueError('missing seat')
                        panel = panels[i] = await b.new_page()
                        await panel.goto(url)
                        await panel.evaluate('window.workerRole=role();void 0')
                    if args[0]=='close':
                        return await panels[i].close()
                    return await panels[i].evaluate("args=>workerRole(...args)",args)

                await page.expose_function("seatCall",call)
                await page.evaluate("""()=>{
                  let serial=0
                  role=()=>{
                    const i=serial++,send=(...args)=>seatCall(i,args)
                    send.close=()=>send('close')
                    return send
                  }
                }""")
                await page.add_script_tag(path=str(HERE.parent/'sequence.js'))
                print('WebKit',b.version,flush=True)
                await page.evaluate('async()=>{seats=await setup()}')
                yield page,panels,b,url,feed,blocks
            finally:
                await b.close()
    finally:
        await runner.cleanup()


async def restart(panel,doc):
    pin = await panel.evaluate("workerRole('drain')")
    print('drained',pin['boundary']['height'],flush=True)
    await panel.evaluate("""async()=>{
       let refused=false
       try{await workerRole('ping_seat')}catch(e){refused=String(e).includes('Worker stopped')}
       if(!refused)throw Error('Drained worker resumed')
       workerRole.close()
    }""")
    await panel.wait_for_function("async()=>!(await navigator.locks.query()).held.length")
    await panel.evaluate("""async([pin,genesis])=>{
       const stale=role()
       let refused=false
       try{await stale('resume','seat-a',{...pin,stamp:'0'.repeat(64)},genesis)}
       catch(e){refused=String(e).includes('Invalid transition')}
       finally{stale.close()}
       if(!refused)throw Error('Invalid journal pin accepted')
    }""",[pin,doc['genesis']])
    await panel.wait_for_function("async()=>!(await navigator.locks.query()).held.length")
    result=await panel.evaluate("""async([pin,genesis])=>{
       workerRole=role()
       return workerRole('resume','seat-a',pin,genesis)
    }""",[pin,doc['genesis']])
    assert result==pin['boundary']
    print('reopened',result['height'],flush=True)
    return pin


async def client(browser,url):
    p=await browser.new_page()
    await p.goto(url)
    await p.add_script_tag(url='/stream.js')
    await p.add_script_tag(path=str(HERE/'client.js'))
    return p


async def run(kit,out):
    out.mkdir(mode=0o700)
    async with laboratory(kit) as (page,panels,b,url,feed,blocks):
        log=dict(engine=b.version,transport='loopback',events=[],viewer=[])
        viewer=None
        pending=None
        steps=['compute','grant','first','second','job_commission','job_submit','job_review','job_accept','job_settle']
        for h,step in enumerate(steps,1):
            if step=='grant':
                req=await holder.evaluate("w('grant')")
                item=await page.evaluate("req=>wallets[0]('permit_guest',req)",req)
            elif step in ('first','second'):
                item=await holder.evaluate("n=>w('send','recipient',n)",7 if step=='first' else 5)
            else:
                item=await page.evaluate('prepare',step)
            txid=sha(raw(item))
            feed['pending']=txid
            row=dict(tx=txid,step=step,height=h)
            if viewer and h not in (6,7):
                pending=await viewer.evaluate('observe()')
                assert pending['pending']==txid and pending['pageID']==initial['pageID']
                assert await viewer.locator('body').inner_text()=='Pending '+txid
                row['sawPending']=True
            result=await page.evaluate('execute',item)
            assert result['ids']==[txid] and result['height']==h
            print(step,h,flush=True)
            row['cid']=result['cid']
            log['events'].append(row)
            blocks.update(result.pop('blocks'))
            feed.update(root=result['cid'],pending=None)
            (out/'trial.json').write_text(await page.evaluate('JSON.stringify({history:doc,checks,states,work})'))
            if h==1:
                anchor=await page.evaluate('pins')
                viewer=await client(b,url)
                initial=await viewer.evaluate('openClient',dict(anchor=anchor))
                holder=await client(b,url)
                await holder.evaluate('openClient',dict(anchor=anchor,holder=True))
            if h in (2,3,4):
                account=await holder.evaluate('observe()')
                log[step]=account['holder']
                assert account['holder']['balance']=={2:100,3:84,4:70}[h]
                assert account['holder']['nonce']==h-2
                if h==3:
                    await holder.evaluate('w.close()')
                    pin=await restart(panels[0],await page.evaluate('doc'))
                    assert pin['boundary']['tip']==account['head']
                    log['restart']=pin
                    restored=await holder.evaluate('openClient',dict(anchor=anchor,holder=True,restore=True,selected=txid))
                    assert restored['holder']==account['holder'] and restored['proof']==account['last']
                    log['restored']=dict(holder=restored['holder'],proof=restored['proof'])
                if h==4:
                    await holder.close()
            if h in (6,7):
                assert await viewer.evaluate("""async()=>{
                  try{await jsonRead('/tip');return false}catch{return state.height===5}
                }""")
                if h==6:
                    continue
                await viewer.context.set_offline(False)
                await viewer.wait_for_function('navigator.onLine')
            report=initial if h==1 else await viewer.evaluate('observe()')
            assert report['pageID']==initial['pageID'] and report['height']==h
            assert report['added']==[e['tx'] for e in log['events'][-(2 if h==7 else 1):]]
            assert (await viewer.locator('body').inner_text()).count('Finalized')==h
            assert not (await viewer.evaluate('observe()'))['added']
            if h==5:
                await viewer.context.set_offline(True)
            log['viewer'].append(dict(height=h,added=report['added'],last=report['last']))
            (out/'observations.json').write_bytes(raw(log))
        assert (await page.evaluate('states.at(-1).job.status'))=='settled'
        print('completed',flush=True)


if __name__=='__main__':
    asyncio.run(run(*map(Path,sys.argv[1:])))
