"""Single-host browser integration. All submissions originate in browser workers."""
import asyncio, base64, hashlib, json, os, tempfile, time, sys
from pathlib import Path
from aiohttp import web
from playwright.async_api import async_playwright
from build import build

def require(ok,label):
    if not ok:
        raise ValueError(label)

def cid(b):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(b).digest()).decode().lower().rstrip('=')

def save(path,value):
    with path.open('x') as f:
        json.dump(value,f,separators=(',',':'))

class Relay:
    def __init__(self,out):
        self.out=out
        self.queue=asyncio.Queue()
        self.seen=set()
        self.index={}
        self.signals=set()
        self.online=True
        self.data=out/'blocks'
        self.data.mkdir()
    async def raw(self,request):
        key=request.match_info['cid']
        if not self.online or not (self.data/key).is_file():
            raise web.HTTPServiceUnavailable()
        return web.Response(body=(self.data/key).read_bytes())
    async def socket(self,request):
        ws=web.WebSocketResponse(max_msg_size=524288)
        await ws.prepare(request)
        await ws.send_json(dict(ready=True))
        try:
            async for message in ws:
                req=message.json()
                if isinstance(req,list):
                    if req[0]=='listen':
                        self.signals.add(ws)
                        await ws.send_json(['ready',{}])
                    elif ws in self.signals and req[0].endswith('/signal'):
                        for peer in list(self.signals-{ws}):
                            if not peer.closed:
                                await peer.send_json(req)
                    continue
                key=req['id']
                if key in self.index:
                    await ws.send_json(self.index[key])
                elif 'item' in req:
                    if key not in self.seen:
                        self.seen.add(key)
                        await self.queue.put(req)
                    await ws.send_json(dict(queued=key))
        finally:
            self.signals.discard(ws)
        return ws
    def publish(self,record):
        for name,raw in record.pop('blocks').items():
            require(cid(raw.encode())==name,'raw CID')
            (self.data/name).write_bytes(raw.encode())
        for key in ['current',*record['ids'],*record['requests']]:
            self.index[key]=record
        save(self.out/f"h{record['height']}.json",record)
        return record

async def wait(page,condition):
    await page.wait_for_function(condition,timeout=130000)

