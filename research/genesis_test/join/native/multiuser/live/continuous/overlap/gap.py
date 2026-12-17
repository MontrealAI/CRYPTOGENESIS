"""Hold one signed transfer on the relay side of the TEST mailbox, then drop all seats."""
import asyncio, json, os, sys
from pathlib import Path
from playwright.async_api import async_playwright

BASE='https://localhost:8765'
X=Path(os.environ['JOIN_SPOOL'])
edge=X.parent/'edge'
pending=edge/'in/offer'
delivery=X/'in/offer'

async def wait_for(test, seconds=240):
    async with asyncio.timeout(seconds):
        while not test():
            await asyncio.sleep(.25)

async def feed(page,room):
    return await page.evaluate("async room=>(await fetch('/feed/'+room)).json()",room)

async def deliver(tx):
    # Test forwarder. Copy no wallet data or signing state. No blind retry after failure.
    await wait_for(pending.exists)
    data=pending.read_bytes()
    assert json.loads(data)['id']==tx and not delivery.exists()
    os.link(pending,delivery)
    await wait_for(lambda:not delivery.exists())
    response=json.loads((X/'out/response').read_bytes())
    assert response['id']==tx and response['status']=='verified' and pending.read_bytes()==data
    pending.unlink()

async def submit(page,button):
    async with page.expect_response(lambda r:'/submit/' in r.url) as event:
        await page.click(button)
    r=await event.value
    assert r.status==200
    tx=(await r.json())['queued']
    await page.wait_for_function("id=>document.querySelector('#pendingid').textContent.includes(id)",arg=tx)
    return tx

async def pay(p,n):
    await p.click('#pay')
    await p.fill('#to','bob')
    await p.fill('#amount',str(n))
    return await submit(p,'#send')

async def balance(p,n):
    await p.wait_for_function("n=>document.querySelector('#balance').textContent===String(n)&&!document.querySelector('#verify').disabled",arg=n)

async def trial(browser):
    p=await browser.new_page()
    p.set_default_timeout(180000)
    await p.goto(BASE+'/?en')
    await p.wait_for_selector('#join[href]')
    await p.click('#join')
    room=p.url.split('#')[1]
    await p.click('#create')
    await deliver(await submit(p,'#get'))
    await balance(p,100)
    old=await pay(p,7)
    await deliver(old)
    await balance(p,84)
    first=(await feed(p,room))['entries']
    assert len(first)==3 and first[-1]['ids']==[old]
    root=first[-1]['cid']
    print('ROOM',room,'CHAIN',first[0]['chain'])
    print('OLD',old,root)
    tx=await pay(p,5)
    assert tx!=old and pending.exists() and not delivery.exists()
    print('WALLET-PENDING',tx)
    (edge/'pause').touch()
    await wait_for((edge/'offline').exists)
    f=await feed(p,room)
    assert f['closed'] and f['online']==0 and f['entries']==first
    status=await p.evaluate("async room=>(await fetch('/turn/'+room,{method:'POST'})).status",room)
    assert status==503,status
    print('NO-QUORUM seats=0 intake=503')
    reader=await browser.new_page()
    reader.set_default_timeout(120000)
    await reader.goto(BASE+'/?fr#receipt/'+room+'/'+root+'/'+old)
    await reader.wait_for_function("document.querySelector('#status').textContent==='Historique vérifié'")
    assert await reader.text_content('#height')=='#3'
    assert old in await reader.text_content('#proof')
    print('COLD-RECEIPT',old,root)
    await reader.close()
    (edge/'restore').touch()
    await wait_for((edge/'ready').exists)
    f=await feed(p,room)
    assert not f['closed'] and f['online']==3 and f['entries']==first
    await deliver(tx)
    await p.wait_for_function("!document.querySelector('#refresh').disabled")
    if await p.text_content('#balance')!='70':await p.click('#refresh')
    await balance(p,70)
    await p.click('#verify')
    await p.wait_for_selector('#link')
    assert (await p.text_content('#ref')).split()[0]==tx
    final=(await feed(p,room))['entries']
    assert final[:-1]==first and final[-1]['ids']==[tx] and sum(tx in e['ids'] for e in final)==1
    print('FINALIZED',tx,final[-1]['cid'],'count=1 height=4 balance=70')
    print('GAP-PASS')

async def main():
    assert __debug__
    async with async_playwright() as driver:
        b=await driver.chromium.launch(executable_path=sys.argv[1],args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:await trial(b)
        finally:await b.close()
if __name__=='__main__':asyncio.run(main())
