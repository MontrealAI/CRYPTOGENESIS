"""Reopen saved links after shutdown, with only a re-opened Helia store."""
import asyncio, json, os, subprocess, sys, tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from build import build

def load(path):
    return json.loads(path.read_bytes())

async def cold(out,root,store):
    records=[load(f) for f in sorted(out.glob('h[0-9]*.json'),key=lambda p:int(p.stem[1:]))]
    roots=[r['cid'] for r in records]
    cmd=['node',os.environ.get('RETAIN','retain.mjs')]
    def check(*args):
        return json.loads(subprocess.check_output(cmd+list(args)))
    report=check('pin',str(store),str(out/'blocks'),*roots)
    if check('check',str(store),*roots)!=report:
        raise ValueError('pin loss on restart')
    print(report,flush=True)
    # The new process has neither the source directory argument nor a network broker.
    svc=await asyncio.create_subprocess_exec(*cmd,'serve',str(store),stdout=asyncio.subprocess.PIPE)
    try:
        provider='http://127.0.0.1:'+str(int(await svc.stdout.readline()))
        if build(root)!=load(out/'build.json'):
            raise ValueError('different browser kit')
        anchor=load(out/'anchor.json')
        if anchor['cid']!=roots[0]:
            raise ValueError('different bootstrap')
        app=web.Application()
        async def config(req):
            return web.json_response(dict(pins=anchor,providers=[provider]))
        async def offline(req):
            raise web.HTTPServiceUnavailable()
        app.router.add_get('/chain.json',config)
        app.router.add_get('/ipfs/{name}',offline)
        app.router.add_get('/proof/',lambda req:web.FileResponse(root/'index.html'))
        app.router.add_static('/proof/',root)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        base='http://127.0.0.1:'+str(runner.addresses[0][1])
        async with async_playwright() as p:
            browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
            async def verify(fragment):
                w=await browser.new_page()
                requested=set()
                w.on('response',lambda r:requested.add(r.url.split('/')[-1].split('?')[0]) if r.url.startswith(provider+'/ipfs/') and r.status==200 else None)
                await w.goto(base+'/proof/#'+fragment)
                await w.wait_for_function("checking || msg==='missing' || msg==='fail'",timeout=240000)
                result=await w.evaluate('({checking,receipt,noDB:!db,noRelay:!channel})')
                await w.close()
                _,key,tx=fragment.split('/')
                if not all(result[k] for k in ('checking','noDB','noRelay')) or result['receipt']['id']!=tx:
                    raise ValueError('receipt failed')
                if key not in requested or len(requested)!=3*roots.index(key)+5:
                    raise ValueError('incomplete readback')
                print('verified',result['receipt']['height'],len(requested),flush=True)
                return dict(blocks=len(requested),**result)
            try:
                report['old']=await verify(load(out/'link.json'))
                report['new']=await verify('receipt/'+roots[-1]+'/'+records[-1]['ids'][0])
            finally:
                await browser.close()
                await runner.cleanup()
        (out/'cold.json').write_text(json.dumps(report,indent=2)+'\n')
    finally:
        svc.terminate()
        await svc.wait()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(cold(Path(sys.argv[1]),Path(tmp),Path(sys.argv[2])))
