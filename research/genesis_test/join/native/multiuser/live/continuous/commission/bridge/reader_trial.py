"""Private historical TEST. No tunnel, Pages change, uploads, or signing."""
import asyncio,hashlib,json,mimetypes,os,sys,tempfile,zipfile
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from pilot import materialize,tls,ro,witness,link

HASHES="""
61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd  core.zip
ff47239999cdbe878ffc3209e9dcf23a9cb1730d9d790ec76bafce7d23f91808  port.py
d20fabff18f8f7df7f62c4cb28b83172cdf22bdd6187268d9aa69f5a6bd83ab1  worker.js
87486f5d2cadbfaafdef199b0bd3d34f0a65d1cc7695a0ff25f156a1bf15e1a1  strict.py
c0e73d76a6de9e30a149df0fbedcf1dced494b855df17e31c59109909f1b5e76  field.py
be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f  pq.js
87e2074439160a38f991abd23c4ac270435cd62d42321ac3a9e82f9610500730  journal.js
4a6971a70bf547ad93f011e121392803ce1595e62e8b3ca719ffa3ec91384722  py/hashlib-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl
51b77233960d4353deee46bd23b39ebfd53039835693f7dc2fa8858c88e8eee8  py/lzma-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl
20b92cd9b9adb1a739af9f93772b60c084203aacf63ae1b2353951bd80c97f08  py/openssl-1.1.1w.zip
9c45b916001a750f4102fc287494f3eab215909c7535c626a20db80fd6333e2c  py/pyodide-lock.json
6b4c90de5b7172873f04f21884d0e9d2274e305fe32116558fe3e4fbe3618d51  py/pyodide.asm.js
a50dd1843f805a0b7c45b61037ee0d7b26dfe85efe0e18ef95a34ad24e401f5f  py/pyodide.asm.wasm
b4cb23a53aba19c221659b9fb40a2f18281d685691dc06647fb0afd0681baf98  py/pyodide.js
16611534726e5d8ac2bd8f926410b2dcb8d6f49aa24913463533b457a2115c16  py/python_stdlib.zip
43061928762b03482676a1e11dcef99a003148e59fe914b6a3e41180c382cfc3  py/sqlite3-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl
1af0b011a3043331a8a2a358832dcee736deff73a55ad0393222ea533942094a  py/ssl-1.0.0-cp312-cp312-pyodide_2024_0_wasm32.whl
976bcf08006b7848fa9f5b4fd109551efcff2d56e3660f4e705a83cf8871117b  wallet.py
"""

CHECK="""
def historical(text):
 data=json.loads(text)
 pins=data['pins']
 root,first,profile=data['objects'][:3]
 require(root['schema']=='join-native-history-1' and profile['pin']==pins['pin'])
 require(first==dict(root,**{k:root[k][:1] for k in ('seals','checkpoints','receipts')}))
 boot(dict(profile=profile,start=pins))
 objects=dict(zip(data['keys'],data['objects']))
 require(root['profile']==data['keys'][2] and pins['cid']==data['keys'][1])
 for i in range(2):
    seal=objects[root['seals'][i]]
    receipt,=objects[root['receipts'][i]]
    result=checkblock(dict(seal=seal,cp=objects[root['checkpoints'][i]],receipt=receipt),
                      data['tx'] if i else None)
    if i==0: require(chain.tip==pins['tip'] and chain.height==pins['height']==1)
 body=seal['native_block']['body']['transactions'][0]['body']
 require(chain.height==2 and body['kind']=='sponsor_account' and body['payload']['amount']==100)
 require(chain.state['accounts'][body['payload']['account']]['balance']==100)
 require(root['receipts'][1]==data['receipt'])
 return json.dumps(dict(height=chain.height,id=result['id'],amount=100,votes=result['votes']))
"""

WORKER="""
importScripts('py/pyodide.js','pq.js')
async function bytes(url,n){
 const res=await fetch(url,{credentials:'omit',redirect:'error',cache:'no-store',
   referrerPolicy:'no-referrer',signal:AbortSignal.timeout(30000)})
 if(res.status!==200||Number(res.headers.get('content-length'))!==n||
    res.headers.get('content-type')!=='application/octet-stream')throw Error('response')
 const out=new Uint8Array(n),reader=res.body.getReader()
 let i=0
 for(;;){const {value,done}=await reader.read();if(done)break
   if(i+value.length>n){await reader.cancel();throw Error('oversize')}
   out.set(value,i);i+=value.length}
 if(i!==n)throw Error('short')
 return out
}
onmessage=async()=>{
 try{
 const objects=[]
 for(const [i,k] of config.keys.entries()){
   const b=await bytes(config.origin+'/ipfs/'+k+'?format=raw',config.lengths[i])
   const h=new Uint8Array(await crypto.subtle.digest('SHA-256',b))
   if(!h.every((v,j)=>v===config.hashes[i][j]))throw Error('digest')
   objects.push(JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b)))
   postMessage({progress:i+1})
 }
 const py=await loadPyodide({indexURL:new URL('py/',location.href).href})
 await py.loadPackage(['sqlite3','hashlib','ssl','lzma'])
 const core=await(await fetch('core.zip')).arrayBuffer()
 if(Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',core)),b=>b.toString(16).padStart(2,'0')).join('')!==config.core)throw Error('core')
 py.unpackArchive(core,'zip')
 py.FS.writeFile('port.py',await(await fetch('port.py')).text())
 py.runPython(config.verifier)
 py.runPython(await(await fetch('strict.py')).text())
 py.globals.set('payload',JSON.stringify({...config,objects,verifier:undefined}))
 postMessage({verified:JSON.parse(py.runPython('historical(payload)'))})
 }catch(e){console.error(String(e).slice(-900));postMessage({failed:true})}
}
"""

