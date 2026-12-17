"""Loopback TEST only. Start a fresh private fixture, never operate a hosted room."""
from exercise import asyncio, raw, sha, Path, sys
from contextlib import asynccontextmanager
import argparse
import json
import secrets
import os
from aiohttp import web
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent


@asynccontextmanager
async def laboratory(kit, chromium=None, profile=None, *, port=0, handoff=None, compact=False, bounded=False):
    app = web.Application()
    feed,blocks={},{}
    async def head(request):
        return web.json_response(feed,headers={'Cache-Control':'no-store'})
    async def get(request):
        return web.Response(text=blocks[request.match_info['cid']],headers={'Cache-Control':'no-store'})
    app.router.add_get('/tip',head)
    app.router.add_get('/ipfs/{cid}',get)
    app.router.add_static('/',kit)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner,'127.0.0.1',port).start()
    try:
        async with async_playwright() as p:
            driver = p.chromium if chromium and chromium != "webkit" else p.webkit
            options = {'executable_path': chromium} if driver.name=="chromium" else {}
            if compact and driver.name=='chromium':
                options['args']=['--disable-gpu','--disk-cache-size=1048576',
                                 '--js-flags=--optimize-for-size --no-wasm-tier-up']
            if bounded:
                options['args'][-1]+=' --expose-gc'
            b = await driver.launch(**options)
            seat_browser = None
            control = None
            witness_browser = None
            try:
                url = f'http://127.0.0.1:{runner.addresses[0][1]}/lab.html'
                panels = {}
                profile_lock=asyncio.Lock()

                async def new_panel(i):
                    nonlocal seat_browser
                    if chromium and i in (0,1,2):
                        async with profile_lock:
                            if seat_browser is None:
                                seat_browser = await driver.launch_persistent_context(profile, **options)
                            panel = await seat_browser.new_page()
                    else:
                        panel = await b.new_page()
                    await panel.goto(url)
                    await panel.evaluate('window.workerRole=role();void 0')
                    panels[i] = panel
                    return panel

                async def close_signers():
                    nonlocal seat_browser, witness_browser, fixture
                    for browser in (seat_browser,witness_browser):
                        if browser is not None:
                            await browser.close()
                    for i in (0,1,2):
                        old=panels.pop(i,None)
                        if old is not None and not old.is_closed():
                            raise RuntimeError('Original signer browser is still open')
                    if fixture is not None and not fixture.is_closed():
                        raise RuntimeError('Original fixture browser is still open')
                    seat_browser=None
                    witness_browser=None
                    fixture=None

                # A seat still signs and verifies its own votes. Avoid materializing
                # three large journal images concurrently on one physical machine.
                journal_turn=asyncio.Lock()
                async def call(i,args):
                    if compact and args[0] not in ('seat','close'):
                        async with journal_turn:
                            return await invoke(i,args)
                    return await invoke(i,args)

                async def invoke(i,args):
                    if i not in range(4):
                        raise ValueError('unknown seat')
                    if i not in panels:
                        if args[0] != 'seat':
                            raise ValueError('missing seat')
                        await new_panel(i)
                    if args[0]=='close':
                        return await panels[i].close()
                    return await panels[i].evaluate("args=>workerRole(...args)",args)

                fixture = None
                fixture_pin=None
                async def open_fixture(mode,pin=None):
                    nonlocal fixture,witness_browser
                    witness_browser=await driver.launch_persistent_context(profile.parent/'private-witness-profile',**options)
                    fixture=await witness_browser.new_page()
                    await fixture.goto(url)
                    await fixture.evaluate('window.persistingFixtures=sharedFixtures(); void 0')
                    return await fixture.evaluate("args=>persistingFixtures(...args)",['fixture_identity',mode,pin])
                if chromium and handoff is None:
                    fixture_pin=await open_fixture('create')

                async def fixture_call(args):
                    if fixture is None:
                        raise RuntimeError('Fixture is not available')
                    return await fixture.evaluate("args=>persistingFixtures(...args)",args)

                async def open_controller():
                    nonlocal control
                    control = await driver.launch(**options) if chromium else b
                    page = await control.new_page()
                    await page.goto(url)
                    await page.expose_function("seatCall",call)
                    if fixture:
                        await page.expose_function("fixtureCall",fixture_call)
                    await page.evaluate("""(remoteFixtures)=>{
                      let serial=0
                      role=()=>{
                        const i=serial++,send=(...args)=>seatCall(i,args)
                        send.close=()=>send('close')
                        return send
                      }
                      if(remoteFixtures)sharedFixtures=()=> (...args)=>fixtureCall(args)
                    }""",bool(fixture))
                    await page.add_script_tag(path=str(HERE.parent/'sequence.js'))
                    return page

                async def close_controller():
                    nonlocal control
                    if control is not None and control is not b:
                        await control.close()
                    control=None

                async def replace_controller(previous, pth, checkpoint):
                    await close_controller()
                    await close_signers()
                    if previous is not None and not previous.is_closed():
                        raise RuntimeError('Original controller did not close')
                    persisted=pth if isinstance(pth,dict) else json.loads(pth.read_bytes())
                    if persisted.get('root')!=checkpoint['cid'] or persisted.get('pins')!=checkpoint['pins']:
                        raise RuntimeError('Controller checkpoint mismatch')
                    witness=await client(b,url)
                    try:
                        observed=await witness.evaluate('openClient',dict(anchor=checkpoint['pins']))
                        if observed['head']!=checkpoint['tip'] or observed['height']!=checkpoint['height']:
                            raise RuntimeError('Certified replay disagrees with controller checkpoint')
                    finally:
                        await witness.context.close()
                    authority=persisted['authority']
                    if (set(authority['seats'])!={'seat-a','seat-b','seat-c'} or
                        any(v['boundary']['chain']!=checkpoint['pins']['chain'] or
                        v['boundary']['tip']!=checkpoint['tip'] or
                        v['boundary']['height']!=checkpoint['height'] or
                        v['boundary']['member']!=k for k,v in authority['seats'].items())):
                        raise RuntimeError('Missing or stale quorum journals')
                    pin=await open_fixture('restore',authority['fixture'])
                    if pin!=authority['fixture']:
                        raise RuntimeError('Original witness authority unavailable')
                    doc=persisted['doc']
                    result=await fixture_call(['fixture_restore',doc,authority['roster'],dict(
                        height=checkpoint['height'],tip=checkpoint['tip'],chain=checkpoint['pins']['chain'])])
                    if result!=dict(height=checkpoint['height'],tip=checkpoint['tip']):
                        raise RuntimeError('Fixture did not reopen certified head')
                    for i,name in enumerate(('seat-a','seat-b','seat-c')):
                        panel=await new_panel(i)
                        await resume(panel,doc,authority['seats'][name],name)
                    candidate=await open_controller()
                    await candidate.evaluate("""async saved=>{
                      const cfg={chain:saved.doc.chain,pin:saved.doc.pin,genesis:saved.doc.genesis,policy:saved.doc.policy}
                      need(await rawCID(enc.encode(canon(cfg)))===saved.manifest.profile)
                      need(await rawCID(enc.encode(canon(saved.manifest)))===saved.root)
                      for(const k of ['seals','checkpoints','receipts']){
                        need(saved.doc[k].length===saved.manifest[k].length)
                        for(let i=0;i<saved.doc[k].length;i++)
                          need(await rawCID(enc.encode(canon(saved.doc[k][i])))===saved.manifest[k][i])
                      }
                      const shared=sharedFixtures()
                      let tail=Promise.resolve()
                      const fixture=n=>(...args)=>tail=tail.then(()=>shared(n,...args))
                      for(const n of names)wallets.push(fixture(n))
                      gov=fixture('gov')
                      for(const n of roster.slice(0,3))validators.push(role())
                      active=validators.slice()
                      const tips=await call(active,'ping_seat')
                      const observed=await gov('status')
                      need(tips.every(t=>t===saved.states.at(-1).tip))
                      need(canon(observed)===canon(saved.states.at(-1)))
                      doc=saved.doc;pins=saved.pins;work=saved.work;root=saved.root
                      Object.assign(manifest,saved.manifest)
                      states.push(...saved.states)
                      checks.push(...saved.checks)
                    }""",persisted)
                    return candidate

                print(driver.name,b.version,flush=True)
                if handoff is None:
                    page=await open_controller()
                    await page.evaluate('async()=>{seats=await setup()}')
                else:
                    saved,checkpoint,objects=handoff
                    blocks.update(objects)
                    feed.update(root=checkpoint['cid'],pending=None)
                    fixture_pin=saved['authority']['fixture']
                    page=await replace_controller(None,saved,checkpoint)
                    await page.evaluate('roster=>{seats=roster}',saved['authority']['roster'])
                yield (page,panels,b,url,feed,blocks,bool(chromium),
                       driver,options,close_signers,replace_controller,close_controller,fixture_pin)
            finally:
                await close_controller()
                await close_signers()
                await b.close()
    finally:
        await runner.cleanup()


