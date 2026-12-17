"""One fresh TEST laboratory with a persistent local route and a replaceable static site."""
import argparse
import asyncio
from contextlib import AsyncExitStack
from hashlib import file_digest
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from room import Room, check, read, linked, transport
from visitors import Visitors
from browser import local, wait_for
from playwright.async_api import async_playwright


def preflight(root, fronts, web, app, chromium):
    for name in ('NODE_OPTIONS','NODE_PATH','PYTHONHOME','PYTHONPATH','MESH_TRACE'):
        os.environ.pop(name,None)
    check(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.geteuid()!=0,
          'Use python -I -B as a non-root user')
    check(not any(os.path.lexists(p) for p in ('/opt/join-test','/var/lib/join-room','/var/lib/join-test')),
          'Disposable guest only')
    check(all(p.is_absolute() and p.resolve()==p for p in (root,fronts,web,app,chromium)) and
          not any(root.is_relative_to(p) for p in (fronts,web,app,chromium.parent)),'Separate paths')
    transport.runtime()
    transport.readback(app)
    with chromium.open('rb') as binary:
        check(file_digest(binary,'sha256').hexdigest() ==
              '78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121','Chromium pin')
    record = linked.read(fronts/'FRONTS.json')
    check(linked.sha(record)==linked.FRONTS,'Wrong inputs')
    for name in ('anchor.py','front.py','web/port.py','web/field.py'):
        check(linked.sha((fronts/name).read_bytes())==json.loads(record)['files'][name],name)

def prepare(root, fronts, web, app, chromium):
    preflight(root, fronts, web, app, chromium)
    root.mkdir(mode=0o700)
    check(transport.derive(web,root/'build')==transport.STATIC,'Static wallet')
    for name in ('spool','spool/in','spool/out','private','verified','first','second'):
        (root/name).mkdir(mode=0o700)
    (root/'public').symlink_to(root/'spool/out')


async def browser(stack, chromium):
    driver = await stack.enter_async_context(async_playwright())
    b = await driver.chromium.launch(executable_path=chromium,args=['--disable-gpu','--no-proxy-server',
        '--disable-background-networking','--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
    stack.push_async_callback(b.close)
    return b


async def exercise(stack,root,worker,n,v):
    await v.claim()
    await v.exhausted()
    await v.backup(2)
    # Check fee-inclusive affordability on an actual grant before authorizing payment.
    p = v.wallets[0]
    await p.click('#pay')
    await p.fill('#to','bob')
    for amount, disabled in [('0',True),('92',True),('91',False)]:
        await p.fill('#amount',amount)
        check(await p.is_disabled('#send')==disabled,'Fee boundary')
    await p.fill('#amount','')
    print('Spend boundary 91 + 9, no extra submission',flush=True)
    pending = {}
    async def gap(p):
        await wait_for(root/'gap',worker)
        g = read(root/'gap')
        check(len(v.rows)==8 and read(n.out/'feed')['online']==2 and
              g['tx']==v.submits[-1][3]['id'] and g['tip']==read(root/'target.json')['tip'],
              'Movement below quorum')
        check(await p.text_content('#balance')=='—' and await p.is_visible('#pendingid')
              and 'En attente' in await p.text_content('#pendingid')
              and g['tx'] in await p.text_content('#pendingid')
              and await p.is_disabled('#pay') and await v.turn(p)==503, 'Unsafe pending state')
        print('Quorum absent, pending ID visible, intake closed',flush=True)
        pending.update(tx=g['tx'],historical_ms=await v.history(v.rows[1]))
        check(len(v.rows)==8,'Early settlement')
        (root/'recover').touch()
        async with asyncio.timeout(100):
            while len(v.rows)<9:
                check(worker.poll() is None,'Worker failed')
                await asyncio.sleep(.1)
        if await p.is_visible('#resume'):
            await p.click('#resume')

    amounts = [100]*3
    for h,i in ((5,0),(6,1),(7,2),(8,0),(9,1)):
        amounts[i] -= h+9
        await v.pay(v.wallets[i],h,h,amounts[i],gap if h==9 else None)
        if h>=7:
            await v.wallets[i].context.close()
    check(v.rows[8]['ids']==[pending['tx']],'Replaced pending ID')
    await v.close_wallets()
    await n.failover(stack,9)
    (root/'replace').touch()
    await n.sync(10)
    # Stop the only remaining writer route. The other static copy must use Helia.
    await n.relay.stop()
    receipt_ms = await v.history(v.rows[6],only_mirror=True)
    await n.relay.start()
    print('Verified earlier payment from Helia alone',receipt_ms,flush=True)
    p = await v.restore(amounts[2])
    check(await p.evaluate('view.height===10&&view.nonce===1'),'Wrong restored height')
    amounts[2] -= 20
    await v.pay(p,11,11,amounts[2])
    check(amounts==[69,67,64] and len(v.repeats)==len(set(v.repeats))==9,'Wallet reconciliation')
    (root/'spool/PAUSE').touch()
    await p.click('#refresh')
    await p.wait_for_function("()=>document.querySelector('#balance').textContent==='—' && document.querySelector('#pay').disabled")
    check(await v.turn(p)==503,'Pause failed')
    await p.context.close()
    (root/'stop').touch()
    check(await asyncio.to_thread(worker.wait,120)==0,'Stop seats')
    await n.historical(11)
    totals = [await v.history(v.rows[i],only_mirror=True) for i in (1,6,10)]
    return dict(browser=v.browser.version,static=transport.STATIC,grants=3,denied_grants=1,
                turn_spread_ms=v.spread,known_repeats=len(v.repeats),historical_balances=amounts,
                below_quorum=pending,old_receipt_ms=receipt_ms,spend_ready_ms=v.ready_ms,
                cold_helia_ms=totals,versions=n.versions,proof_reads=n.mirror.reads,
                target=read(root/'target.json'),public=False,field_verified=False)


async def run(root,fronts,web,app,chromium):
    prepare(root,fronts,web,app,chromium)
    worker = subprocess.Popen([sys.executable,'-I','-B',HERE.parent/'quorum/challenge/seats.py',root,fronts,app])
    try:
        await wait_for(root/'spool/out/feed',worker)
        room,_ = local.setup(root,fronts)
        n = Room(root,fronts,web,app,room,11)
        async with AsyncExitStack() as stack:
            await n.begin(stack)
            await transport.check_routes(root,room)
            print('Gateway, relay, observer, Helia and static origins ready',flush=True)
            result = await exercise(stack,root,worker,n,Visitors(n,await browser(stack,chromium)))
    finally:
        (root/'stop').touch(exist_ok=True)
        check(await asyncio.to_thread(worker.wait,120)==0,'Native worker stopped abnormally')
    (root/'observations.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',result)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fresh-lab',required=True,action='store_true')
    for name in ('root','fronts','web','app','chromium'):
        parser.add_argument(name,type=Path)
    asyncio.run(run(**{k:v for k,v in vars(parser.parse_args()).items() if k!='fresh_lab'}))
