"""Private TEST only. Local HTTPS shell, real cross-origin TLS and native readback."""
import asyncio
import base64
from contextlib import closing
import hashlib
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import zipfile
from aiohttp import ClientSession, web
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host'),str(HERE.parent/'archive_trial')]
import installed
import witness
from edge import linked_front as link
import read_only as ro

HEADER='ngrok-skip-browser-warning'
ARCHIVE='a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'


def materialize(archive,public,pins):
    keys=witness.keys()
    assert len(set(keys))==len(keys)==9
    with archive.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==ARCHIVE
        with zipfile.ZipFile(f) as z:
            pins.write_bytes(z.read('pins.json'))
            assert hashlib.sha256(pins.read_bytes()).hexdigest()==witness.SPEC['pins_sha256']
            for key in keys:
                buf=z.read(key)
                assert len(buf)<=ro.MAX and link.cid(buf)==key
                (public/key).write_bytes(buf)
    return keys


def tls(root):
    key,cert=root/'key',root/'cert'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                    '-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1,IP:::1',
                    '-keyout',key,'-out',cert],check=True,stderr=subprocess.PIPE)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert,key)
    pub=subprocess.check_output(['openssl','pkey','-in',key,'-pubout','-outform','DER'])
    return ctx,base64.b64encode(hashlib.sha256(pub).digest()).decode()