async def drain(panel):
    pin = await panel.evaluate("workerRole('drain')")
    print('drained',pin['boundary']['height'],flush=True)
    await panel.evaluate("""async()=>{
       let refused=false
       try{await workerRole('ping_seat')}catch(e){refused=String(e).includes('Worker stopped')}
       if(!refused)throw Error('Drained worker resumed')
       workerRole.close()
    }""")
    await panel.wait_for_function("async()=>!(await navigator.locks.query()).held.length")
    return pin


async def resume(panel,doc,pin,name):
    await panel.evaluate("""async([pin,genesis,name])=>{
       const stale=role()
       let refused=false
       try{await stale('resume',name,{...pin,stamp:'0'.repeat(64)},genesis)}
       catch(e){refused=String(e).includes('Invalid transition')}
       finally{stale.close()}
       if(!refused)throw Error('Invalid journal pin accepted')
    }""",[pin,doc['genesis'],name])
    await panel.wait_for_function("async()=>!(await navigator.locks.query()).held.length")
    result=await panel.evaluate("""async([pin,genesis,name])=>{
       workerRole=role()
       return workerRole('resume',name,pin,genesis)
    }""",[pin,doc['genesis'],name])
    assert result==pin['boundary']
    print('reopened',name,result['height'],flush=True)
    return pin


