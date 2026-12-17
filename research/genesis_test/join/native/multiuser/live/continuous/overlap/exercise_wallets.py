"""Fresh disposable wallets. Log only status, public TEST transaction IDs and receipts."""
import asyncio, json, sys
from playwright.async_api import async_playwright

BASE='https://localhost:8765'

async def main(chrome,mode):
    async with async_playwright() as driver:
        b=await driver.chromium.launch(executable_path=chrome,args=['--disable-gpu','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
        try:
            await trial(b,mode)
        finally:
            await b.close()

async def trial(browser,mode):
    submitted={}
    results=[]
    async def visit(i):
        p=await browser.new_page()
        p.set_default_timeout(150000)
        def observe(r):
            if '/submit/' in r.url:
                rec=r.request.post_data_json
                k=i,rec['key']
                assert submitted.setdefault(k,rec)==rec
                results.append((i,rec['key'],r.status,rec['id']))
                print('POST',*results[-1])
        p.on('response',observe)
        await p.goto(BASE+('/?fr' if i%2 else '/?en'))
        await p.wait_for_selector('#join[href]')
        if i<0:return p
        await p.click('#join')
        await p.click('#create')
        await p.wait_for_selector('#get:enabled')
        print('READY',i)
        return p
    wallets=[await visit(i) for i in range(2 if mode=='baseline' else 3)]
    assert len({await p.text_content('#account') for p in wallets})==len(wallets)
    await asyncio.gather(*(p.click('#get') for p in wallets))
    if mode=='baseline':
        await asyncio.sleep(32)
        print('BALANCES',[await p.text_content('#balance') for p in wallets])
        print('STATUS',[await p.text_content('#status') for p in wallets])
        return
    await candidate(wallets,visit,submitted,results)

async def candidate(wallets,visit,submitted,results):
    async def settled(p,n):
        await p.wait_for_function("n=>document.querySelector('#balance').textContent===String(n)&&!document.querySelector('#verify').disabled",arg=n,timeout=240000)
    await asyncio.gather(*(settled(p,100) for p in wallets))
    print('ALL-GRANTS',len(wallets))
    room=wallets[0].url.split('#')[1]
    print('ROOM',room)
    async def rows():
        f=await wallets[0].evaluate("async room=>(await fetch('/feed/'+room)).json()",room)
        assert f['online']==3 and not f['closed']
        return f['entries']
    first=await rows()
    assert len(first)==4
    print('CHAIN',first[0]['chain'])
    async def prepare(i,p):
        await p.click('#pay')
        await p.fill('#to','bob')
        await p.fill('#amount',str(5+i))
        cost=await p.inner_text('#cost')
        assert ' 9 TEST' in cost and 'Total '+str(14+i)+' TEST' in cost
        print('QUOTE',i,cost)
    await asyncio.gather(*(prepare(i,p) for i,p in enumerate(wallets)))
    viewer=await visit(-1)
    assert await viewer.text_content('#height')=='#4'
    starts=await viewer.evaluate('performance.timeOrigin')
    await viewer.context.set_offline(True)
    await asyncio.gather(*(p.click('#send') for p in wallets))
    await asyncio.gather(*(settled(p,86-i) for i,p in enumerate(wallets)))
    final=await rows()
    assert final[:4]==first and len(final)==7 and len(results)==6
    print('ALL-PAYMENTS',len(wallets))
    assert await viewer.text_content('#height')=='#4'
    reads=[]
    viewer.on('response',lambda r:reads.append(r.status) if '/ipfs/' in r.url else None)
    await viewer.context.set_offline(False)
    await viewer.wait_for_function("document.querySelector('#height').textContent==='#7' && document.querySelector('#join').hasAttribute('href')")
    assert await viewer.evaluate('performance.timeOrigin')==starts
    print('CATCH-UP',4,7,'no-reload','proof HTTP',reads)
    assert reads==[200]*11,reads
    await viewer.close()
    for i,p in enumerate(wallets):
        await p.click('#verify')
        await p.wait_for_selector('#proof #link')
        receipt=await p.text_content('#ref')
        assert receipt.split()[0]==submitted[i,'intent']['id']
        for kind in ('request','intent'):
            rec=submitted[i,kind]
            ids='requests' if kind=='request' else 'ids'
            entry,=[e for e in final if rec['id'] in e[ids]]
            assert (kind=='request')==(entry['height']<=4)
            if kind=='intent':
                assert any(e['cid'] in receipt for e in final if e['height']>=entry['height'])
            ack=await p.evaluate("""async ([rec,room])=>{
              const grant=await fetch('/turn/'+room,{method:'POST'})
              if(!grant.ok)throw Error('No turn')
              const token=(await grant.json()).turn
              const r=await fetch('/submit/'+room,{method:'POST',headers:{'Content-Type':'application/json','X-TEST-Turn':token},body:JSON.stringify(rec)})
              return r.ok?await r.json():r.status
            }""",[rec,room])
            assert ack=={'known':rec['id']},ack
            print('ONCE',i,kind,entry['height'],rec['id'],entry['ids'][0],entry['cid'])
        print('VERIFIED',i,await p.text_content('#balance'),await p.inner_text('#cert'))
    assert await rows()==final
    print('OVERLAP-PASS')

if __name__=='__main__':asyncio.run(main(*sys.argv[1:]))
