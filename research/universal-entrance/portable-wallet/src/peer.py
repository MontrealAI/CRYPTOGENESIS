"""Second lab. Two first-time recipients, two payments via the surviving relay."""
from pathlib import Path
import asyncio,sys,json,os,hashlib
from contextlib import AsyncExitStack
sys.path.insert(0,str(Path(__file__).resolve().parent))
from portable_lab import c,root,fronts,web,app,chromium,PortableVisitors
from visitors import balance,COPY
from browser import local,wait_for
async def settled(p,expected,v):
    # Only use the participant Resume control. Do not generate a second intent.
    for attempt in range(3):
        try:
            await p.wait_for_function("n=>document.querySelector('#balance').textContent===String(n)&&!busy",arg=expected,timeout=52000)
            await balance(p,expected)
            return
        except Exception:
            status=await p.evaluate("()=>({height:view?.height,busy,pending:!!pending,sent:!!pending?.sent,queued:!!pending?.queued,msg})")
            print('Reconcile',status,flush=True)
            if status['busy']:continue
            if status['pending']:
                await p.click('#resume')
            else:
                await p.click('#refresh')
    raise ValueError('Balance did not reconcile')

async def exact_receipt(page,tx):
    await page.click('#verify')
    await page.wait_for_function("""id=>!busy && msg==='checked' &&
      document.querySelector('#ref').textContent.split(' ')[0]===id &&
      document.querySelector('#proof #link').getClientRects().length>0""",arg=tx,timeout=120000)
    assert '3 ' in await page.text_content('#cert')

async def payment(n,v,a,b,amount,after_a,after_b,height):
    # Both wallets must agree on the native receipt. Do not repeat uncertain writes.
    await a.click('#refresh')
    await a.wait_for_function('h=>view?.height===h&&!busy',arg=height-1)
    address=await b.text_content('#account')
    await a.click('#pay',timeout=35000)
    await a.fill('#to',address)
    await a.fill('#amount',str(amount))
    assert address==await b.evaluate('view.address')
    print('Sending',height,amount,flush=True)
    await a.click('#send')
    await a.wait_for_function('!busy||!!pending',timeout=30000)
    print('Send state',await a.evaluate("()=>({height:view.height,busy,pending:!!pending,sent:!!pending?.sent,msg})"),flush=True)
    await settled(a,after_a,v)
    await n.sync(height)
    tx=v.rows[-1]['ids'][0]
    print('Sender settled',height,flush=True)
    await exact_receipt(a,tx)
    print('Sender verified',height,flush=True)
    await b.click('#refresh')
    await settled(b,after_b,v)
    await exact_receipt(b,tx)
    assert v.submits[-1][2]==8872 and v.submits[-1][3]['id']==tx
    print('Verified on both sides',height,tx,flush=True)
    return dict(height=height,tx=tx,amount=amount,fee=9,sender_after=after_a,recipient_after=after_b,port=8872)

async def exercise(stack,worker,n,v):
    first=await v.wallet(0)
    await first.click('#get')
    await settled(first,100,v)
    await n.sync(2)
    print('First grant',flush=True)
    await n.site.stop()
    await n.direct.stop()
    (root/'Portable.html').unlink()
    # The original application is unavailable. The sender remains open.
    v.site=COPY
    second=await v.wallet(1)
    second.on('crash',lambda _:print('Second browser crashed',flush=True))
    await first.context.close()
    v.first=second
    third=await v.wallet(1)
    third.on('crash',lambda _:print('Third browser crashed',flush=True))
    wallets=[second,third]
    assert len({await p.text_content('#account') for p in wallets})==2
    # Bring each view to the current certified prefix before requesting a turn.
    for i,p in enumerate(wallets):
        await p.click('#refresh')
        await p.wait_for_function('h=>view?.height===h&&!busy',arg=i+2,timeout=90000)
        await p.click('#get',timeout=35000)
        await settled(p,100,v)
        await n.sync(i+3)
    assert [row[2] for row in v.submits]==[8871,8872,8872]
    print('Two relay grants',flush=True)
    sent=await payment(n,v,second,third,7,84,107,5)
    onward=await payment(n,v,third,second,11,87,95,6)
    assert len(v.submits)==5
    for p in [second,third]:
        await p.context.close()
    return dict(browser=v.browser.version,first=sent,onward=onward,grants=3,
        participant_balances=[100,95,87],site_stopped=True,direct_stopped=True,field_verified=False,
        public=False,tip=json.loads((root/'target.json').read_bytes())['tip'])

async def main():
    c.prepare(root,fronts,web,app,chromium)
    worker=c.subprocess.Popen([sys.executable,'-I','-B',c.HERE.parent/'quorum/challenge/seats.py',root,fronts,app])
    try:
        await wait_for(root/'spool/out/feed',worker)
        room,_=local.setup(root,fronts)
        n=c.Room(root,fronts,web,app,room,6)
        async with AsyncExitStack() as stack:
            await n.begin(stack)
            await c.transport.check_routes(root,room)
            result=await exercise(stack,worker,n,PortableVisitors(n,await c.browser(stack,chromium)))
    finally:
        (root/'stop').touch(exist_ok=True)
        assert await asyncio.to_thread(worker.wait,120)==0
    (root/'peer.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Peer trial PASS')
if __name__=='__main__':
    asyncio.run(main())