async def client(browser,url):
    p=await browser.new_page()
    await p.goto(url)
    await p.add_script_tag(url='/stream.js')
    await p.add_script_tag(path=str(HERE/'client.js'))
    return p


async def run(kit,out,chromium=None):
    out.mkdir(mode=0o700)
    async with laboratory(kit,chromium,out/'private-seat-a-profile') as (page,panels,b,url,feed,blocks,replace_browser,driver,options,close_signers,replace_controller,close_controller,fixture_pin):
        log=dict(engine=b.version,transport='loopback',events=[],viewer=[])
        if replace_browser:
            log['recoveryScope']='controller, signing quorum and witness fixture browsers closed and reopened on original certified TEST chain'
        viewer=None
        pending=None
        steps=['compute','grant','first','second','job_commission','job_submit','job_review','job_accept','job_settle']
        for h,step in enumerate(steps,1):
            if step=='grant':
                req=await holder.evaluate("w('grant')")
                item=await page.evaluate("req=>wallets[0]('permit_guest',req)",req)
            elif step in ('first','second'):
                item=await holder.evaluate("n=>w('send','recipient',n)",7 if step=='first' else 5)
            else:
                item=await page.evaluate('prepare',step)
            txid=sha(raw(item))
            feed['pending']=txid
            row=dict(tx=txid,step=step,height=h)
            if viewer and h not in (6,7):
                pending=await viewer.evaluate('observe()')
                assert pending['pending']==txid and pending['pageID']==initial['pageID']
                assert await viewer.locator('body').inner_text()=='Pending '+txid
                row['sawPending']=True
            result=await page.evaluate('execute',item)
            assert result['ids']==[txid] and result['height']==h
            print(step,h,flush=True)
            row['cid']=result['cid']
            log['events'].append(row)
            blocks.update(result.pop('blocks'))
            feed.update(root=result['cid'],pending=None)
            (out/'trial.json').write_text(await page.evaluate('JSON.stringify({history:doc,checks,states,work})'))
            if h==1:
                anchor=await page.evaluate('pins')
                viewer=await client(b,url)
                initial=await viewer.evaluate('openClient',dict(anchor=anchor))
                holder=await client(b,url)
                await holder.evaluate('openClient',dict(anchor=anchor,holder=True))
            if h in (2,3,4):
                account=await holder.evaluate('observe()')
                log[step]=account['holder']
                assert account['holder']['balance']=={2:100,3:84,4:70}[h]
                assert account['holder']['nonce']==h-2
                if h==3:
                    passphrase=secrets.token_hex(24) if replace_browser else None
                    if replace_browser:
                        holder_id=account['pageID']
                        backup=await holder.evaluate("values=>exportHolder(...values)",[anchor,txid,passphrase])
                        await holder.context.close()
                        assert holder.is_closed()
                        holder=await client(b,url)
                        assert await holder.evaluate("!backupKey&&!box&&!iv")
                        log['walletRecoveryScope']='old guest context closed; encrypted export imported into separate clean context'
                    else:
                        backup=None
                        await holder.evaluate('w.close()')
                    doc=await page.evaluate('doc')
                    if replace_browser:
                        custody={}
                        for i,name in enumerate(('seat-a','seat-b','seat-c')):
                            custody[name]=await drain(panels[i])
                        pin=custody['seat-a']
                        continuity=out/'controller-public-state.json'
                        state=json.loads(await page.evaluate('JSON.stringify({doc,pins,work,root,manifest,states,checks})'))
                        state['authority']=dict(seats=custody,fixture=fixture_pin,roster=await page.evaluate('seats'))
                        with continuity.open('x') as handle:
                            json.dump(state,handle)
                            handle.flush()
                            os.fsync(handle.fileno())
                        page=await replace_controller(page,continuity,dict(
                            cid=result['cid'],pins=anchor,tip=account['head'],height=h))
                        log['controllerRecovery']=dict(height=h,root=result['cid'],
                             scope='controller, three validators and witness fixture re-opened after complete signing shutdown')
                        print('original signing quorum and fixture recovered from durable state',flush=True)
                    else:
                        pin=await drain(panels[0])
                        await resume(panels[0],doc,pin,'seat-a')
                    assert pin['boundary']['tip']==account['head']
                    log['restart']=pin
                    if replace_browser:
                        checks=await holder.evaluate(
                            """async ([anchor, backup, pass, id])=>{
                              const changed={...backup,box:(backup.box[0]==='0'?'1':'0')+backup.box.slice(1)}
                              const cases=[[anchor,backup,pass+'wrong',id],
                                [{...anchor,chain:anchor.chain+'-other'},backup,pass,id],
                                [anchor,changed,pass,id],
                                [anchor,backup,pass,'0'.repeat(64)]]
                              for(const v of cases){
                                let refused=false
                                try{const seed=await importedSeed(...v);seed.fill(0)}catch{refused=true}
                                if(!refused)throw Error('Invalid backup accepted')
                              }
                              return cases.length
                            }""",[anchor,backup,passphrase,txid])
                        assert checks==4
                        log['backupRefusals']=checks
                    restored=await holder.evaluate('openClient',dict(anchor=anchor,holder=True,restore=not bool(backup),selected=txid,backup=backup,passphrase=passphrase))
                    assert restored['holder']==account['holder'] and restored['proof']==account['last']
                    if replace_browser:
                        assert restored['pageID']!=holder_id
                    log['restored']=dict(holder=restored['holder'],proof=restored['proof'])
                if h==4:
                    await holder.context.close()
            if h in (6,7):
                assert await viewer.evaluate("""async()=>{
                  try{await jsonRead('/tip');return false}catch{return state.height===5}
                }""")
                if h==6:
                    continue
                await viewer.context.set_offline(False)
                await viewer.wait_for_function('navigator.onLine')
            report=initial if h==1 else await viewer.evaluate('observe()')
            assert report['pageID']==initial['pageID'] and report['height']==h
            assert report['added']==[e['tx'] for e in log['events'][-(2 if h==7 else 1):]]
            assert (await viewer.locator('body').inner_text()).count('Finalized')==h
            assert not (await viewer.evaluate('observe()'))['added']
            if h==5:
                await viewer.context.set_offline(True)
            log['viewer'].append(dict(height=h,added=report['added'],last=report['last']))
            (out/'observations.json').write_bytes(raw(log))
        assert (await page.evaluate('states.at(-1).job.status'))=='settled'
        if replace_browser:
            # No browser holding signer/controller state remains. Only the served public proof survives.
            await close_signers()
            await close_controller()
            await b.close()
            cold=await driver.launch(**options)
            try:
                page2=await client(cold,url)
                receipt=log['events'][2]['tx']
                parsed=await page2.evaluate('openClient',dict(anchor=anchor,selected=receipt))
                assert parsed['holder'] is None and parsed['height']==9
                assert parsed['proof']==log['restored']['proof']
                assert parsed['added']==[x['tx'] for x in log['events']]
                log['coldReader']=dict(height=parsed['height'],receipt=receipt,proof=parsed['proof'],
                    scope='controller, signer and original viewer browsers closed; loopback proof server retained')
                (out/'observations.json').write_bytes(raw(log))
                print('signer-free reader recovered old receipt after closing every browser',flush=True)
            finally:
                await cold.close()
        print('completed',flush=True)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('kit',type=Path)
    arg.add_argument('out',type=Path)
    arg.add_argument('--chromium-process',help='path to Chromium or webkit; reopen the controller, quorum and witness')
    opts=arg.parse_args()
    asyncio.run(run(opts.kit,opts.out,opts.chromium_process))
