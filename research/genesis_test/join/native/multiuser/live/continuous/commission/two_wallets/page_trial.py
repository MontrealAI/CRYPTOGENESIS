"""Read-only Chromium test. Run with python -I -B page_trial.py COMMISSION STAGED_WEB CHROMIUM.
Use only the trusted private kit's candidate/web assets. The loopback fixture supplies
an already-known pending ID and static feed, never a running signer or live balance.
The controlled primary loss happens before a new persistent-profile process starts.
"""
import asyncio,base64,hashlib,json,lzma,mimetypes,os,shutil,sys,tempfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
def raw(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def cid(b):return 'b'+base64.b32encode(b'\x01\x55\x12\x20'+hashlib.sha256(b).digest()).decode().lower().rstrip('=')
async def run(work,commission,assets,browser):
    packed=(commission/'sustain/evidence/height13.json.xz').read_bytes()
    assert hashlib.sha256(packed).hexdigest()=='af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7'
    graph=json.loads(lzma.decompress(packed))
    manifest=json.loads(graph['bafkreidogxtas2t43hziy2nxejcohs6xhqvrpyaas4s6gvu4guhgqk63ka'])
    profile=json.loads(graph[manifest['profile']])
    tid='a0ef002c3125c1fd41784a5abfc6372cc70fb0dc3df17b44dd8e84c609774741'
    source=work/'primary'
    copy=work/'backup'
    source.mkdir()
    ids=[]
    for s,c,r in zip(manifest['seals'],manifest['checkpoints'],manifest['receipts'],strict=True):
        data=raw(dict(seal=json.loads(graph[s]),cp=json.loads(graph[c]),receipt=json.loads(graph[r])[0]))
        ids.append(cid(data))
        (source/ids[-1]).write_bytes(data)
    assert len(ids)==13
    shutil.copytree(source,copy)
    live=commission/'two_wallets/live'
    files={'/'+k:(assets/k).read_bytes() for k in ('pq.js','strict.py','port.py','core.zip')}
    files.update({'/py/'+p.name:p.read_bytes() for p in (assets/'py').iterdir() if p.is_file()})
    files.update({'/'+k:(live/k).read_bytes() for k in ('client.js','wallet.py')})
    files['/strict.js']=(assets/'worker.js').read_text().split('importScripts(')[0].encode()
    files['/']=b'<!doctype html><meta charset=UTF-8><script src="/strict.js"></script><script src="/pq.js"></script><script src="/py/pyodide.js"></script><script src="/client.js"></script>'
    calls=[]
    unexpected=[]
    async def serve(req):
        path=req.path

        if path in ('/feed/test','/feed/test/8','/feed/test/12'):
            n=len(ids) if path=='/feed/test' else int(path.split('/')[-1])
            return web.json_response(dict(height=n,cid=ids[n-1],tail=ids[max(0,n-8):n]))
        if path.startswith('/ipfs/') and path[6:] in ids:
            p=source/path[6:]
            if not p.is_file():raise web.HTTPNotFound()
            return web.Response(body=p.read_bytes(),headers={'Cache-Control':'no-store'})
        if path not in files:raise web.HTTPNotFound()
        return web.Response(body=files[path],content_type=mimetypes.guess_type(path)[0] or 'text/html')
    @web.middleware
    async def record(req,handler):
        calls.append((req.method,req.path))
        return await handler(req)
    app=web.Application(middlewares=[record])
    app.router.add_get('/{path:.*}',serve,allow_head=False)
    runner=web.AppRunner(app,access_log=None)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',0).start()
    url='http://127.0.0.1:'+str(runner.addresses[0][1])
    try:
        async with async_playwright() as pw:
            async def launch():
                ctx=await pw.chromium.launch_persistent_context(work/'profile',executable_path=browser,service_workers='block',args=['--disable-background-networking'])
                async def restrict(route):
                    if route.request.url.startswith(url+'/'):
                        await route.continue_()
                    else:
                        unexpected.append(True)
                        await route.abort()
                await ctx.route('**/*',restrict)
                page=ctx.pages[0]
                await page.goto(url)
                return ctx,page
            ctx,page=await launch()
            await page.evaluate('id=>localStorage.pending=id',tid)
            await ctx.close()
            shutil.rmtree(source)
            ctx,page=await launch()
            try:
                assert await page.evaluate('localStorage.pending')==tid
                await page.evaluate("""async profile=>{
                    selected=[location.origin];expires=Date.now()+600000
                    window.py=await loadPyodide({indexURL:location.origin+'/py/'})
                    await py.loadPackage(['sqlite3','hashlib','ssl','lzma'])
                    const core=await(await fetch('core.zip')).arrayBuffer()
                    check(Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',core)),b=>b.toString(16).padStart(2,'0')).join('')==='61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd')
                    py.unpackArchive(core,'zip')
                    py.FS.writeFile('port.py',await(await fetch('port.py')).text())
                    py.runPython(await(await fetch('wallet.py')).text())
                    py.runPython(await(await fetch('strict.py')).text())
                    call('boot(v)',{profile,start:{chain:profile.chain}})
                }""",profile)
                async def unavailable():
                    assert await page.evaluate("""async()=>{try{await catchUp();return false}catch{return !!localStorage.pending}}""")
                    assert await page.evaluate('localStorage.pending')==tid
                await unavailable()
                source=copy
                key=source/ids[4]
                data=key.read_bytes()
                key.write_bytes(data+b' ')
                await unavailable()
                assert await page.evaluate("call('chain.height')")==4
                key.write_bytes(data)
                result=await page.evaluate('catchUp()')
                assert result['found']['id']==tid and result['found']['height']==4 and result['last']['height']==13
                assert result['last']['tip']==json.loads(graph[manifest['checkpoints'][-1]])['statement']['block_id']
                assert not await page.evaluate('localStorage.pending')
                assert not unexpected and ('GET','/feed/test/12') in calls
                assert ('GET','/feed/test/8') in calls and all(method=='GET' for method,_ in calls)
                print(json.dumps(dict(id=tid,block=4,through=13,interruption=4,tip=result['last']['tip'],post=0)))
            finally:await ctx.close()
    finally:await runner.cleanup()
if __name__=='__main__':
    if not sys.flags.isolated or not sys.dont_write_bytecode or not __debug__ or os.geteuid()==0:raise SystemExit('Unprivileged only')
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(run(Path(d),Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]))
