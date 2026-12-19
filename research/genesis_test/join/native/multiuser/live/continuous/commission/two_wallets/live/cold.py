from trial import Pipe,stop
from pathlib import Path
from trial import start,access,wake,web,b64,ssl,subprocess,x509,Encoding,PublicFormat,hashlib,Ed25519PrivateKey,AsyncExitStack,async_playwright,raw,cid
import asyncio,os,time,json,secrets,shutil,sqlite3,traceback
import port as p
from contextlib import closing

async def cold(base,tmp):
    evidence=json.loads((base/'result.json').read_bytes())
    anchors=json.loads((base/'anchors.json').read_bytes())
    target=anchors['targets'][-1]
    profile=evidence['profile']
    profile_id=cid(raw(profile))
    request=evidence['rows'][1]
    crt,key=tmp/'test.crt',tmp/'test.key'
    subprocess.run(['openssl','req','-x509','-nodes','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',key,'-out',crt],check=True,stderr=subprocess.DEVNULL)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt,key)
    cert=x509.load_pem_x509_certificate(crt.read_bytes())
    pin=b64(hashlib.sha256(cert.public_key().public_bytes(Encoding.DER,PublicFormat.SubjectPublicKeyInfo)).digest())
    peers=['https://localhost:8891','https://localhost:8892']
    signer=Ed25519PrivateKey.generate()
    cfg=dict(start=dict(chain=target['chain']),profile=profile,profileCID=profile_id,seeds=peers,pub=b64(signer.public_key().public_bytes_raw()))
    body=json.dumps(dict(chain=target['chain'],version=1,exp=int(time.time()*1000)+540000,peers=peers))
    directory=raw(dict(body=body,sig=b64(signer.sign(body.encode()))))
    async with AsyncExitStack() as stack:
        proc=await asyncio.create_subprocess_exec('node','retain.mjs','--serve',stdin=-1,stdout=-1,limit=1500000)
        stack.push_async_callback(stop,proc)
        assert await proc.stdout.readline()==b'ready\n'
        app=web.Application(middlewares=[access(8892,'test',directory,mirror=Pipe(proc))])
        await start(app,8892,ctx,stack)
        site=await stack.enter_async_context(AsyncExitStack())
        html='<meta charset=utf-8><title>TEST</title>Private TEST · Essai privé<script>const config='+json.dumps(cfg)+'</script><script src="/pq.js"></script><script src="/py/pyodide.js"></script><script src="/client.js"></script>'
        async def index(req): return web.Response(text=html,content_type='text/html')
        ui=web.Application()
        ui.router.add_get('/CRYPTOGENESIS/',index)
        ui.router.add_static('/py/',base/'node_modules/pyodide')
        async def asset(req):return web.FileResponse(base/req.path[1:])
        for path in ['client.js','pq.js','wallet.py','core.zip']:ui.router.add_get('/'+path,asset)
        await start(ui,8873,ctx,site)
        pw=await stack.enter_async_context(async_playwright())
        browser=await pw.chromium.launch(executable_path=os.environ['CHROMIUM'],args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking','--no-proxy-server'])
        stack.push_async_callback(browser.close)
        print('Chromium',browser.version)
        page=await browser.new_page(service_workers='block')
        page.on('pageerror',lambda e:print('JS',str(e)[:400]))
        await page.goto('https://localhost:8873/CRYPTOGENESIS/')
        run=page.evaluate
        assert await run('init()')==peers
        await page.add_script_tag(content=(base/'catchup.js').read_text())
        await site.aclose()
        pair=await run('async args=>traceTransfer(...args)',[target,request['id']])
        for k in ['id','tip','height','balance','votes']:
            assert pair['found'][k]==request[k] and pair['last'][k]==evidence['rows'][-1][k]
        print('PASS fresh browser, B only, no signer. Recovered',pair['found']['id'],'at',pair['found']['height'],'through',pair['last']['height'])
if __name__=='__main__':
    import tempfile
    if not __debug__: raise ValueError('Assertions required')
    with tempfile.TemporaryDirectory() as tmp:asyncio.run(cold(Path.cwd(),Path(tmp)))
