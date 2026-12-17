"""Two clean Chromium contexts on one machine. Actual WebRTC, local TLS fallback."""
from contextlib import AsyncExitStack
import asyncio
from base64 import b64encode
import hashlib
import json
import lzma
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from aiohttp import web
from playwright.async_api import async_playwright
from directory import trust, signed, Ed25519PrivateKey
from node import node
from gateway import descriptor, sha
from ingress import configure

HERE=Path(__file__).resolve().parent


async def run(site,work):
    sys.path.insert(0,str(HERE.parents[3]))
    from loopback_stun import sock
    pair=[work/'test.pem',work/'test.key']
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-subj','/CN=localhost',
                    '-addext','subjectAltName=DNS:localhost','-days','1','-keyout',pair[1],'-out',pair[0]],
                   check=True,stderr=subprocess.DEVNULL)
    pub=subprocess.check_output(['openssl','pkey','-in',pair[1],'-pubout','-outform','DER'])
    pin=b64encode(hashlib.sha256(pub).digest()).decode()
    tls=configure(*pair)
    home,a,b=['https://localhost:'+str(n) for n in (8864,8865,8866)]
    key=Ed25519PrivateKey.generate()
    data=json.loads(lzma.decompress((HERE/'evidence/room7.json.xz').read_bytes()))
    event=json.loads((HERE/'evidence/room7.json').read_bytes())['payments'][0]
    pins=data['pins']
    room=sha(descriptor(pins,home))
    anchor=trust(pins,home,[a,b],key.public_key().public_bytes_raw(),ice=['stun:127.0.0.1:'+str(sock.getsockname()[1])])
    paths=[work/'a',work/'b']
    manifest=json.loads(data['blocks'][event['root']])
    target=event['receipt']
    for k,v in data['blocks'].items():
        (work/k).write_text(v)
    def issue(version=1,**kw):
        params=dict(routes=dict(gateways=[b],proofs=[b],signals=[b]),version=version,height=1,root=pins['cid'])
        return signed(anchor,key,**dict(params,**kw))
    first=issue()
    for path in paths:
        path.write_bytes(first)

    async with AsyncExitStack() as stack:
        async def start(app,origin):
            r=web.AppRunner(app,access_log=None)
            await r.setup()
            stack.push_async_callback(r.cleanup)
            await web.TCPSite(r,'127.0.0.1',int(origin.rsplit(':',1)[1]),ssl_context=tls).start()
        async def root(req):
            return web.FileResponse(site/'index.html')
        async def file(req):
            return web.Response(body=anchor)
        app=web.Application()
        app.router.add_get('/',root)
        app.router.add_get('/trust.json',file)
        app.router.add_static('/',site)
        await start(app,home)
        await start(node(home,room,directory=paths[0]),a)
        await start(node(home,room,directory=paths[1],mirror=work,signal=True),b)
        driver=await stack.enter_async_context(async_playwright())
        browser=await driver.chromium.launch(executable_path=os.environ['CHROMIUM'],
               args=['--allow-loopback-in-peer-connection','--ignore-certificate-errors-spki-list='+pin,'--disable-gpu'])
        stack.push_async_callback(browser.close)
        async def open_page():
            p=await browser.new_page()
            p.on('pageerror',lambda e:print('Page error',str(e)[:160]))
            p.on('console',lambda msg:print(msg.type,msg.text[:120]) if msg.type=='error' else None)
            await p.goto(home+'/?en&net='+sha(anchor)+'#receipt/'+room+'/'+event['root']+'/'+event['id'])
            await p.wait_for_function("!document.getElementById('shareProofs').disabled")
            assert await p.evaluate('!directPeer')
            await p.locator('.proofRoutes summary').click()
            await p.locator('#shareProofs').check()
            await p.locator('#proof h2').wait_for(timeout=60000)
            print(await p.locator('#proof h2').inner_text(),await p.evaluate('routes.status()'))
            return p

        x,y=await asyncio.gather(open_page(),open_page())
        await asyncio.sleep(4)
        for p in (x,y):
            print('ICE',await p.evaluate('directPeer && directPeer.report()'))
            await p.wait_for_function('directPeer && [...directPeer.links.values()].some(p=>p.open)',timeout=30000)
        assert await x.evaluate('id=>directPeer.blocks.has(id)',target)
        fetch="""async id=>{const text=await routes.proof(id)
         if(await rawCID(enc.encode(text))!==id)throw Error('CID')
         return [routes.status().lastProof,text.length]}"""
        refs=[event['root'],manifest['profile'],*manifest['seals'],*manifest['checkpoints'],*manifest['receipts']]
        for name in refs:
            (work/name).unlink()
        replay='''async ([root,pins])=>{
            const w=role()
            try{
                await streamTo(w,cursor(),{providers:[location.origin],pins},root,{readBlock:id=>routes.proof(id)})
                const event=(await w('events')).at(-1)
                return [event.txid,event.proof,event.block]
            }finally{w.close()}
        }'''
        expected=[event['id'],event['settlement'],event['tip']]
        assert await y.evaluate(replay,[event['root'],pins])==expected
        print('Direct native replay',len(refs),expected[0])
        direct=await y.evaluate(fetch,target)
        print('Provider object absent',target,direct,await y.evaluate('directPeer.report()'))
        assert direct[0]=='direct'
        for name in refs:
            (work/name).write_text(data['blocks'][name])
        await x.context.close()
        fallback=await y.evaluate(fetch,target)
        assert fallback==['HTTPS',direct[1]]
        assert await y.evaluate(replay,[event['root'],pins])==expected
        print('Peer gone, HTTPS native replay',target,fallback)
        next_doc=issue(2)
        paths[0].write_bytes(next_doc)
        assert await y.evaluate('routes.refresh().then(d=>d.version)')==2
        async def refuse(name,left,right=None):
            paths[0].write_bytes(left)
            paths[1].write_bytes(right or left)
            assert await y.evaluate('routes.refresh().then(()=>false,()=>true)'),name
            print('Refused',name)
        await refuse('rollback',first)
        await refuse('expired',expired(key,issue(3)))
        await refuse('equivocation',next_doc,issue(2,routes=dict(gateways=[a],proofs=[b],signals=[b])))
        await refuse('wrong checkpoint',issue(3,root=data['root']))
        await refuse('wrong chain',alter(key,issue(3),'chain','other'))
        await refuse('bad signature',issue(3).replace(b'"version":3',b'"version":4'))
        await refuse('missing route',b'{}')
        assert not await y.evaluate("routes.routeFetch('/session/'+'0'.repeat(64)).then(()=>true,()=>false)")
        assert not await y.evaluate("routes.routeFetch('/submit/'+routes.status().room,{method:'POST'}).then(()=>true,()=>false)")
        print('Refused unrelated session and write from proof reader')
        print('PASS · transport and directory checks')


def alter(key,buf,field,value):
    from exercise import raw
    body=json.loads(buf)['body']
    body[field]=value
    return raw(dict(body=body,signature=b64encode(key.sign(raw(body))).decode()))


def expired(key,buf):
    return alter(key,buf,'expires',json.loads(buf)['body']['issued'])


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(run(Path(sys.argv[1]),Path(folder)))
