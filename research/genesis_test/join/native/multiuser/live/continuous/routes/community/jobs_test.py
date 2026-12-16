"""Private synthetic rule qualification in the pinned TEST kit. No wallet or live service."""
import asyncio
import json
import mimetypes
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

from playwright.async_api import async_playwright
from proof_mirror import require, cid, raw, local, prefix
from port import replay, digest, FUNDS, StandardNativeLedger, verify_certified, c

ORIGIN = 'https://fixture.invalid'


async def collect(kit, out, payment_case=None):
    require(not out.exists(),'New test directory required')
    out.mkdir(mode=0o700)
    async def file(route):
        u = urlsplit(route.request.url)
        p = kit/u.path.lstrip('/')
        if route.request.method!='GET' or u.netloc!='fixture.invalid' or kit not in p.resolve().parents or not p.is_file():
            return await route.abort()
        await route.fulfill(body=p.read_bytes(),content_type=mimetypes.guess_type(str(p))[0] or 'application/octet-stream')

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.environ['CHROMIUM'],
            args=['--disable-gpu','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            page = await browser.new_page(service_workers='block')
            await page.context.route('**/*',file)
            page.on('console',lambda m:print(m.text,flush=True) if m.text.startswith('CHECK') else None)
            await page.goto(ORIGIN+'/lab.html')
            ev=page.evaluate
            async def step(expr):
                result = await asyncio.wait_for(ev('async()=>'+expr),180)
                for name,value in result.pop('blocks').items():
                    require(cid(value.encode())==name,'Bad object')
                    (out/name).write_bytes(value.encode())
                return result
            await ev('async()=>{window.seats=await setup()}')
            first=await step("block(await wallets[0]('payment','alice',7))")
            if payment_case:
                return await payment_case(browser, page, out, first)
            await ev('root=>reconcile(root)',first['cid'])
            await step("upgrade('compute')")
            await step("block(await wallets[0]('operation','job_commission'))")
            await step("""block(await wallets[0]('contract','job_commission',{
              job:'expiry-case',worker:'alice',reviewer:'bob',arbiter:'recipient',
              amount:21,spec:work.spec,expires:8}))""")
            await ev("""async()=>{validators.push(role())
              seats['seat-e']=await validators[4]('seat','seat-e')}""")
            await step('change(3,4,seats)')
            await step("upgrade('commerce')")
            for i,op in [(1,'job_submit'),(2,'job_review'),(0,'job_accept'),(1,'job_settle')]:
                await step("block(window.previous=await wallets[%d]('operation','%s'))"%(i,op))
            await ev("async()=>{checks.push(await gov('reject',window.previous))}")
            await step("block(window.previous=await wallets[0]('contract','job_refund',{job:'expiry-case'}))")
            await ev("async()=>{checks.push(await gov('reject',window.previous))}")
            last=await step("block(await wallets[1]('payment','bob',5))")
            data=await ev('()=>({pins,checks,states})')
            data.update(root=last['cid'],browser=browser.version)
            (out/'index.json').write_bytes(raw(data))
        finally:
            await browser.close()


def audit(out):
    info=json.loads((out/'index.json').read_bytes())
    pins=info['pins']
    def get(k):
        return json.loads(local(out,k))
    m=get(info['root'])
    doc=get(m['profile'])
    for k in ('seals','receipts','checkpoints'):
        doc[k]=[get(ref) for ref in m[k]]
    require(doc['chain']==pins['chain'] and pins['pin']==doc['pin'] and
            pins['cid']==cid(prefix(m,1)) and pins['head']==digest(doc['checkpoints'][0]),'Origin')
    chain,_,rows=replay(doc,False,recover=True)
    require(chain.height==12 and rows[0]['receipt']['block_hash']==pins['tip'],'History')
    check=StandardNativeLedger(doc['genesis'],c)
    receipts=[]
    for h,(seal,row) in enumerate(zip(doc['seals'],rows,strict=True),1):
        check=verify_certified(check,seal)
        block=seal['native_block']
        tx,=block['body']['transactions']
        body=tx['body']
        op=body['payload'].get('action',body['payload'].get('stage',body['kind']))
        jobs=check.state.get('compute',{}).get('jobs',{})
        locked=sum(j['escrow'] for j in jobs.values())
        require(sum(v[0] for v in row['accounts'].values())+locked==sum(FUNDS.values()),'Conservation')
        require(check.tip==info['states'][h]['tip'] and jobs.get('join-qualification')==info['states'][h]['job'],'Browser parity')
        require(locked==[0,0,40,61,61,61,61,61,61,21,0,0][h-1],'Escrow changed')
        if h>=6:
            require('seat-d' not in row['certificate'],'Retired seat')
        if h in (10,11,12):
            before=rows[h-2]['accounts']
            after=row['accounts']
            name,amount={10:('alice',40),11:('sponsor',21),12:('alice',-5)}[h]
            require(after[name][0]==before[name][0]+amount-row['fees'] and after[name][1]==before[name][1]+1,'Payment delta')
            if h==12:
                require(after['bob'][0]==before['bob'][0]+5,'Recipient delta')
        root=cid(prefix(m,h))
        local(out,root)
        receipts.append(dict(height=h,action=op,tx=row['ids'][0],receipt=m['receipts'][h-1],
                         root=root,settlement=row['settlements'][0],votes=sorted(row['certificate']),
                         fee=row['fees'],escrow=locked))
    require([r['action'] for r in receipts]==['transfer','compute','job_commission','job_commission',
        'replace_validator','commerce','job_submit','job_review','job_accept','job_settle','job_refund','transfer'],'Order')
    require(len(set(r['tx'] for r in receipts))==12 and len(info['checks'])==6 and
            all(len(x)==2 for x in info['checks']),'Refusals')
    require(jobs['expiry-case']['reason']=='expired' and jobs['join-qualification']['status']=='settled','Terminal states')
    from sovereign_compute import native_sdk
    from cryptogenesis.ledger import LedgerError
    refused={}
    for index in (9,10):
        old=doc['seals'][index]['native_block']['body']['transactions'][0]['body']
        fresh=chain.transaction('compute',old['actor'],old['payload'],valid_for=1)
        require(fresh['nonce']>old['nonce'],'Did not advance nonce')
        try:
            native_sdk.simulate(chain,fresh)
        except LedgerError as exc:
            refused[old['payload']['action']]=str(exc)
        else:
            raise ValueError('Repeated outcome')
    require(check.state_commitment()==chain.state_commitment(),'Preview changed state')
    return dict(fresh_nonce_refusals=refused,scope='Private browser fixture only. Separate TEST history.',browser=info['browser'],
                chain=chain.chain_id,first=pins['cid'],tip=chain.tip,state=chain.state_commitment(),
                supply=sum(FUNDS.values()),fees=sum(r['fee'] for r in receipts),checks=info['checks'],rows=receipts)


if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    if len(sys.argv)==3:
        asyncio.run(collect(Path(sys.argv[2]).resolve(),out))
    print(json.dumps(audit(out),indent=2))
