"""One exact TEST envelope crosses zero active seats and a new local browser origin."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import secrets
import sys

from playwright.async_api import async_playwright

# Reuse the pinned integration1 gap harness for real browser actions and edge forwarding.
spec = importlib.util.spec_from_file_location('installed_gap', Path(sys.argv[2])/'gap.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
href = {8871:'https://localhost:8871/?fr&net=',8872:'https://localhost:8872/?en&net='}
pin = os.environ['NET_PIN']


async def fresh(browser,port):
    page = await browser.new_page(service_workers='block')
    page.set_default_timeout(150000)
    await page.goto(href[port]+pin)
    await page.wait_for_selector('#join[href]')
    await page.click('#join')
    await page.wait_for_selector('#create:enabled')
    return page


async def verified(page,tx,lang):
    await page.click('#verify')
    await page.wait_for_selector('#proof #link')
    assert (await page.text_content('#ref')).split()[0] == tx
    assert await page.text_content('#outcome') == ('✓ Reçu vérifié' if lang=='fr' else '✓ Receipt verified')
    print('VERIFIED',lang,tx,await page.text_content('#cert'),flush=True)


async def check_offline(browser,room,first,port,record):
    page=await browser.new_page(service_workers='block')
    page.set_default_timeout(120000)
    posts=[]
    page.on('request',lambda req: posts.append(req.url) if req.method=='POST' else None)
    tx,=record['ids']
    await page.goto(href[port]+pin+'#receipt/'+room+'/'+record['cid']+'/'+tx)
    label='Historique vérifié' if port==8871 else 'Verified history'
    await page.wait_for_function("s=>document.querySelector('#status').textContent===s",arg=label)
    assert await page.text_content('#height')=='#'+str(record['height'])
    assert tx in await page.text_content('#proof') and not posts
    f=await base.feed(page,room)
    assert f['closed'] and f['online']==0 and f['entries']==first
    code=await page.evaluate("async r=>(await fetch('/turn/'+r,{method:'POST'})).status",room)
    assert code==503 and len(posts)==1
    print('NO-QUORUM',port,'seats=0 intake=503',label,record['height'],tx,flush=True)
    await page.close()


async def trial(browser):
    assert len(base.BEFORE)==7 and not base.pending.exists() and not base.delivery.exists()
    p=await fresh(browser,8871)
    room=p.url.split('#')[1]
    await p.click('#create')
    await p.wait_for_selector('#get:enabled')
    address=await p.text_content('#account')
    claim=await base.submit(p,'#get')
    await base.deliver(claim)
    await base.balance(p,100)
    old=await base.pay(p,7)
    await base.deliver(old)
    await base.balance(p,84)
    first=(await base.feed(p,room))['entries']
    assert first[:-2]==base.BEFORE and first[-2]['requests']==[claim] and first[-1]['ids']==[old]
    print('NEW-FR',claim,old,'height=9 balance=84',flush=True)
    await verified(p,old,'fr')
    tx=await base.pay(p,5)
    assert tx!=old and base.pending.exists() and not base.delivery.exists()
    held=base.pending.read_bytes()
    assert json.loads(held)['id']==tx
    print('HELD-AT-EDGE',tx,'height=9',flush=True)
    (base.edge/'pause').touch()
    await base.wait_for((base.edge/'offline').exists)
    f=await base.feed(p,room)
    assert f['closed'] and f['online']==0 and f['entries']==first
    await p.wait_for_function("document.querySelector('#balance').textContent==='—' && document.querySelector('#pay').disabled")
    assert tx in await p.text_content('#pendingid')
    print('PAUSED-BALANCE-HIDDEN',tx,flush=True)
    await check_offline(browser,room,first,8871,first[-1])
    await check_offline(browser,room,first,8872,first[1])
    assert base.pending.read_bytes()==held and not base.delivery.exists()
    (base.edge/'restore').touch()
    await base.wait_for((base.edge/'ready').exists)
    f=await base.feed(p,room)
    assert not f['closed'] and f['online']==3 and f['entries']==first
    assert base.pending.read_bytes()==held and not base.delivery.exists()
    await base.deliver(tx)
    await p.wait_for_function("!document.querySelector('#refresh').disabled")
    if await p.text_content('#balance')!='70':
        await p.click('#refresh')
    await base.balance(p,70)
    await verified(p,tx,'fr')
    final=(await base.feed(p,room))['entries']
    assert final[:-1]==first and final[-1]['ids']==[tx] and sum(tx in e['ids'] for e in final)==1
    print('ONCE',tx,final[-1]['cid'],'height=10 balance=70',flush=True)
    # Obtain the wallet's encrypted export through its UI. No material goes into the trace.
    phrase=secrets.token_urlsafe(32)
    await p.click('#recovery summary')
    await p.fill('#savePass',phrase)
    async with p.expect_download() as event:
        await p.click('#backup')
    download=await event.value
    encrypted=(await download.path()).read_bytes()
    await download.delete()
    assert set(json.loads(encrypted))=={'version','salt','iv','box'}
    await p.context.close()
    dest=await fresh(browser,8872)
    assert dest.url.split('#')[1]==room
    await dest.click('#restore')
    await dest.set_input_files('#file',{'name':'backup.json','mimeType':'application/json','buffer':encrypted})
    await dest.fill('#pass',phrase)
    del phrase,encrypted
    await dest.click('#importNow')
    await base.balance(dest,70)
    assert await dest.text_content('#account')==address
    assert (await base.feed(dest,room))['entries']==final
    await verified(dest,tx,'en')
    # Deliberate same-ID replay across fronts only after verification. No new intent.
    known=await dest.evaluate("""async ([rec,room])=>{
       const ticket=await fetch('/turn/'+room,{method:'POST'})
       if(!ticket.ok)throw Error('Unavailable')
       const token=(await ticket.json()).turn
       const r=await fetch('/submit/'+room,{method:'POST',headers:{'Content-Type':'application/json','X-TEST-Turn':token},body:JSON.stringify(rec)})
       return r.ok ? await r.json() : r.status
    }""",[json.loads(held),room])
    assert known=={'known':tx} and not base.pending.exists() and not base.delivery.exists()
    print('RESTORED-EN',tx,'same account and height=10, balance=70, duplicate known',flush=True)
    latest=await base.pay(dest,3)
    await base.deliver(latest)
    await base.balance(dest,58)
    await verified(dest,latest,'en')
    rows=(await base.feed(dest,room))['entries']
    assert rows[:-1]==final and rows[-1]['ids']==[latest] and sum(tx in e['ids'] for e in rows)==1
    print('CONTINUED',latest,rows[-1]['cid'],'height=11 balance=58',flush=True)
    await dest.context.close()


async def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    async with async_playwright() as driver:
        b=await driver.chromium.launch(executable_path=sys.argv[1],
            args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            await trial(b)
        finally:
            await b.close()


if __name__=='__main__':
    asyncio.run(main())
