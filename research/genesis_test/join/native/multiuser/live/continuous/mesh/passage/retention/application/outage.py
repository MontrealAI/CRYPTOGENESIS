"""Run the existing disposable loopback trial with a cold, verified secondary site."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys
from aiohttp import web

HERE = Path(__file__).resolve().parent
ACCESS = HERE.parents[3]/'commission/node_access'
sys.path.insert(0,str(ACCESS))
import trial
import exercise_access as exercise_module

if not sys.flags.isolated or not sys.dont_write_bytecode or not __debug__ or sys.argv[-1]!='--disposable-test-only':
    raise ValueError('Use python -I -B and explicitly select disposable TEST')
os.umask(0o077)
run, fronts, client, reader, chrome, replica = map(Path,sys.argv[1:-1])
original = trial.static
site_data = {}

def delivery(root, port):
    if port != 8875:
        return original(root,port)
    inventory = (root/'build/STATIC.json').read_bytes()
    assert hashlib.sha256(inventory).hexdigest()==trial.STATIC
    data = site_data
    for name, digest in json.loads(inventory)['files'].items():
        payload = (replica/'test'/name).read_bytes()
        assert hashlib.sha256(payload).hexdigest()==digest
        data[name] = payload
    # A separate ephemeral TEST network pin, never an application signing key.
    data['trust.json'] = (root/'trust.json').read_bytes()
    async def serve(req):
        if req.host!='localhost:8875' or req.method!='GET':
            raise web.HTTPForbidden()
        name = req.match_info['asset'] or 'index.html'
        if name not in data:
            raise web.HTTPNotFound()
        import mimetypes
        return web.Response(body=data[name],content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream',
                            headers={'Cache-Control':'no-store'})
    app = web.Application()
    app.router.add_get(trial.PREFIX+'{asset:.*}',serve)
    return app

trial.static = delivery
"""Browser observations only. No captures of keys, tokens or transaction bodies."""
import asyncio
import time
from urllib.parse import urlsplit
from browser import check, read
import secrets

UI = 'https://localhost:8873/CRYPTOGENESIS/'
COPY = 'https://localhost:8875/CRYPTOGENESIS/'


async def exercise(root, browser, room, pin, ui, nodes, intake, proofs, mirror, worker):
    rows = lambda: read(root/'spool/out/feed')['entries']
    submits, seen, reads = [], [], []
    def observe(req):
        url = urlsplit(req.url)
        seen.append((url.port, url.path.split('/')[1], req.method))
        if url.path.startswith('/submit/') and req.method == 'POST':
            submits.append((url.port, req.post_data_json['id']))

    async def page():
        p = await browser.new_page(service_workers='block', viewport=dict(width=390, height=850))
        p.set_default_timeout(60000)
        p.on('pageerror', lambda err: print('page error', str(err)[:120], flush=True))
        p.on('request', observe)
        p.on('response', lambda r: reads.append(urlsplit(r.url).port)
             if '/ipfs/' in r.url and r.ok else None)
        return p

    async def settled(p, balance):
        await p.wait_for_function("""n=>document.querySelector('#balance').textContent===String(n)&&
           !document.querySelector('#pay').disabled&&!document.querySelector('#verify').disabled""",
           arg=balance, timeout=110000)

    # The first grant must work without either relay socket.
    await nodes[1].stop()
    await intake.stop()
    active = None
    wallets = set()
    for i in range(3):
        if i==2:
            await ui.stop()
            outage = len(seen)
        p = await page()
        if i==2:
            row = rows()[1]
            await p.goto(COPY+'?en&net='+pin+'#receipt/'+room+'/'+row['cid']+'/'+row['ids'][0])
            await p.wait_for_selector('#proof h2')
            check(row['ids'][0] in await p.text_content('#proof'), 'Old receipt')
            print('Fresh participant verified block 2 after outage',flush=True)
        await p.goto((COPY if i==2 else UI)+('?fr' if i == 1 else '?en')+'&net='+pin)
        await p.wait_for_selector('#join[href]')
        await p.click('#join')
        await p.click('#create')
        await p.wait_for_selector('#get:enabled')
        check(await p.evaluate('!directPeer&&!document.querySelector("#shareProofs").checked'),
              'Sharing must be off')
        wallets.add(await p.text_content('#account'))
        await p.click('#get')
        await settled(p, 100)
        print('grant', i+1, 'height', len(rows()), flush=True)
        if i == 0:
            await intake.start()
            await nodes[1].start()
        if i == 1:
            check(await p.evaluate('location.origin')==UI.split('/CRYPTO')[0], 'Backup origin')
            password = secrets.token_urlsafe(32)
            address = await p.text_content('#account')
            await p.locator('#recovery summary').click()
            await p.fill('#savePass', password)
            async with p.expect_download() as download:
                await p.click('#backup')
            file = await download.value
            encrypted = (await file.path()).read_bytes()
            await file.delete()
        if i < 2:
            await p.context.close()
        else:
            await p.context.close()
            active = await page()
            await active.goto(COPY+'?en&net='+pin)
            await active.click('#join[href]')
            await active.click('#restore')
            check(await active.evaluate('location.origin==="https://localhost:8875" && !view') and
                  not await active.evaluate("store('vault')"),'Fresh destination')
            damaged = json.loads(encrypted)
            damaged['box'] = ('0' if damaged['box'][0]!='0' else '1') + damaged['box'][1:]
            for payload,phrase in [(encrypted,password+'x'),(json.dumps(damaged).encode(),password),(encrypted,password)]:
                await active.set_input_files('#file',dict(name='backup.json',mimeType='application/json',buffer=payload))
                await active.fill('#pass',phrase)
                await active.click('#importNow')
                if payload != encrypted or phrase != password:
                    await active.wait_for_function("()=>msg==='invalid'&&!busy")
                    check(not await active.evaluate("store('vault')") and len(submits)==3,'Invalid restore')
            await settled(active,100)
            check(await active.text_content('#account')==address and
                  await active.evaluate("view.height===4&&view.nonce===0&&!pending&&!directPeer") and
                  len(submits)==3,'Cross-origin wallet state')
            print('Cross-origin recovery verified before spend',flush=True)
    check(len(rows()) == 4 and [n for n, _ in submits] == [8871]*3 and mirror.reads > 0,
          'Expected three grants and direct Helia reads')
    check(len(wallets) == 3 and all(row['requests'] == [offer[1]]
          for row, offer in zip(rows()[1:], submits, strict=True)), 'Grant identity')
    await nodes[0].stop()

    await proofs.stop()
    offset = len(seen)
    before = len(reads)
    await active.click('#pay')
    await active.fill('#to', 'bob')
    await active.fill('#amount', '7')
    started = time.monotonic()
    await active.click('#send')
    await settled(active, 84)
    elapsed = round((time.monotonic()-started)*1000)
    tip = rows()[-1]
    check(len(rows()) == 5 and len(submits) == 4 and submits[-1] == (8872, tip['ids'][0])
          and len(tip['ids']) == 1 and len(set(submits)) == 4, 'Payment identity')
    check(8872 in reads[before:] and not any(port == 8873 for port, _, _ in seen[offset:]),
          'Unexpected static dependency or no relay fallback')
    check(await active.evaluate("view.height===5&&view.nonce===1&&!pending&&!directPeer"),
          'Native finality or sharing')
    out = root/'spool/out'
    manifest = read(out/tip['cid'])
    txs = read(out/manifest['seals'][-1])['native_block']['body']['transactions']
    check(len(txs) == 1 and txs[0]['body']['payload'] == dict(amount=7, fee=9, to='bob'),
          'Payment payload')
    print('payment verified', elapsed, flush=True)
    password = secrets.token_urlsafe(32)
    address = await active.text_content('#account')
    await active.locator('#recovery summary').click()
    await active.fill('#savePass', password)
    async with active.expect_download() as download:
        await active.click('#backup')
    file = await download.value
    encrypted = (await file.path()).read_bytes()
    await file.delete()
    await active.context.close()
    successor = (replica.parent/'successor.html').read_bytes()
    check(successor == site_data['wallet.html'] + b'\n<!-- TEST 2 -->','Unexpected successor')
    site_data['wallet.html'] = successor
    fresh = await page()
    await fresh.goto(COPY+'?en&net='+pin)
    async with fresh.expect_response(lambda r: '/wallet.html?' in r.url) as observed:
        await fresh.click('#join[href]')
    check(await (await observed.value).body() == successor,'Successor bytes')
    await fresh.click('#restore')
    await fresh.set_input_files('#file',dict(name='backup.json',mimeType='application/json',buffer=encrypted))
    await fresh.fill('#pass',password)
    await fresh.click('#importNow')
    await settled(fresh,84)
    check(await fresh.text_content('#account')==address and
          await fresh.evaluate('view.height===5&&view.nonce===1&&!pending'), 'Restored history')
    await fresh.context.close()
    print('Successor restored same wallet, height 5, balance 84',flush=True)
    await nodes[1].stop()
    await intake.stop()
    check(await mirror.read('audit') == read(root/'target.json'), 'Helia head')
    (root/'stop').touch()
    check(await asyncio.to_thread(worker.wait, 120) == 0, 'Stop native seats and exporter')
    await mirror.cold_restart(read(root/'target.json'))
    await proofs.start()
    before = mirror.reads
    for row in (rows()[1], tip):
        old = await page()
        await old.goto(COPY+'?fr&net='+pin+'#receipt/'+room+'/'+row['cid']+'/'+row['ids'][0])
        await old.wait_for_function("()=>document.querySelector('#status').textContent==='Historique vérifié'")
        check(await old.text_content('#height') == '#'+str(row['height']) and
              row['ids'][0] in await old.text_content('#proof') and
              not await old.get_attribute('#join', 'href'), 'Historical identity')
        await old.context.close()
    check(mirror.reads > before and all(port in range(8871, 8876) for port, _, _ in seen),
          'Unexpected origin or missing cold reads')
    check(all(port!=8873 for port,_,_ in seen[outage:]),'Publisher fallback')
    return dict(cross_origin=True,wrong_password_refused=True,damaged_backup_refused=True,successor_restored=True,old_receipt_before_grant=True, replica_after_outage=True, browser=browser.version, grants=3, payment=7, fee=9, balance=84, height=5,
                payment_ms=elapsed, submits=len(submits), direct_reads=before,
                historical_reads=mirror.reads-before, historical_heights=[2, 5], cold_helia=True,
                first_grant_without_relay=True, static_and_first_gateway_down=True,
                seats_stopped_before_receipt_replay=True, external_sharing=False)

exercise_module.exercise = exercise
asyncio.run(trial.run(run,*(trial.linked.directory(p) for p in (fronts,client,reader)),chrome))
