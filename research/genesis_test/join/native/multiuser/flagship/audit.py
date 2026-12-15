"""Same sealed history, new browser, native Wasmtime 51 replay, no keys."""
import asyncio, os, tempfile
from importlib.metadata import version
from aiohttp import web
from playwright.async_api import async_playwright
from build import build
from vectors import cases, program
from port import *
from sovereign_compute import native, native_sdk, isolated_vm

here=Path(__file__).resolve().parent
def require(ok,reason):
    if not ok:
        raise ValueError(reason)

dispatch=command
exec(compile((here/'operations.py').read_bytes(),'operations.py','exec'))

def inspect(archive):
    data=archive['history']
    chain,_,rows=replay(data,False,recover=True)
    states=archive['states']
    require(len(states)==chain.height+1,'missing height')
    seen=[]
    check=StandardNativeLedger(data['genesis'],c)
    held=[]
    intervals={}
    settled={}
    initial=None
    guests=[]
    payments=[]
    for i,(seal,row) in enumerate(zip(data['seals'],rows,strict=True),1):
        check=verify_certified(check,seal)
        item=seal['native_block']['body']['transactions'][0]['body']
        step=item['payload'].get('action',item['kind'])
        job=check.state.get('compute',{}).get('jobs',{}).get('join-qualification')
        jobs=check.state.get('compute',{}).get('jobs',{})
        escrow=sum(v['escrow'] for v in jobs.values())
        for key,record in jobs.items():
            if record['escrow']:
                intervals.setdefault(key,[]).append(i)
        if step=='sponsor_account':
            who=item['payload']['account']
            require(who not in guests and row['accounts'][who]==[100,0],'one grant')
            guests.append(who)
        if step=='transfer' and item['actor'] in guests:
            payer=item['actor']
            before=rows[i-2]['accounts'][payer]
            require(row['accounts'][payer]==[before[0]-item['payload']['amount']-row['fees'],before[1]+1],'payment')
            payments.append([i,item['payload']['amount'],row['fees'],*row['accounts'][payer]])
        if step=='job_commission':
            require(item['actor']==guests[0],'restored sponsor')
            if initial is None:
                initial=item['actor']
        if step=='job_accept':
            require(item['actor']==initial,'sponsor acceptance')
        if escrow:
            held.append(i)
        require(job==states[i]['job'] and check.tip==states[i]['tip'],'browser state')
        require(sum(a[0] for a in row['accounts'].values())+escrow==sum(FUNDS.values()),'supply')
        require(len(row['certificate'])>=3 and all(set(v)==set(PREFIX) for v in seal['native_block']['certificate'].values()),'vote')
        if step=='job_settle':
            key=item['payload']['input']['job']
            require(key not in settled and jobs[key]['status']=='settled' and jobs[key]['escrow']==0,'one payout')
            worker=jobs[key]['worker']
            require(worker==item['actor'],'worker settlement')
            amount=jobs[key]['amount']
            require(rows[i-2]['accounts'][worker][0]+amount-row['fees']==row['accounts'][worker][0],'payout')
            settled[key]=[i,amount,row['fees'],row['ids'][0],row['settlements'][0]]
        seen.append(step)
    require(len(guests)==2 and len(set(guests))==2 and seen.count('replace_validator')==2,'sequence')
    require(payments==[[3,7,9,84,1],[5,5,9,70,2],[6,1,9,60,3]],'returning wallet')
    require(intervals=={'join-qualification':list(range(8,14)), 'join-followup':list(range(17,21))},'escrow interval')
    require(len(settled)==2 and jobs['join-followup']['worker']==guests[1],'followup')
    require(jobs['join-qualification']['evidence']!=jobs['join-followup']['evidence'],'reuse')
    require(rows[-1]['accounts'][guests[0]]==[3,7] and rows[-1]['accounts'][guests[1]]==[104,2],'guest accounting')
    for key in jobs:
        try:
            preview(chain,jobs[key]['worker'],'job_settle',dict(job=key))
        except ledger.LedgerError as exc:
            require('already resolved' in str(exc),'wrong refusal')
        else:
            raise AssertionError('duplicate payout')
    require([t['stage'] for t in check.state['profile_reviews']]==['compute','commerce'],'admission')
    require(len(archive['checks'])==5 and all(len(x)==2 for x in archive['checks']),'rejection evidence')
    return dict(chain=chain.chain_id,genesis=digest(data['genesis']),pin=data['pin'],head=digest(data['checkpoints'][0]),
                tip=chain.tip,state=chain.state_commitment(),height=chain.height,steps=seen,escrowHeights=intervals,settled=settled,payments=payments,
                fees=sum(x['fees'] for x in rows),votes=min(len(x['certificate']) for x in rows))