def bundle(assets,public,pins,keys,origin):
    files={}
    for line in HASHES.strip().splitlines():
        digest,name=line.split()
        data=(HERE.parent/'two_wallets/live/wallet.py' if name=='wallet.py' else assets/name).read_bytes()
        assert hashlib.sha256(data).hexdigest()==digest
        files[name]=data
    verifier=files.pop('wallet.py').decode().split('def grant():')[0]+CHECK
    strict=files.pop('worker.js').decode().split('importScripts(')[0]
    files.pop('journal.js')
    files.pop('field.py')
    spec=witness.SPEC
    cfg=dict(keys=keys,origin=origin,tx=spec['tx'],receipt=spec['receipt'],pins=json.loads(pins.read_bytes()),
             core=hashlib.sha256(files['core.zip']).hexdigest(),verifier=verifier,
             lengths=[(public/k).stat().st_size for k in keys],
             hashes=[list(hashlib.sha256((public/k).read_bytes()).digest()) for k in keys])
    files['verify.js']=(strict+'\nconst config='+json.dumps(cfg)+';\n'+WORKER).encode()
    files['index.html']=(HERE/'historical.html').read_bytes()
    return files

async def trial(root,archive,assets,chrome):
    public=root/'proofs'
    public.mkdir()
    pins=root/'pins'
    keys=materialize(archive,public,pins)
    ctx,pin=tls(root)
    files={}
    async def serve(req):
        name=req.match_info['name']
        if name not in files:raise web.HTTPNotFound()
        return web.Response(body=files[name],content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream')
    app=web.Application()
    app.router.add_get('/CRYPTOGENESIS/history/{name:.*}',serve)
    async def start(app):
        runner=web.AppRunner(app,access_log=None)
        await runner.setup()
        await web.TCPSite(runner,'127.0.0.1',0,ssl_context=ctx).start()
        return runner,'https://127.0.0.1:'+str(runner.addresses[0][1])
    front,origin=await start(app)
    db=root/'budget'
    ro.inventory(db,keys,27,27*ro.MAX)
    ro.enable(db,True)
    import socket
    sock=socket.socket()
    sock.bind(('127.0.0.1',0))
    auth='127.0.0.1:'+str(sock.getsockname()[1])
    gateway=web.AppRunner(ro.application(public,db,auth,origin),access_log=None)
    await gateway.setup()
    await web.SockSite(gateway,sock,ssl_context=ctx).start()
    files.update(bundle(assets,public,pins,keys,'https://'+auth))
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch(executable_path=str(chrome),args=['--ignore-certificate-errors-spki-list='+pin])
            for lang in ('en-CA','fr-CA','invalid'):
                if lang=='invalid':
                    files['verify.js']=files['verify.js'].replace(witness.SPEC['tx'].encode(),b'0'*64)
                page=await browser.new_page(locale=lang if lang!='invalid' else 'en',service_workers='block')
                page.on('console',lambda m:print(m.text[-950:],flush=True) if m.type=='error' else None)
                page.on('pageerror',lambda e:print(str(e)[:200],flush=True))
                calls=[]
                page.on('request',lambda req:calls.append(req.url))
                await page.goto(origin+'/CRYPTOGENESIS/history/index.html')
                await page.locator('#verify').click()
                await page.wait_for_function("['verified','failed'].includes(document.body.dataset.state)",timeout=120000)
                state=await page.get_attribute('body','data-state')
                print(lang,state,await page.inner_text('#status'),flush=True)
                assert state==('failed' if lang=='invalid' else 'verified')
                assert [u for u in calls if not u.startswith(origin+'/')]==['https://'+auth+'/ipfs/'+k+'?format=raw' for k in keys]
                await page.close()
            await browser.close()
    finally:
        ro.enable(db,False)
        await gateway.cleanup()
        await front.cleanup()

if __name__=='__main__':
    if not __debug__ or os.geteuid()==0 or not sys.flags.isolated:raise SystemExit('Use python -I -B unprivileged')
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(trial(Path(tmp),*map(Path,sys.argv[1:])))
