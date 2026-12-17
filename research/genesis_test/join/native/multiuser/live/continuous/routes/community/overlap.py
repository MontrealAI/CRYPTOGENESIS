"""Exercise two real browser wallets against a single-slot *test double* in memory.
No server, failure domains or live service. The unmodified lab certifies accepted packets.
"""
import asyncio
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit

from browser import PublicArchive, SITE, NODE, local, raw, require, cid, sha
from jobs_test import collect, replay


async def payments(browser, lab, out, first):
    path=out.parent/(out.name+'.json')
    pins=await lab.evaluate('pins')
    path.write_bytes(raw(dict(pins=pins,root=first['cid'])))
    a=PublicArchive(out.parent,out.name,Path(sys.argv[3]).resolve())
    a.online=4
    inbox=asyncio.Queue()
    headers={'Access-Control-Allow-Origin':SITE,'Access-Control-Allow-Methods':'POST',
             'Access-Control-Allow-Headers':'Content-Type'}
    async def handle(route):
        req=route.request
        if req.url==NODE+'/submit/'+a.room:
            if req.method=='OPTIONS':
                return await route.fulfill(status=204,headers=headers)
            require(req.method=='POST','Wrong method')
            data=req.post_data_json
            require(sha(raw(data['item']['body'] if data['key']=='request' else data['item']))==data['id'],'ID')
            await inbox.put((route,data))
            return
        await a.handle(route)

    async def wallet(lang):
        context=await browser.new_context(service_workers='block')
        await context.route('**/*',handle)
        p=await context.new_page()
        p.set_default_timeout(90000)
        p.on('pageerror',lambda e:print(str(e)[:400],file=sys.stderr))
        await p.goto(SITE+'/wallet.html?'+lang+'&net='+sha(a.pin)+'#'+a.room)
        await p.locator('#create').click()
        await p.wait_for_function('!busy')
        require(await p.evaluate('writable()&&!pending'), 'No fresh wallet')
        return p

    async def include(record):
        data=await lab.evaluate("""async r=>{
          const item=await wallets[0]('admission',r.key,r.item)
          need(!!item)
          return block(item)
        }""",record)
        for k,v in data.pop('blocks').items():
            require(cid(v.encode())==k,'Wrong object')
            (out/k).write_bytes(v.encode())
        a.m=json.loads(local(out,data['cid']))
        a.entries.append(data)
        a.height+=1
        require(data['height']==a.height,'Skipped block')
        return data

    async def receive():
        return await asyncio.wait_for(inbox.get(),60)

    async def ack(route,data):
        await route.fulfill(headers=headers,json={'queued':data['id']})

    async def ready(p,amount):
        await p.wait_for_function('!busy&&!pending&&view.balance==='+str(amount)+'&&writable()')

    p,q=await asyncio.gather(wallet('en'),wallet('fr'))
    print('Two wallets ready',flush=True)
    await asyncio.gather(*(w.locator('#get').click() for w in [p,q]))
    r1,g1=await receive()
    r2,g2=await receive()
    if g1['item']['body']['payload']['account']!=await p.locator('#account').text_content():
        p,q=q,p
    require(g1['item']['body']['nonce']==g2['item']['body']['nonce'] and g1['id']!=g2['id'],'No contention')
    await r2.fulfill(status=429,headers=headers)
    await ack(r1,g1)
    await include(g1)
    await ready(p,100)
    await q.wait_for_function('!busy')
    await q.locator('#refresh').click()
    await q.wait_for_function('!busy&&!pending&&!view.known')
    require(await q.evaluate("store('supersededGrant')")==g2['id'],'No spent nonce record')
    # A genuinely new user action, never an automatic retry under another ID.
    await q.locator('#get').click()
    r3,g3=await receive()
    require(g3['id']!=g2['id'] and g2['item']['body']['payload']==g3['item']['body']['payload'],'New claim')
    await ack(r3,g3)
    await include(g3)
    await ready(q,100)
    async def send(w):
        await w.locator('#pay').click()
        await w.locator('#to').fill('bob')
        await w.locator('#amount').fill('5')
        require('9 TEST' in await w.locator('#cost').text_content(),'Fee missing')
        await w.locator('#send').click()
    await asyncio.gather(send(p),send(q))
    r4,t1=await receive()
    r5,t2=await receive()
    if t1['item']['body']['actor']!=await p.locator('#account').text_content():
        p,q=q,p
    await r5.fulfill(status=429,headers=headers)
    await r4.abort()
    await include(t1)
    await p.wait_for_function('!busy')
    await p.locator('#refresh').click()
    await ready(p,86)
    await q.wait_for_function('!busy')
    await q.locator('#resume').click()
    r6,retry=await receive()
    require(retry==t2,'Changed signed retry')
    await ack(r6,retry)
    await include(retry)
    await ready(q,86)
    for w in (p,q):
        await w.locator('#verify').click()
        await w.wait_for_function("!busy&&msg==='checked'")
        require(await w.evaluate('view.nonce===1&&view.activity.length===2'),'Accounting')
    require(inbox.empty(),'Unexpected resubmission')
    doc=await lab.evaluate('doc')
    ch,_,rows=replay(doc,False,recover=True)
    ids=[x for r in rows for x in r['ids']]
    require(len(set(ids))==len(ids)==5 and ids[-2:]==[t1['id'],t2['id']],'Duplicates')
    require(sum(r['fees'] for r in rows)==55 and rows[-1]['accounts']['bob'][0]==110,'Fees or recipient')
    require(all(rows[-1]['accounts'][t['item']['body']['actor']]==[86,1] for t in [t1,t2]),'Balance')
    path.write_bytes(raw(dict(pins=pins,root=a.entries[-1]['cid'])))
    return dict(scope='Intercepted transport only',browser=browser.version,chain=ch.chain_id,
                original_claims=[g1['id'],g2['id']],superseded=g2['id'],new_claim=g3['id'],
                ambiguous=t1['id'],identical_retry=t2['id'],fees=55,balances=[86,86],nonces=[1,1],
                rows=[dict(height=i+1,root=e['cid'],tx=ids[i],receipt=a.m['receipts'][i],
                     settlement=rows[i]['settlements'][0],fee=rows[i]['fees']) for i,e in enumerate(a.entries)])


if __name__=='__main__':
    out,kit=map(lambda x:Path(x).resolve(),sys.argv[1:3])
    print(json.dumps(asyncio.run(collect(kit,out,payments)),indent=2))