async def trial(root,archive,chrome,header):
    public=root/'public'
    public.mkdir()
    pins=root/'pins'
    keys=materialize(archive,public,pins)
    db=root/'budget'
    ro.inventory(db,keys,19,19*ro.MAX)
    ro.enable(db,True)
    ctx,pin=tls(root)
    async def shell(req):
        return web.Response(content_type='text/html',text='<title>Local TEST</title>')
    ui=web.Application()
    ui.router.add_get('/',shell)
    front=web.AppRunner(ui,access_log=None)
    await front.setup()
    await web.TCPSite(front,'127.0.0.1',0,ssl_context=ctx).start()
    origin=f'https://127.0.0.1:{front.addresses[0][1]}'
    counts=[]
    port=0
    async def start():
        nonlocal port
        sock=socket.socket()
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind(('127.0.0.1',port))
        port=sock.getsockname()[1]
        authority=f'127.0.0.1:{port}'
        app=ro.application(public,db,authority,origin)
        async def options(req):
            k=req.match_info['key']
            if (not req.secure or k not in keys or req.raw_path!='/ipfs/'+k+'?format=raw'
                or req.can_read_body or any(h in req.headers for h in ('Cookie','Authorization'))
                or any(req.headers.getall(h,[])!=[v] for h,v in (
                    ('Host',authority),('Origin',origin),('Access-Control-Request-Method','GET'),
                    ('Access-Control-Request-Headers',HEADER)))):
                raise web.HTTPForbidden()
            return web.Response(status=204,headers={'Access-Control-Allow-Origin':origin,
                'Access-Control-Allow-Headers':HEADER,'Access-Control-Allow-Methods':'GET',
                'Access-Control-Max-Age':'0','Cache-Control':'no-store'})
        if header:
            app.router.add_options('/ipfs/{key}',options)
        async def record(req,res):
            counts.append((req.method,res.status,res.content_length or 0))
        app.on_response_prepare.append(record)
        runner=web.AppRunner(app,access_log=None)
        await runner.setup()
        await web.SockSite(runner,sock,ssl_context=ctx).start()
        return runner
    runner=await start()
    gateway=f'https://127.0.0.1:{port}'
    try:
        trust=ssl.create_default_context(cafile=str(root/'cert'))
        async with ClientSession() as client:
            url=gateway+'/ipfs/'+keys[0]+'?format=raw'
            valid={'Origin':origin,'Access-Control-Request-Method':'GET',
                   'Access-Control-Request-Headers':HEADER}
            for override in ({'Origin':'https://unapproved.invalid'},
                             {'Access-Control-Request-Method':'POST'},
                             {'Access-Control-Request-Headers':'authorization'}):
                async with client.options(url,headers=valid|override,ssl=trust) as res:
                    assert res.status==(403 if header else 405) and 'Access-Control-Allow-Origin' not in res.headers
            for path in ('/','/admin','/feed','/validator','/submit','/ipfs/'+link.cid(b'other')):
                async with client.get(gateway+path,headers={'Origin':origin},ssl=trust) as res:
                    assert res.status==404
            async with client.post(url,headers={'Origin':origin},ssl=trust) as res:
                assert res.status==405
        counts.clear()
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=str(chrome),
                args=['--ignore-certificate-errors-spki-list='+pin,'--disable-background-networking'])
            for idx,lang in enumerate(['en-CA','fr-CA']):
                dest=root/lang
                dest.mkdir()
                context=await browser.new_context(locale=lang,service_workers='block')
                tab=await context.new_page()
                await tab.goto(origin)
                async def read(k,cut=False):
                    return await tab.evaluate("""async ([url,cut,header,expected])=>{
                        const ac=new AbortController()
                        const r=await fetch(url,{credentials:'omit',redirect:'error',cache:'no-store',
                            headers:header?{'ngrok-skip-browser-warning':'1'}:{},signal:ac.signal})
                        if(!r.ok || r.headers.get('content-type')!=='application/octet-stream')
                            throw Error('Unexpected proof response')
                        if(cut){
                            const reader=r.body.getReader({mode:'byob'})
                            const part=await reader.read(new Uint8Array(16384))
                            const size=Number(r.headers.get('content-length'))
                            if(part.done || !part.value.length || !(part.value.length<size))
                                throw Error('Expected partial body')
                            ac.abort()
                            return part.value.length
                        }
                        const b=new Uint8Array(await r.arrayBuffer())
                        const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',b))
                        if(!expected.every((x,i)=>hash[i]===x)) throw Error('CID mismatch')
                        let s=''
                        for(let i=0;i<b.length;i+=8192)s+=String.fromCharCode(...b.slice(i,i+8192))
                        return [btoa(s),Array.from(hash)]
                    }""",[gateway+'/ipfs/'+k+'?format=raw',cut,header,list(base64.b32decode(k[1:].upper()+'======')[4:])])
                for i,k in enumerate(keys):
                    if idx==0 and i==7:
                        print('Partial bytes consumed before abort',await read(k,True))
                        await runner.cleanup()
                        with closing(ro.connect(db)) as c:
                            assert c.execute('select remaining from quota').fetchone()==(11,)
                        runner=await start()
                    data,digest=await read(k)
                    buf=base64.b64decode(data,validate=True)
                    assert hashlib.sha256(buf).digest()==bytes(digest) and link.cid(buf)==k
                    (dest/k).write_bytes(buf)
                await context.close()
                witness.verify(dest,pins)
                print(lang,'native replay PASS',sum(p.stat().st_size for p in dest.iterdir()))
            await browser.close()
        with closing(ro.connect(db)) as c:
            assert c.execute('select remaining,bytes from quota').fetchone()==(0,0)
        assert sum(m=='GET' and s==200 for m,s,_ in counts)==19
        assert counts.count(('OPTIONS',204,0))==(19 if header else 0)
        assert len(counts)==(38 if header else 19)
        print('GET 19, OPTIONS',counts.count(('OPTIONS',204,0)),'response bodies offered',sum(x[2] for x in counts))
        await runner.cleanup()
        runner=await start()
        async with ClientSession() as client:
            async with client.get(url,headers={'Origin':origin},ssl=trust) as res:
                assert res.status==503
        print('Denied unapproved preflights, paths, POST and post-restart over-budget GET')
    finally:
        await front.cleanup()
        ro.enable(db,False)
        await runner.cleanup()
    with socket.socket() as probe:
        assert probe.connect_ex(('127.0.0.1',port))!=0
    print('Local listener stopped')


if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:
        raise SystemExit('Use python -I -B as an unprivileged user')
    os.umask(0o077)
    archive,app,chrome=map(Path,sys.argv[1:])
    installed.bind(app)
    for header in (False,True):
        print('Warning header enabled',header)
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(trial(Path(tmp),archive,chrome,header))
