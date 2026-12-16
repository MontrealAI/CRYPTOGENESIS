"""Single controller. Never point the loopback fixture at a shared machine."""
from compose import build,here
from rehearsal import Route,serve,http,async_playwright,launch
from history_fixture import put
from vectors import program,invocation
from pathlib import Path
import tempfile,asyncio,sys,json,hashlib,time,secrets,os


class GrantRoute(Route):
    """A grant renewal may arrive while the writer is waiting for its pin ACK."""
    enrolling=None
    renewals=0

    async def ask(self,record):
        event=await super().ask(record)
        while 'submission' in event:
            req=event['submission']
            if (req['key']!='request' or not self.enrolling or
                req['item']['public']!=self.enrolling['public'] or
                req['item']['body']['payload']!=self.enrolling['body']['payload']):
                raise RuntimeError('Unexpected submission during pinning')
            self.renewals+=1
            event=await self.read()
        return event


def save(path,obj):
    path.write_text(json.dumps(obj,indent=2)+'\n')


async def wait(page,condition):
    try:
        await page.wait_for_function(condition,timeout=125000)
    except Exception:
        print('unmet',condition,await page.evaluate('[msg,view?.height,!!pending,busy]'),flush=True)
        raise


async def trial(p,root,out,entry,a,b,blocks,isolated=False):
    chrome=await launch(p,'chromium')
    if isolated:
        from panels import bind
        operators=await launch(p,'webkit')
        page=await bind(operators,entry,out)
    else:
        page=await chrome.new_page()
    page.on('console',lambda m:print(m.text,flush=True) if m.text.startswith('CHECK') else None)
    if not isolated:
        await page.goto(entry+'/lab.html')
    reference='--native-reference' in sys.argv
    if isolated:
        assert not reference
    elif reference:
        from control import Control
        await Control(root).bind(page)
    else:
        await page.evaluate("()=>{window.proxySeat=()=>role()}")
    ev=page.evaluate
    records=[]
    report=dict(chromium=chrome.version,blocks=records,operators='WebKit panels' if isolated else 'Linux native reference' if reference else 'Chromium workers')
    current=a
    async def certify(js,arg=None):
        raw=await ev('async value=>'+js,arg)
        for cid,text in raw.pop('blocks').items():
            assert put(blocks,json.loads(text))==cid
        h=raw['height']
        assert h==len(records)+1
        pins=[await route.ask(raw) for route in ([a,b] if current is a else [b])]
        assert all(x['pinned']==3*h+2 for x in pins),pins
        row=dict(raw,retained=pins,voters=await ev('Object.keys(doc.seals.at(-1).native_block.certificate)'))
        records.append(row)
        save(out/'run.json',report)
        return row

    await ev('async()=>{window.seats=await setup()}')
    await certify("block(await wallets[0]('payment','alice',7))")
    pin=await ev('pins')
    cfg=dict(pins=pin,providers=[a.url,b.url],relays=[a.url,b.url],expiry=int(time.time()*1000)+3600000,
        source='e555d866a85fbebf918fcf0761ec62bbf0dba388',launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2')
    save(root/'chain.json',dict(pins=pin,providers=cfg['providers']))
    save(root/'session.json',cfg)
    save(out/'anchor.json',pin)
    url=entry+'/v/'+hashlib.sha256((root/'session.json').read_bytes()).hexdigest()+'/'
    async def open_wallet(browser,locale='en-CA',restore=None):
        w=await browser.new_page() if browser is y_context or not hasattr(browser,'new_context') else await browser.new_page(locale=locale,viewport={'width':390,'height':844})
        await w.goto(url)
        await w.locator('#create').wait_for()
        assert await w.evaluate('!view')
        if restore:
            await w.click('#restore')
            await w.set_input_files('#file',restore[0])
            await w.fill('#pass',restore[1])
            await w.click('#importNow')
        else:
            await w.click('#create')
        await wait(w,'!busy && !!view')
        return w

    async def take(key):
        req=(await current.read())['submission']
        assert req['key']==key
        return req

    other=await launch(p,'webkit') if isolated else chrome
    y_context=await other.new_context(locale='fr-CA',viewport={'width':390,'height':844})
    x,y=await asyncio.gather(open_wallet(chrome),open_wallet(y_context,'fr-CA'))
    first,second=await x.evaluate('view.address'),await y.evaluate('view.address')
    assert first!=second
    await x.click('#get')
    await certify("block(await wallets[0]('permit_guest',value))",(await take('request'))['item'])
    await wait(x,'!busy && view.balance===100')
    await y.click('#get')
    outstanding=await take('request')
    a.enrolling=outstanding['item']

    async def pay(dest,amount,balance,reload=False):
        await x.click('#pay')
        await x.fill('#to',dest)
        await x.fill('#amount',str(amount))
        assert str(amount+9)+' TEST' in await x.inner_text('#cost')
        await x.click('#send')
        req=await take('intent')
        if reload:
            await x.reload()
            await wait(x,'!busy && pending?.sent===true')
            assert await x.evaluate('pending.id')==req['id']
            await x.click('#resume')
        row=await certify('block(value)',req['item'])
        await wait(x,f'!busy && !pending && view.balance==={balance}')
        assert row['ids']==[req['id']]==[await x.evaluate('receipt.id')]
        return row

    old=await pay('bob',7,84,True)
    assert await y.evaluate('!!pending && !view.known')
    await certify("block(await wallets[0]('permit_guest',value))",outstanding['item'])
    await wait(y,'!busy && view.balance===100')
    await x.click('#refresh')
    await wait(x,'!busy && view.height===4')
    before=report['before']=await x.evaluate('({...checkpoint(view),activity:view.activity})')
    await x.click('#verify')
    await wait(x,'!busy && checking')
    assert await x.evaluate('receipt.id')==old['ids'][0]
    phrase=secrets.token_hex(24)
    await x.click('#recovery summary')
    await x.fill('#savePass',phrase)
    async with x.expect_download() as dl:
        await x.click('#backup')
    file=root.parent/'sealed.json'
    await (await dl.value).save_as(file)
    await x.close()
    # The fourth validator stays excluded. Drop only temporary test resources.
    await ev('()=>{active=active.slice(0,3)}')
    await ev('()=>validators[3].close()')
    await y.close()
    if isolated:
        await chrome.close()
        report['secondEngine']=other.version
    report['cut']=await a.ask({'isolate':True})
    report['renewals']=a.renewals
    current=b
    fresh=await launch(p,'webkit')
    report['webkit']=fresh.version
    replacement=await fresh.new_context(locale='fr-CA',viewport={'width':390,'height':844}) if isolated else fresh
    x=await open_wallet(replacement,'fr-CA',(file,phrase))
    file.unlink()
    report['after']=await x.evaluate('({...checkpoint(view),activity:view.activity})')
    assert before==report['after'] and await x.evaluate('checking && !receiptGate && receipt.id')==old['ids'][0]
    print('pending reload + restore verified',flush=True)
    await pay(second,5,70)
    await pay('bob',1,60)
    async def act(client,action,terms):
        await wait(client,'!busy')
        await client.click('#refresh')
        await wait(client,'!busy && view.enabled')
        await client.click('#fund')
        await client.select_option('#action',action)
        for k,v in terms.items():
            await client.fill('#j-'+k,str(v))
        await client.click('#previewJob')
        await wait(client,'!busy')
        assert await client.evaluate('!!quote'),(action,await client.evaluate('msg'))
        await client.click('#signJob')
        req=await take('intent')
        assert req['item']['body']['payload']['action']==action
        row=await certify('block(value)',req['item'])
        await wait(client,'!busy && !pending')
        assert row['ids']==[await client.evaluate('receipt.id')]
        return row

    def task(name,worker,amount,n):
        return dict(job=name,worker=worker,reviewer='bob',arbiter='recipient',
                    amount=amount,expires=52,source=records[n-1]['cid'])
    def terms(name,assessment):
        return dict(job=name,**{k:assessment[k] for k in ('spec','evidence','verdict')})
    async def perform(n,name):
        assignment=await ev("""([n,root])=>{
           const history={...doc}
           for(const k of ['seals','checkpoints','receipts'])history[k]=doc[k].slice(0,n)
           return {history,anchor:pins,tip:states[n].tip,root}
        }""",[n,records[n-1]['cid']])
        assessment=await ev("""async v=>{
          const reports=await call(wallets.slice(0,3),'assess',v)
          need(reports.every(r=>canon(r)===canon(reports[0])))
          work=reports[0];return work
        }""",assignment)
        assert assessment['spec']==await ev("doc.seals.at(-1).native_block.body.transactions[0].body.payload.input.spec")
        save(out/(name+'.json'),assessment)
        return assignment,assessment

    await certify("upgrade('compute')")
    job='join-qualification'
    await act(x,'job_commission',task(job,'alice',40,6))
    _,assessment=await perform(6,'first')
    await certify("block(await wallets[1]('operation','job_submit'))")
    await certify('change(3,4,seats)')
    await certify("upgrade('commerce')")
    await certify("block(await wallets[2]('operation','job_review'))")
    await act(x,'job_accept',terms(job,assessment))
    await ev("async()=>{window.last=await wallets[1]('operation','job_settle')}")
    settled=await certify('block(last,true)')
    assert (await ev("gov('reject',last)"))
    # Retain the first visitor's encrypted device store, not its active worker.
    if isolated:
        await x.close()
    await certify('change(2,5,seats)')
    await certify("block(await wallets[1]('payment','bob',5))")
    if isolated:
        x=await replacement.new_page()
        await x.goto(url)
        await wait(x,'!busy && view?.known')
        assert await x.evaluate('view.address')==first
        report['returnHeight']=await x.evaluate('view.height')
    y=await y_context.new_page()
    await y.goto(url)
    await wait(y,'!busy && view?.known')
    assert await y.evaluate('view.address')==second
    job='join-followup'
    await act(x,'job_commission',task(job,second,5,16))
    assignment,follow=await perform(16,'second')
    await y.click('#refresh')
    await wait(y,'!busy && view.enabled')
    assert await y.evaluate("v=>worker('reconcile_work',v)",assignment)==follow
    await act(y,'job_submit',dict(job=job,spec=follow['spec'],evidence=follow['evidence']))
    await certify("block(await wallets[2]('review_followup',value))",dict(**terms(job,follow),approve=True))
    await act(x,'job_accept',terms(job,follow))
    followup=await act(y,'job_settle',dict(job=job))
    await act(y,'job_commission',task('join-return',first,4,16))
    await act(x,'job_cancel',dict(job='join-return'))
    if isolated:
        await replacement.close()
        await other.close()
    raw=program('200250047e42010542000b')
    await certify("block(await wallets[0]('contract','deploy',value))",dict(contract=1,module=raw))
    await certify("block(await wallets[0]('contract','invoke',value))",invocation(raw,6))
    await ev("async()=>{window.up=await gov('grow');need(await gov('reject',{...up,proof:{}}))}")
    await certify('block(up)')
    assert await ev("gov('reject',up)")
    await certify("block(await wallets[0]('payment','bob',2))")
    (out/'trial.json').write_text(await ev('JSON.stringify({history:doc,checks,states,work})'))
    if not isolated:
        await x.close()
        await y.close()
    await page.close()
    if isolated:
        await operators.close()
    if not isolated:
        await other.close()
    for row in [old,settled,followup]:
        reader=await fresh.new_page()
        await reader.goto(entry+'/proof/#receipt/'+row['cid']+'/'+row['ids'][0])
        await wait(reader,'!busy && checking')
        assert await reader.evaluate('!db && receipt.id')==row['ids'][0]
        report.setdefault('cold',[]).append(await reader.evaluate('receipt'))
        await reader.close()
        save(out/'run.json',report)
    report['original']=await a.ask({'stats':True})
    report['survivor']=await b.ask({'stats':True})
    assert report['cut']['reads']==report['original']['reads'] and report['original']['submissions']==3+a.renewals
    save(out/'run.json',report)
    print('verified three receipts with signers stopped',flush=True)


async def run(out,work,isolated=False):
    root=work/'kit'
    blocks=out/'blocks'
    blocks.mkdir()
    files=build(root)
    save(out/'build.json',files)
    app=http.Application()
    async def asset(r):
        name=r.match_info['name'] or 'index.html'
        if name not in files and name!='session.json':
            raise http.HTTPNotFound()
        return http.FileResponse(root/name)
    app.router.add_get('/v/{scope:[0-9a-f]+}/{name:.*}',asset)
    app.router.add_get('/proof/{name:.*}',asset)
    app.router.add_static('/',root)
    runner,entry=await serve(app)
    a,b=await asyncio.gather(*(GrantRoute().start(work/n,blocks) for n in ['A','B']))
    try:
        async with async_playwright() as p:
            await trial(p,root,out,entry,a,b,blocks,isolated)
    finally:
        await asyncio.gather(a.close(),b.close(),runner.cleanup())


if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as temp:
        asyncio.run(run(out,Path(temp)))
