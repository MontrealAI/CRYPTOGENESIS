"""One controller, one computer. Simulated route partition, no host power control."""
from history_test import serve,launch,put,http,async_playwright
from kit import build,here,web
from mesh_trial import Panel
from port import digest,SEATS,replay
from pathlib import Path
import tempfile,time,asyncio,json,hashlib,secrets,sys,os
from aiohttp import ClientSession, WSServerHandshakeError, ClientConnectionError


class Route:
    async def start(self,directory,blocks):
        script=Path(os.environ.get('ROUTE',here/'route.mjs'))
        assert script.read_bytes()==(here/'route.mjs').read_bytes()
        self.proc=await asyncio.create_subprocess_exec('node',str(script),str(directory),str(blocks),
              stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,limit=1048576)
        self.url='http://127.0.0.1:'+str((await self.read())['port'])
        return self

    async def read(self):
        line=await asyncio.wait_for(self.proc.stdout.readline(),45)
        return json.loads(line)

    async def ask(self,obj):
        self.proc.stdin.write(json.dumps(obj).encode()+b'\n')
        await self.proc.stdin.drain()
        return await self.read()

    async def close(self):
        self.proc.stdin.close()
        await self.proc.wait()


async def trial(p,kit,work,entry,a,b,blocks,mesh):
    chrome=await launch(p,'chromium')
    other=await launch(p,'chromium')
    if mesh:
        panel=Panel(entry,a,b,blocks)
        profile=await panel.enroll(chrome,other)
        results=dict(qualification='single Linux host, browser panels and relay, isolated routes',chromium=chrome.version,blocks=[])
        async def certify(item):
            row=await panel.next()
            results['blocks'].append(row)
            return row
    else:
        operators={}
        names=[*SEATS,'witness-1','witness-2','witness-3','sponsor']
        async def setup(browser,roles):
            page=await browser.new_page()
            await page.goto(entry+'/runtime.js')
            await page.add_script_tag(url=entry+'/runtime.js')
            await page.evaluate('names=>window.roles=Object.fromEntries(names.map(n=>[n,role()]))',roles)
            for name in roles:
                operators[name]=page
        await setup(chrome,[n for n in names if n!='seat-d'])
        await setup(other,['seat-d'])
        async def call(name,*args):
            return await operators[name].evaluate('([n,...args])=>roles[n](...args)',[name,*args])
    
        roster=dict(zip(names,await asyncio.gather(*(call(n,'enroll_role',n) for n in names)),strict=True))
        commission=await operators['seat-a'].evaluate("""async r=>{
           const w=role();try{return await w('commission',r)}finally{w.close()}
        }""",roster)
        profile=commission['profile']
        await asyncio.gather(*(call(n,'bind_roster',roster,commission['digest']) for n in names))
        print('enrolled',flush=True)
        docs=dict(profile,seals=[],checkpoints=[],receipts=[])
        manifest=dict(schema='join-native-history-1',profile=put(blocks,profile),seals=[],checkpoints=[],receipts=[])
        results=dict(qualification='single Linux host, isolated lab routes only',chromium=chrome.version,blocks=[])
        async def certify(item):
            seats=[n for n in SEATS if n in operators]
            offers=await asyncio.gather(*(call(n,'admit',item) for n in seats))
            assert all(x['accepted'] and not x['duplicate'] for x in offers)
            await asyncio.sleep(.85)
            frames=[]
            for _ in range(140):
                responses=await asyncio.gather(*(call(n,'poll',[f for j,f in enumerate(frames) if j!=i])
                                               for i,n in enumerate(seats)))
                frames=[r['frame'] for r in responses]
                seal=next((r['seal'] for r in responses if r['seal']),None)
                if seal:
                    break
                await asyncio.sleep(.25)
            else:
                raise RuntimeError('No quorum')
            votes=sorted(seal['native_block']['certificate'])
            assert len(votes)>=3 and set(votes)<=set(seats)
            one=await call('witness-1','attest',seal)
            two=await call('witness-2','attest',seal,one)
            replies=await asyncio.gather(*(call(n,'accept',seal,[one,two]) for n in operators))
            cp=replies[0]
            assert all(r==cp for r in replies)
            for k,v in [('seals',seal),('checkpoints',cp['checkpoint']),('receipts',cp['receipts'])]:
                docs[k].append(v)
                manifest[k].append(put(blocks,v))
            row=dict(chain=profile['chain'],height=cp['height'],cid=put(blocks,manifest),ids=cp['ids'],
                     requests=[digest(item['body'])])
            pins=[await route.ask(row) for route in ([a,b] if len(seats)==4 else [b])]
            assert all(r['pinned']==2+3*cp['height'] for r in pins)
            results['blocks'].append(dict(row,head=cp['head'],tip=cp['tip'],votes=votes,
                                          online=seats,retained=pins,settlement=digest(cp['receipts'][0])))
            print('certified',row['height'],votes,flush=True)
            return results['blocks'][-1]
    
    first=await certify(None if mesh else await call('sponsor','permit'))
    pins={k:first[k] for k in ('height','head','tip','cid','chain')}
    pins.update(pin=profile['pin'])
    config=dict(pins=pins,providers=[a.url,b.url],relays=[a.url,b.url],direct=False,
        expiry=int(time.time()*1000)+3600000,source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
        launch='pq-only-valueless-v1',rounds='standard-dual-pq-rounds-v2')
    (kit/'chain.json').write_text(json.dumps(dict(pins=pins,providers=[a.url,b.url])))
    (kit/'session.json').write_text(json.dumps(config))
    url=entry+'/v/'+hashlib.sha256((kit/'session.json').read_bytes()).hexdigest()+'/'
    async def wait(page,predicate):
        try:
            await page.wait_for_function(predicate,timeout=75000)
        except Exception:
            print('stage',await page.inner_text('#status'),flush=True)
            raise
    async def participant(browser,locale):
        w=await browser.new_page(locale=locale,viewport={'width':390 if locale=='fr-CA' else 1120,'height':844})
        w.on('pageerror',lambda e:print('page error',e.name,flush=True))
        await w.goto(url)
        await w.locator('#create').wait_for()
        assert await w.evaluate('!view')
        return w
    async def pay(w,route,dest,amount,balance):
        await w.click('#pay')
        await w.fill('#to',dest)
        await w.fill('#amount',str(amount))
        assert str(amount+9)+' TEST' in await w.inner_text('#cost')
        await w.click('#send')
        req=(await route.read())['submission']
        assert req['key']=='intent'
        row=await certify(req['item'])
        assert [req['id']]==row['ids']
        await wait(w,f'!busy && !pending && view.balance==={balance}')
        await w.click('#verify')
        await wait(w,'!busy && checking')
        proof=await w.evaluate('receipt')
        assert proof['settlement']==row['settlement'] and proof['cid']==row['cid']
        return proof
    w=await participant(chrome,'en-CA')
    await w.click('#create')
    await wait(w,'!busy && !!view')
    await w.click('#get')
    req=(await a.read())['submission']
    assert req['key']=='request'
    await certify(None if mesh else await call('sponsor','permit',req['item']))
    await wait(w,'!busy && view.balance===100')
    old=await pay(w,a,'bob',7,84)
    before=await w.evaluate('checkpoint(view)')
    assert before['nonce']==1
    phrase=secrets.token_hex(24)
    await w.click('#recovery summary')
    await w.fill('#savePass',phrase)
    async with w.expect_download() as event:
        await w.click('#backup')
    file=work/'encrypted.json'
    await (await event.value).save_as(file)
    assert json.loads(file.read_bytes())['version']==2
    await w.close()
    # Exclude d from every later admission, poll and acceptance. Both lab processes stay up.
    if mesh:
        panel.cut=True
        results['beforeB']=await b.ask(dict(stats=True))
    else:
        del operators['seat-d']
    results['partition']=await a.ask(dict(isolate=True))
    assert results['partition']['reads']>0 and results['partition']['ready']>0
    async def unavailable():
        async with ClientSession() as session:
            async with session.get(a.url+'/ipfs/'+old['cid']+'?format=raw') as r:
                assert r.status==503
            try:
                async with session.ws_connect(a.url+'/mesh'):
                    raise AssertionError('A reachable')
            except (ClientConnectionError,WSServerHandshakeError):
                pass
    await unavailable()
    print('isolated A and seat-d',flush=True)
    fresh=await launch(p,'webkit')
    results['webkit']=fresh.version
    w=await participant(fresh,'fr-CA')
    await w.click('#restore')
    await w.set_input_files('#file',file)
    await w.fill('#pass',phrase)
    start=time.monotonic()
    await w.click('#importNow')
    await wait(w,'!busy && !!view && !receiptGate && checking')
    restored=await w.evaluate('checkpoint(view)')
    assert restored==before and await w.evaluate('receipt')==old
    results.update(before=before,restored=restored,restoreMs=round(1000*(time.monotonic()-start)),
                   restoreRawBytes=await w.evaluate('bytes'))
    print('verified balance, nonce and original receipt',flush=True)
    new=await pay(w,b,'alice',5,70)
    after=await w.evaluate('checkpoint(view)')
    assert after['nonce']==2 and after['address']==before['address'] and after['height']==4
    assert await w.locator('#events button').count()==2 and old['id']!=new['id']
    await w.close()
    file.unlink()
    for proof in (old,new):
        reader=await fresh.new_page()
        await reader.goto(entry+'/proof/#receipt/'+proof['cid']+'/'+proof['id'])
        await wait(reader,'!busy && checking')
        assert await reader.evaluate('receipt')==proof and await reader.evaluate('!db && !view')
        await reader.close()
    await unavailable()
    results.update(after=after,proofs=[old,new],coldReadback=True,
                   original=await a.ask(dict(stats=True)),survivor=await b.ask(dict(stats=True)))
    assert results['original']['reads']==results['partition']['reads']
    assert results['survivor']['submissions']==1 and results['original']['submissions']==2
    assert results['survivor']['reads']>=2*(11+14)
    if mesh:
        docs=await panel.finish(results)
    native=replay(docs,False)
    assert native['tip']==after['tip'] and native['rows'][-1]['accounts'][before['address']]==[70,2]
    results['nativeRows']=digest(native['rows'])
    results['policy']=pins['pin']
    return results


async def run(work,mesh):
    kit=work/'kit'
    blocks=work/'blocks'
    blocks.mkdir()
    files=build(kit)
    app=http.Application()
    async def asset(r):
        name=r.match_info['name'] or 'index.html'
        if name not in files and name!='session.json':
            raise http.HTTPNotFound()
        return http.FileResponse(kit/name)
    app.router.add_get('/v/{scope:[0-9a-f]+}/{name:.*}',asset)
    app.router.add_get('/proof/{name:.*}',asset)
    if mesh:
        app.router.add_static('/panel/',web)
    app.router.add_static('/',kit)
    runner,entry=await serve(app)
    a,b=await asyncio.gather(*(Route().start(work/n,blocks) for n in ['A','B']))
    try:
        async with async_playwright() as p:
            result=await trial(p,kit,work,entry,a,b,blocks,mesh)
            result['bundle']=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
            return result
    finally:
        await asyncio.gather(a.close(),b.close(),runner.cleanup())


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        result=asyncio.run(run(Path(tmp),'--mesh' in sys.argv))
        Path(sys.argv[1]).write_text(json.dumps(result,indent=2)+'\n')
        print('PASS local route isolation',result['bundle'])
