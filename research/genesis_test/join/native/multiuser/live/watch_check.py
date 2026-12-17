"""Replay a recorded journey on a temporary loopback room. No participant sessions."""
import asyncio
import json
import sys
import tempfile
import time
from pathlib import Path

from assemble import kit
from exercise import raw, sha
from history_test import serve, launch, http, async_playwright


async def check(folder, root, engine):
    rows=json.loads((folder/'run.json').read_bytes())['blocks'][:3]
    pins=json.loads((folder/'anchor.json').read_bytes())
    assert len(rows)==3 and pins['cid']==rows[0]['cid']
    app=http.Application()
    release=asyncio.Event()
    feed=dict(closed=False,entries=rows,online=3,pending='1'*64)
    reads=[]
    async def home(r):
        return http.FileResponse(root/'index.html')
    async def current(r):
        await release.wait()
        return http.json_response(dict(room=room))
    async def session(r):
        assert r.match_info['key']==room
        return http.Response(body=data)
    async def timeline(r):
        assert r.match_info['key']==room
        now=int(time.time()*1000)
        return http.json_response(dict(dict(beat=now,until=now+300000),**feed))
    async def block(r):
        ref=r.match_info['cid']
        reads.append(ref)
        return http.FileResponse(folder/'blocks'/ref)
    app.router.add_get('/',home)
    app.router.add_get('/current',current)
    app.router.add_get('/session/{key}',session)
    app.router.add_get('/feed/{key}',timeline)
    app.router.add_get('/ipfs/{cid:bafkrei[a-z2-7]+}',block)
    app.router.add_static('/',root)
    runner,url=await serve(app)
    data=raw(dict(providers=[url],relays=[url],pins=pins,direct=False,ice=[],
                  expiry=int(time.time()*1000)+300000,launch='pq-only-valueless-v1',
                  rounds='standard-dual-pq-rounds-v2',source='e555d866a85fbebf918fcf0761ec62bbf0dba388'))
    room=sha(data)
    result=dict(engine=engine,history=rows[-1]['cid'],
                files={n:sha((root/n).read_bytes()) for n in
                       ['watch.js','index.html','stream.js','field.py','worker.js','strict.py','wallet.html','phone.js']})
    try:
        async with async_playwright() as p:
            browser=await launch(p,engine)
            result['version']=browser.version
            page=await browser.new_page(viewport=dict(width=390,height=844))
            page.on('pageerror',lambda e:print(e,file=sys.stderr))
            await page.goto(url+'/?en')
            assert await page.inner_text('#status')=='Checking the network…'
            assert await page.is_hidden('#join')
            release.set()
            await page.wait_for_function("el('height').textContent==='#3'||el('info').textContent===fail",timeout=90000)
            assert await page.is_visible('#join'),await page.inner_text('body')
            assert await page.is_visible('#pending')
            assert len(reads)==len(set(reads))==11
            result['coldReads']=len(reads)
            assert await page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            for override in (dict(online=2),dict(beat=0),dict(until=1),dict(online=None),dict(beat=None)):
                assert await page.evaluate('d=>!!availability({...lease,...d})',override)
            link=await page.locator('.row').first.get_attribute('href')
            assert link.endswith('/'+rows[-1]['cid']+'/'+rows[-1]['ids'][0])
            feed.update(online=2)
            await page.wait_for_function("el('join').hidden&&el('pending').hidden")
            assert await page.inner_text('#status')=='Finality paused'
            feed.update(online=3,pending=rows[-1]['ids'][0])
            await page.wait_for_function("!el('join').hidden")
            assert await page.is_hidden('#pending')
            assert len(reads)==11
            feed.update(entries=[dict(rows[0],ids=['0'*64]),*rows[1:]])
            await page.wait_for_function("el('info').textContent===fail")
            assert await page.is_hidden('#join') and await page.inner_text('#height')=='#3'
            feed.update(entries=rows[:2])
            await page.reload()
            await page.wait_for_function("el('info').textContent===fail")
            assert await page.is_hidden('#join')
            result['rollbackRefused']=True
            await page.context.close()
            feed.update(entries=rows)
            reads.clear()
            other=await browser.new_page(viewport=dict(width=320,height=700))
            await other.goto(link.replace('?en','?fr'))
            await other.wait_for_function("el('proof').hidden===false||el('info').textContent===fail",timeout=90000)
            assert 'Débit total · 16 TEST' in await other.inner_text('#proof')
            assert await other.is_hidden('#join')
            assert await other.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert len(reads)==11
            result.update(receiptReads=len(reads),link=rows[-1]['ids'][0],quorumPause=True,
                          conflictingIndexStopped=True,pendingCleared=True,frenchReceipt=True)
            await other.context.close()
            wallet=await browser.new_page(viewport=dict(width=375,height=800))
            await wallet.goto(url+'/wallet.html?en#'+room)
            await wallet.wait_for_selector('#choice')
            await wallet.click('#create')
            await wallet.wait_for_function("!busy && view?.height===3",timeout=90000)
            assert await wallet.text_content('#chainId')==pins['chain']
            assert await wallet.is_hidden('#fund')
            # UI round trip only. Use public terms from a certified transaction.
            # This fresh wallet is not the historical sponsor. It must not sign.
            grant=json.loads((folder/'run.json').read_bytes())['blocks'][7]
            def block_json(cid):
                return json.loads((folder/'blocks'/cid).read_bytes())
            seal=block_json(block_json(grant['cid'])['seals'][-1])
            tx=seal['native_block']['body']['transactions'][0]['body']
            assert tx['payload']['action']=='job_commission'
            terms=tx['payload']['input']
            await wallet.evaluate("el=>el.hidden=false",await wallet.query_selector('#jobs'))
            for key,value in terms.items():
                await wallet.fill('#term-'+key,str(value))
            assert await wallet.evaluate('readTerms()')==terms
            await wallet.evaluate("body=>{quote={body,tip:view.tip};renderReview()}",tx)
            assert 'Total debit '+str(terms['amount']+tx['payload']['fee'])+' TEST' in await wallet.inner_text('#review')
            await wallet.fill('#term-amount','1.5')
            assert await wallet.evaluate('quote===null && readTerms()===null')
            await wallet.click('#lang')
            assert await wallet.text_content('label[for="term-amount"]')=='Dépôt en TEST'
            await wallet.evaluate("document.getElementById('jobs').hidden=false")
            await wallet.select_option('#action','job_review')
            await wallet.select_option('#term-approve','no')
            assert await wallet.is_hidden('#signJob')
            assert await wallet.evaluate('document.documentElement.scrollWidth<=innerWidth')
            result.update(jobFormRoundTripOnly=True,jobAt=8)
            await wallet.context.close()
            feed.update(beat=None)
            invalid=await browser.new_page()
            await invalid.goto(url+'/wallet.html?en#'+room)
            await invalid.wait_for_function("msg==='closed'")
            assert await invalid.is_hidden('#choice')
            result['invalidLeaseBlocked']=True
            await invalid.context.close()
            await browser.close()
    finally:
        await runner.cleanup()
    return result


async def main(folder):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'kit'
        kit(root)
        for engine in ('chromium','webkit'):
            print(json.dumps(await check(folder,root,engine)),flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    asyncio.run(main(Path(sys.argv[1]).resolve()))
