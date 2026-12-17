"""Private HTTPS rehearsal only. No existing wallet, durable network or public listeners."""
import asyncio
from contextlib import AsyncExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import time
from aiohttp import web
from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
LIVE = HERE.parents[3]
CONT = LIVE/'continuous'
MESH = CONT/'mesh'
sys.path[:0] = list(map(str, [MESH/'passage/adapter', MESH/'passage/trial', CONT/'overlap', CONT, LIVE]))
import linked_front
import gateway
import relay
import local

CLIENT = 'd9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348'


def check(test, label):
    if not test:
        raise ValueError(label)


def read(p):
    return json.loads(p.read_bytes())


async def wait_for(path, process, duration=120):
    async with asyncio.timeout(duration):
        while not path.exists():
            check(process.poll() is None, 'Native worker stopped')
            await asyncio.sleep(.1)


async def listen(stack, app, port, tls):
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    stack.push_async_callback(runner.cleanup)
    site = web.TCPSite(runner, '127.0.0.1', port, ssl_context=tls)
    await site.start()
    return site


async def run(root, fronts, webroot, app, chromium):
    linked_front.verify_client(webroot, CLIENT)
    manifest = (fronts/'FRONTS.json').read_bytes()
    check(sha256(manifest).hexdigest() == linked_front.FRONTS, 'Front inventory')
    for name in ('anchor.py', 'front.py', 'web/port.py', 'web/field.py'):
        check(sha256((fronts/name).read_bytes()).hexdigest() == json.loads(manifest)['files'][name], name)
    root.mkdir(mode=0o700)
    for name in ('spool', 'spool/in', 'spool/out', 'private', 'verified', 'first', 'second'):
        (root/name).mkdir(mode=0o700)
    out = root/'spool/out'
    (root/'public').symlink_to(out)
    worker = subprocess.Popen([sys.executable,'-I','-B', HERE/'seats.py', root, fronts, app])
    try:
        await wait_for(out/'feed', worker)
        room, pin = local.setup(root, fronts)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(root/'server.pem', root/'server.key')
        service = gateway.gateway(webroot, root/'spool', relay.ORIGIN, expected_room=room)
        relay.install(service, root/'spool', room, {})

        @web.middleware
        async def routes(request, handler):
            if request.method == 'GET' and request.path in ('/trust.json','/routes.json'):
                return web.Response(body=(root/request.path[1:]).read_bytes(), content_type='application/json')
            return await handler(request)

        service.middlewares.insert(1, routes)
        async with AsyncExitStack() as stack:
            await listen(stack, service, 8765, tls)
            sites = []
            for port, name in [(8871,'first'), (8872,'second')]:
                front = linked_front.application(fronts, port, room, root/'server.pem', webroot, CLIENT,
                    out, root/name, sha256((out/'pins').read_bytes()).hexdigest(), 8<<20)
                sites.append(await listen(stack, front, port, tls))
            driver = await stack.enter_async_context(async_playwright())
            browser = await driver.chromium.launch(executable_path=chromium, args=[
                '--disable-gpu','--no-proxy-server','--disable-background-networking',
                '--disk-cache-size=1048576','--js-flags=--optimize-for-size --no-wasm-tier-up'])
            stack.push_async_callback(browser.close)
            print('Chromium', browser.version, flush=True)
            await exercise(root, browser, worker, room, pin, sites)
    finally:
        (root/'stop').touch()
        check(await asyncio.to_thread(worker.wait, 120) == 0, 'Native worker failed')