async def campaign(browser,base,relay,root,out):
    page=await browser.new_page()
    page.on('console',lambda m:print(m.text,flush=True) if m.text.startswith('CHECK') else None)
    await page.goto(base+'/lab.html')
    ev=page.evaluate
    async def certify(js,*args):
        return relay.publish(await ev('async value=>'+js,*args))
    await ev('async()=>{window.seats=await setup()}')
    await certify("block(await wallets[0]('payment','alice',7))")
    pins=await ev('pins')
    cfg=dict(pins=pins,providers=[base],relays=[base],direct=True,expiry=int(time.time()*1000)+3600000,
             source='e555d866a85fbebf918fcf0761ec62bbf0dba388',launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2')
    save(root/'chain.json',dict(pins=pins,providers=[base]))
    save(root/'session.json',cfg)
    save(out/'anchor.json',pins)
    url=base+'/v/'+hashlib.sha256((root/'session.json').read_bytes()).hexdigest()+'/'
    await ev("cfg=>enablePeers(cfg,'observer')",cfg)
    async def client(fr=False,backup=None):
        w=await browser.new_page(locale='fr-CA' if fr else 'en-CA',viewport={'width':390 if fr else 1120,'height':844})
        w.on('pageerror',lambda exc:print('wallet error',exc.name,flush=True))
        await w.goto(url)
        await w.locator('#create').wait_for(timeout=45000)
        require(await w.evaluate('!view'),"implicit wallet")
        if backup:
            file,phrase=backup
            await w.click('#restore')
            await w.set_input_files('#file',file)
            await w.fill('#pass',phrase)
            await w.click('#importNow')
        else:
            await w.click('#create')
        await wait(w,'!busy && !!view')
        return w
    a,b=await asyncio.gather(client(True),client())
    async def address(w):
        return await w.locator('#account').inner_text()
    first,second=await address(a),await address(b)
    require(first!=second,'separate wallets')
    async def pending(kind):
        item=await asyncio.wait_for(relay.queue.get(),60)
        while kind=='intent' and item['key']=='request' and item['item']['body']['payload']['account']==second:
            # A newer hint can renew the unsigned sponsor request during finality.
            # The original was already funded, so never offer a duplicate.
            require('h4.json' in [f.name for f in out.iterdir()],'unexpected grant')
            item=await asyncio.wait_for(relay.queue.get(),60)
        require(item['key']==kind,'submission order')
        return item['item']
    await a.click('#get')
    await certify("block(await wallets[0]('permit_guest',value))",await pending('request'))
    await wait(a,'!busy && view.balance===100')
    await b.click('#get')
    outstanding=await pending('request')
    async def pay(to,amount,balance):
        await a.click('#pay')
        await a.fill('#to',to)
        await a.fill('#amount',str(amount))
        require('Total '+str(amount+9)+' TEST' in await a.inner_text('#cost'),'fee preview')
        await a.click('#send')
        r=await certify('block(value)',await pending('intent'))
        await wait(a,f'!busy && !pending && view.balance==={balance}')
        return r
    old=await pay('bob',7,84)
    require(await b.evaluate('!!pending && !view.known'),'payment while grant pending')
    await certify("block(await wallets[0]('permit_guest',value))",outstanding)
    await wait(b,'view.balance===100')
    await a.click('#refresh')
    await wait(a,'!busy && view.height===4')
    await pay(second,5,70)
    await a.click('#verify')
    await wait(a,'!busy && checking')
    await a.context.grant_permissions(['clipboard-read','clipboard-write'])
    await a.click('#link')
    link=await a.evaluate('navigator.clipboard.readText()')
    require(link.startswith(base+'/proof/#receipt/'),'receipt link')
    save(out/'link.json',link.split('#')[1])
    await a.click('#recovery summary')
    phrase=os.urandom(24).hex()
    await a.fill('#savePass',phrase)
    async with a.expect_download() as dl:
        await a.click('#backup')
    file=Path(await (await dl.value).path())
    with tempfile.TemporaryDirectory() as tmp:
        backup=Path(tmp)/'wallet.json'
        backup.write_bytes(file.read_bytes())
        stats=await a.evaluate("async()=>directPeer?await directPeer.report():null")
        await a.close()
        # B remains the second worker.
        restored=await client(backup=(backup,phrase))
        require(await address(restored)==first and await restored.evaluate('view.balance===70 && view.nonce===2'),'wallet restore')
        await restored.click('#verify')
        await wait(restored,'!busy && checking')
        require(await restored.evaluate('receipt.id')==link.split('/')[-1],'restored payment')
        a=restored
        await pay('bob',1,60)
        save(out/'wallet.json',dict(distinct=True,restore=True,overlap=True,balance=70,nonce=2,transport=stats))
    await ev('root=>reconcile(root)',relay.index['current']['cid'])
    assessment=await ev('work')
    save(out/'first-report.json',assessment)
    async def act(client,action,terms):
        await wait(client,'!busy')
        await client.click('#refresh')
        await wait(client,'!busy && view.enabled')
        await client.select_option('#action',action)
        await client.fill('#terms',json.dumps(terms))
        await client.click('#previewJob')
        await wait(client,'!busy && (quote || msg==="refused")')
        require(await client.evaluate('!!quote'),'quote refused '+action)
        await client.click('#signJob')
        intent=await pending('intent')
        require(intent['body']['payload']['action']==action,'wrong intent')
        record=await certify('block(value)',intent)
        await wait(client,'!busy && !pending')
        require(await client.evaluate('receipt.id')==record['ids'][0],'job receipt')
        return record
    def terms(job,report):
        return dict(job=job,**{k:report[k] for k in ('spec','evidence','verdict')})
    await certify("upgrade('compute')")
    job='join-qualification'
    await act(a,'job_commission',dict(job=job,worker='alice',reviewer='bob',arbiter='recipient',
        amount=40,expires=32,spec=assessment['spec']))
    await certify("block(await wallets[1]('operation','job_submit'))")
    await certify('change(3,4,seats)')
    await certify("upgrade('commerce')")
    await certify("block(await wallets[2]('operation','job_review'))")
    await act(a,'job_accept',terms(job,assessment))
    await ev("async()=>{window.last=await wallets[1]('operation','job_settle')}")
    await certify("block(last,true)")
    await ev("async()=>{checks.push(await gov('reject',last))}")
    await certify('change(2,5,seats)')
    await certify("block(await wallets[1]('payment','bob',5))")
    async def archive(name):
        (out/name).write_text(await ev('JSON.stringify({history:doc,checks,states,work})'))
    await archive('job.json')
    # Reuse the reconciliation function on the longer, post-change history.
    await ev('root=>reconcile(root)',relay.index['current']['cid'])
    follow=await ev('work')
    await b.click('#refresh')
    await wait(b,'!busy && view.enabled')
    # B receives the public inputs and reruns the tool in its own wallet worker.
    source=await ev('root=>({history:doc,anchor:pins,tip:states.at(-1).tip,root})',relay.index['current']['cid'])
    actual=await b.evaluate("v=>worker('reconcile_work',v)",source)
    require(actual==follow and follow['evidence']!=assessment['evidence'],'independent worker output')
    save(out/'followup-report.json',actual)
    job='join-followup'
    await act(a,'job_commission',dict(job=job,worker=second,reviewer='bob',arbiter='recipient',
        amount=5,expires=40,spec=follow['spec']))
    await act(b,'job_submit',dict(job=job,spec=actual['spec'],evidence=actual['evidence']))
    await certify("block(await wallets[2]('review_followup',value))",dict(**terms(job,follow),approve=True))
    await act(a,'job_accept',terms(job,follow))
    receipt=await act(b,'job_settle',dict(job=job))
    independent=await browser.new_page()
    await independent.goto(base+'/proof/#receipt/'+receipt['cid']+'/'+receipt['ids'][0])
    await wait(independent,'checking && !busy')
    require(await independent.evaluate('receipt.action==="job_settle" && !db'),'signer-free settlement')
    await independent.close()
    await a.close()
    await b.close()
    await archive('two.json')
    from vectors import program,invocation
    raw=program('200220037c')
    await certify("block(await wallets[0]('contract','deploy',value))",dict(contract=1,module=raw))
    await certify("block(await wallets[0]('contract','invoke',value))",invocation(raw,4))
    await certify("block(await wallets[0]('payment','bob',2))")
    await archive('trial.json')
    await browser.close()

async def run(out):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        save(out/'build.json',build(root))
        app=web.Application()
        relay=Relay(out)
        app.router.add_get('/mesh',relay.socket)
        app.router.add_get('/ipfs/{cid:bafkrei[a-z2-7]+}',relay.raw)
        async def files(req):
            name=req.match_info['name'] or 'index.html'
            if '..' in name or name.startswith('/') or not (root/name).is_file():
                raise web.HTTPNotFound()
            return web.FileResponse(root/name)
        app.router.add_get('/v/{scope:[0-9a-f]+}/{name:[a-zA-Z0-9_./-]*}',files)
        app.router.add_get('/proof/{name:[a-zA-Z0-9_./-]*}',files)
        app.router.add_static('/',root)
        runner=web.AppRunner(app)
        await runner.setup()
        site=web.TCPSite(runner,'127.0.0.1',0)
        await site.start()
        base='http://127.0.0.1:'+str(runner.addresses[0][1])
        async with async_playwright() as p:
            browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--disable-background-timer-throttling'])
            try:
                print('Chromium',browser.version,flush=True)
                await campaign(browser,base,relay,root,out)
            finally:
                await browser.close()
                await runner.cleanup()

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(mode=0o700)
    asyncio.run(run(out))