async def compare(out,root):
    archive=json.loads((out/'trial.json').read_bytes())
    data=archive['history']
    summary=inspect(archive)
    queries=cases('deploy' in summary['steps'])
    require(version('wasmtime')=='51.0.0','wrong Wasmtime')
    reference=comparison(data,queries)
    require('already resolved' in reference['results'][-1]['message'],'duplicate not refused')
    gap=['deploy',dict(contract=2,module=program('200279'))]
    # local.get 2, i64.clz
    ch,_,_=replay(data,False,recover=True)
    require(preview(ch,'sponsor',*gap)[1]['execution']['status']=='committed','gap not real')
    manifest=build(root)
    app=web.Application()
    app.router.add_static('/',root)
    runner=web.AppRunner(app)
    await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    base='http://127.0.0.1:'+str(runner.addresses[0][1])
    async with async_playwright() as p:
        browser=await p.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        try:
            page=await browser.new_page()
            await page.goto(base+'/lab.html')
            # Terminate a read-only worker after it starts, then retry from zero.
            await page.evaluate("""async doc=>{
              const r=role()
              await r('replay',{...doc,seals:doc.seals.slice(0,1),receipts:doc.receipts.slice(0,1),checkpoints:doc.checkpoints.slice(0,1)},false)
              r('compare',doc,[]).catch(()=>{})
              await delay(50)
              r.close()
            }""",data)
            result=await page.evaluate("""async ([doc,queries])=>{
              const r=role()
              try{return await r('compare',doc,queries)}finally{r.close()}
            }""",[data,queries])
            for key in reference:
                if reference[key]!=result[key]:
                    if key=='results':
                        print([(i,a,b) for i,(a,b) in enumerate(zip(reference[key],result[key])) if a!=b][:1])
                    raise ValueError('mismatch '+key)
            prefix={k:v for k,v in data.items() if k not in ('checkpoints','seals','receipts')}
            for key in ('checkpoints','seals','receipts'):
                prefix[key]=data[key][:summary['steps'].index('advance_profile')+1]
            error=await page.evaluate("""async ([doc,gap])=>{
              const r=role()
              try{await r('compare',doc,[gap]);return false}
              catch(e){return String(e).includes('WorkerUnavailable')}
              finally{r.close()}
            }""",[prefix,gap])
            require(error,'unsupported code must halt')
            summary.update(browser=browser.version,wasmtime=version('wasmtime'),queries=queries,
                results=[x.get('execution',x) for x in reference['results']],gap=gap,refusedLocally=error,
                replayDigest=digest(result),historySHA256=hashlib.sha256((out/'trial.json').read_bytes()).hexdigest(),
                replayBuild=digest(manifest),originalBuild=digest(json.loads((out/'build.json').read_bytes())))
            (out/'comparison.json').write_text(json.dumps(summary,indent=2)+'\n')
            print('matched',summary['height'],len(queries),summary['replayDigest'])
        finally:
            await browser.close()
            await runner.cleanup()
if __name__=='__main__':
    with tempfile.TemporaryDirectory() as dest:
        asyncio.run(compare(Path(sys.argv[1]),Path(dest)))