async def exercise(root, browser, worker, room, pin, sites):
    out = root/'spool/out'
    rows = lambda: read(out/'feed')['entries']
    offers, turns, retries, arrivals = [], [], [], []
    def observe(i, req):
        if req.method != 'POST':
            return
        if '/turn/' in req.url and 'x-test-turn' not in req.headers:
            turns.append((i, time.monotonic_ns()))
        if '/submit/' in req.url:
            arrivals.append(time.monotonic_ns())
            offers.append((i, req.post_data_json))
    async def page(i, *, phone=False):
        p = await browser.new_page(service_workers='block', viewport=dict(width=390 if phone or i==1 else 1120,height=850))
        p.set_default_timeout(85000)
        p.on('pageerror', lambda e:print('page error',str(e)[:150],flush=True))
        p.on('request', lambda r:observe(i,r))
        p.on('response', lambda r:print('HTTP',r.status,r.url.split('/')[3][:20],flush=True)
             if r.status>=400 and r.status!=429 else None)
        return p
    def url(i):
        return 'https://localhost:'+str(8871+i%2)+('/?fr' if i%2 else '/?en')+'&net='+pin
    async def open_wallet(i):
        p = await page(i)
        await p.goto(url(i))
        await p.wait_for_selector('#join[href]')
        await p.click('#join')
        await p.click('#create')
        await p.wait_for_selector('#get:enabled')
        print('wallet ready',i,flush=True)
        return p
    async def settled(p, balance):
        await p.wait_for_function("""n=>document.querySelector('#balance').textContent===String(n)&&
             !document.querySelector('#pay').disabled&&!document.querySelector('#verify').disabled""",
             arg=balance,timeout=125000)
    async def retry(p, rec):
        ack=await p.evaluate("""async ([body,room])=>{
          const turn=await fetch('/turn/'+room,{method:'POST'})
          if(!turn.ok)return turn.status
          const r=await fetch('/submit/'+room,{method:'POST',headers:{'Content-Type':'application/json',
            'X-TEST-Turn':(await turn.json()).turn},body:JSON.stringify(body)})
          return r.ok?await r.json():r.status
        }""",[rec,room])
        check(ack=={'known':rec['id']}, 'Retry not reconciled')
        retries.append(rec['id'])
    wallets = [await open_wallet(i) for i in range(3)]
    check(len({await p.text_content('#account') for p in wallets})==3, 'Repeated wallet')
    await asyncio.gather(*(p.click('#get') for p in wallets))
    await asyncio.gather(*(settled(p,100) for p in wallets))
    claims = offers.copy()
    check(len(rows())==4 and len(claims)==3 and len({r['id'] for _,r in claims})==3 and
          {i for i,_ in claims}=={0,1,2}, 'Grant overlap')
    first = [next(t for j,t in turns if i==j) for i in range(3)]
    check(max(first) < min(arrivals), 'All turns must precede the first submission')
    spread = round((max(first)-min(first))/1e6,3)
    print('grants certified, turn spread ms',spread,flush=True)
    for i, rec in claims:
        await retry(wallets[i], rec)
    keeper = wallets[2]
    address = await keeper.text_content('#account')
    password = secrets.token_urlsafe(32)
    await keeper.locator('#recovery summary').click()
    await keeper.fill('#savePass',password)
    async with keeper.expect_download() as download:
        await keeper.click('#backup')
    backup = await download.value
    encrypted = (await backup.path()).read_bytes()
    await backup.delete()
    balances = [100]*3
    for h, i in ((5,0),(6,1),(7,2),(8,0),(9,1),(11,2)):
        if h == 11:
            # Remove the first HTTPS listener before the handoff and both cold opens.
            for w in wallets:
                await w.context.close()
            await sites[0].stop()
            (root/'replace').touch()
            async with asyncio.timeout(100):
                while len(rows()) < 10:
                    check(worker.poll() is None, 'Seat replacement failed')
                    await asyncio.sleep(.1)
            grant = rows()[1]
            old = await page(1)
            start = time.monotonic()
            await old.goto(url(1)+'#receipt/'+room+'/'+grant['cid']+'/'+grant['ids'][0])
            await old.wait_for_function("()=>document.querySelector('#status').textContent==='Historique vérifié'")
            receipt_ms = round((time.monotonic()-start)*1000)
            check(await old.text_content('#height')=='#2' and grant['ids'][0] in await old.text_content('#proof')
                  and not await old.get_attribute('#join','href'), 'Historical verification')
            await old.context.close()
            print('cold receipt ms',receipt_ms,flush=True)
            restored = wallets[2] = await page(2, phone=True)
            start = time.monotonic()
            await restored.goto(url(1))
            await restored.wait_for_selector('#join[href]')
            await restored.click('#join')
            await restored.click('#restore')
            await restored.set_input_files('#file',dict(name='backup.json', mimeType='application/json', buffer=encrypted))
            await restored.fill('#pass',password)
            imported = time.monotonic()
            await restored.click('#importNow')
            await settled(restored, balances[2])
            now = time.monotonic()
            ready_ms, import_ms = round((now-start)*1000), round((now-imported)*1000)
            check(await restored.evaluate('view.height===10&&view.nonce===1') and len(offers)==16 and
                  await restored.text_content('#account')==address,
                  'Cold restore or duplicate submit')
            print('spend ready ms',ready_ms,'from import',import_ms,flush=True)
        p = wallets[i]
        await p.click('#pay')
        await p.fill('#to','bob')
        await p.fill('#amount',str(h))
        count = len(offers)
        await p.click('#send')
        if h==9:
            await wait_for(root/'gap', worker)
            gap = read(root/'gap')
            check(len(rows())==8 and read(out/'feed')['online']==2 and
                  gap['tx']==offers[-1][1]['id'] and gap['tip']==read(root/'target.json')['tip'],
                  'Movement below quorum')
            print('gap UI',await p.text_content('#status'),await p.text_content('#pendingid'),flush=True)
            check(await p.text_content('#balance') == '—' and await p.is_visible('#pendingid') and
                  'En attente' in await p.text_content('#pendingid') and
                  gap['tx'] in await p.text_content('#pendingid') and await p.is_disabled('#pay'),
                  'Missing Pending or open payments')
            status = await p.evaluate("async r=>(await fetch('/turn/'+r,{method:'POST'})).status",room)
            check(status==503, 'Intake accepted without quorum')
            (root/'recover').touch()
            async with asyncio.timeout(100):
                while len(rows())<9:
                    check(worker.poll() is None, 'Recovery stopped')
                    await asyncio.sleep(.15)
            if await p.is_visible('#resume'):
                await p.click('#resume')
        balances[i] -= h+9
        await settled(p, balances[i])
        check(len(offers)==count+1 and offers[-1][0]==i, 'Unexpected submission count')
        rec = offers[-1][1]
        check(len(rows())==h and rows()[-1]['ids']==[rec['id']], 'Wrong certified intent')
        await p.click('#verify')
        await p.wait_for_selector('#proof #link')
        check(rec['id'] in await p.text_content('#ref'), 'Receipt identity')
        await retry(p, rec)
        check(len(rows())==h and not (root/'spool/in/offer').exists(), 'Unexpected retry effect')
        print('wallet verified', h, i, balances[i], flush=True)
    check(len(set(retries))==9 and len(offers)==18 and balances==[69,67,64],
          'Expected one repeat per request')
    result = dict(browser=browser.version, browser_manifest_sha256=CLIENT, field=False,
                  grants=3, turns_before_first_submit=True, first_turn_spread_ms=spread,
                  original_requests=len(retries), known_repeats=len(set(retries)), balances=balances,
                  below_quorum=dict(height=8, online=2, intake_status=status, pending_id=gap['tx']),
                  first_front_stopped=True, historical_receipt_ms=receipt_ms,
                  spend_ready_ms=ready_ms, from_import_ms=import_ms, target=read(root/'target.json'))
    (root/'observations.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',balances,flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    asyncio.run(run(*(Path(x).absolute() for x in sys.argv[1:])))
