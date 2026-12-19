"""Offline browser routing fixture over two loopback TLS NODE fronts with real disposable TEST settlement."""
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
from urllib.parse import urlsplit

from aiohttp import web, ClientSession
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'single_host'),str(HERE.parent/'entry'),str(HERE.parent/'route')]
from trial import prepare, start, stop, load, require, entrance, Binding, enroll, digest, ROOT
from wallets import quote, balance, verify
from gate import Gate, guard, SITE
sys.path.insert(0,str(HERE.parent/'entry'))
from stage import stage
from capacity import Capacity, Limits
from edge import linked_front, BROWSER


async def main(build,run,pages,static):
    kit=build/'private'
    prepare(run,kit)
    spool=run/'spool'
    out=spool/'out'
    def rows():
        return load(out/'feed')['entries']
    signer = await start(kit, run, 1)
    try:
        room = subprocess.check_output([kit/'run','identity','https://localhost:8765'],cwd=kit).decode().strip()
        (run/'spool/room').write_text(room+'\n')
        spool = run/'spool'
        (spool/'tls').mkdir()
        for extension in ('pem','key'):
            os.link(run/('server.'+extension),spool/'tls'/('test.'+extension))
        live = kit/'repo/research/genesis_test/join/native/multiuser/live'
        sys.path[:0] = [str(live),str(live/'continuous')]
        from gateway import descriptor
        session = json.loads(descriptor(load(spool/'out/pins'),'https://localhost:8765'))
        pin = enroll(run,session,room,12)
        async with AsyncExitStack() as stack:
            await entrance(stack,kit,build/'fronts',build/'builds/candidate/web',
                           run,installed=Binding(run,spool,pin))
            hosts=['first.invalid','second.invalid']
            gate=Gate(run/'gateway.db',hosts[0],session,room,Ed25519PrivateKey.generate(),gateways=hosts[1:])
            gate.initialize(10000,1<<30)
            gate.mode('payments')
            (run/'trust.json').write_bytes(gate.trust)
            site=run/'staged'
            stage(pages,site,static,run/'trust.json',gate.pin,room)
            ca=run/'server.pem'
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(ca,run/'server.key')
            trust=ssl.create_default_context(cafile=str(ca))
            client=await stack.enter_async_context(ClientSession(trust_env=False))
            capacity=Capacity(out,session,Limits(1,0,128<<20,16<<20,1<<20,2048))
            servers={}
            for port,host in enumerate(hosts,8871):
                cache=run/host
                cache.mkdir(mode=0o700)
                app=linked_front.application(build/'fronts',port,room,ca,build/'builds/candidate/web',
                           BROWSER,out,cache,digest((out/'pins').read_bytes()),8<<20)
                app.middlewares.insert(0,capacity.guard)
                app.middlewares.insert(0,guard(gate,port,authority=host))
                runner=web.AppRunner(app,access_log=None)
                await runner.setup()
                stack.push_async_callback(runner.cleanup)
                listener=web.TCPSite(runner,'127.0.0.1',0,ssl_context=tls)
                await listener.start()
                servers[host]=(listener,'https://127.0.0.1:'+str(runner.addresses[0][1]))
            base=SITE+'/CRYPTOGENESIS/'
            sent=[]
            async def proxy(route):
                req=route.request
                u=urlsplit(req.url)
                if req.url.startswith(base) and req.method=='GET':
                    rel=u.path.removeprefix('/CRYPTOGENESIS/')
                    f=site/(rel+'index.html' if rel.endswith('/') or not rel else rel)
                    if f.resolve().is_relative_to(site) and f.is_file():
                        return await route.fulfill(path=f)
                if u.hostname not in servers:
                    return await route.abort()
                headers={'Host':u.hostname, 'Origin':SITE}
                for k,v in req.headers.items():
                    if k in ('content-type','x-test-turn','access-control-request-method','access-control-request-headers'):
                        headers[k]=v
                dest=servers[u.hostname][1]+u.path+('?'+u.query if u.query else '')
                async with client.request(req.method,dest,headers=headers,data=req.post_data_buffer,
                         ssl=trust,server_hostname='localhost',allow_redirects=False) as res:
                    body=await res.read()
                    if res.status>=400:
                        print('STATUS',res.status,u.path.split('/')[1])
                    if req.method=='POST' and u.path.startswith('/submit/'):
                        require(res.status==200,'Submission refused')
                        sent.append((u.hostname,json.loads(req.post_data)['id']))
                        print('Accepted',sent[-1])
                        if len(sent)==2:
                            print('Discarding payment acknowledgement')
                            return await route.abort()
                    return await route.fulfill(status=res.status,body=body,headers={
                         'Content-Type':res.headers.get('Content-Type','application/octet-stream'),
                         'Access-Control-Allow-Origin':SITE})
            driver=await stack.enter_async_context(async_playwright())
            browser=await driver.chromium.launch(executable_path=str(kit/'chromium'),
                args=['--disable-gpu','--no-proxy-server','--disable-background-networking'])
            stack.push_async_callback(browser.close)
            p=await browser.new_page(service_workers='block')
            await p.context.route('**/*',proxy)
            p.set_default_timeout(100000)
            await p.goto(base)
            await p.click('.start')
            await p.click('#join[href]')
            await p.click('#create')
            await p.click('#get:enabled')
            await balance(p,100)
            original=await verify(p)
            require(sent[0][0]==hosts[0] and capacity.inspect()['available']==0,'First grant')
            print('Verified 100 TEST via first, grant budget exhausted')
            await servers.pop(hosts[0])[0].stop()
            await p.click('#refresh')
            await p.wait_for_function("()=>routes.status().gateway==='https://second.invalid'")
            await balance(p,100)
            require(await verify(p)==original,'Original receipt unavailable')
            print('Same verified grant and wallet via second')
            await quote(p,7)
            await p.click('#send')
            async with asyncio.timeout(150):
                while len(rows())<3:
                    await asyncio.sleep(.5)
            await p.reload()
            await balance(p,84)
            ref=await verify(p)
            require(len(sent)==2 and sent[1][0]==hosts[1] and sent[1][1]==rows()[2]['ids'][0]
                    and sent[1][1] in ref and len(rows())==3,'Wrong payment or retry')
            print('Verified 84 TEST after lost acknowledgement and reload, no duplicate POST')
            gate.mode('read')
            await p.click('#refresh')
            await p.wait_for_function("()=>document.querySelector('#pay').disabled && document.querySelector('#balance').textContent==='—'")
            print('Read-only, spendable balance hidden')
    finally:
        await stop(kit,signer)
    history=rows()
    report=subprocess.check_output(['bash',ROOT/'overlap/audit.sh',kit,out,
                            history[0]['cid'],history[-1]['cid'],run/'copy'])
    (run/'audit.json').write_bytes(report)
    require(json.loads(report)['balances']==[84],'Native accounting')
    print('PASS staged site, two loopback TLS paths, one payment, native replay')


if __name__=='__main__':
    os.umask(0o077)
    require(len(sys.argv)==6 and sys.argv[1]=='--fresh-lab' and os.geteuid()!=0
            and __debug__ and sys.flags.isolated and sys.dont_write_bytecode, 'Use the unprivileged private lab command')
    inputs = list(map(Path,sys.argv[2:]))
    require(all(p.is_absolute() and p.resolve()==p for p in inputs), 'Use direct absolute paths')
    require(not any(Path(p).exists() for p in ('/var/lib/join-test','/var/lib/join-room','/opt/join-test')),
            'Use a separate lab guest')
    asyncio.run(main(*inputs))
