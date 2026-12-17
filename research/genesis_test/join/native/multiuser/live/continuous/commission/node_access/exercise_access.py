"""Browser observations only. No captures of keys, tokens or transaction bodies."""
import asyncio
import time
from urllib.parse import urlsplit
from browser import check, read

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
        p = await page()
        await p.goto(UI+('?fr' if i == 1 else '?en')+'&net='+pin)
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
        if i < 2:
            await p.context.close()
        else:
            active = p
    check(len(rows()) == 4 and [n for n, _ in submits] == [8871]*3 and mirror.reads > 0,
          'Expected three grants and direct Helia reads')
    check(len(wallets) == 3 and all(row['requests'] == [offer[1]]
          for row, offer in zip(rows()[1:], submits, strict=True)), 'Grant identity')
    await nodes[0].stop()
    await ui.stop()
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
    await active.context.close()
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
    return dict(browser=browser.version, grants=3, payment=7, fee=9, balance=84, height=5,
                payment_ms=elapsed, submits=len(submits), direct_reads=before,
                historical_reads=mirror.reads-before, historical_heights=[2, 5], cold_helia=True,
                first_grant_without_relay=True, static_and_first_gateway_down=True,
                seats_stopped_before_receipt_replay=True, external_sharing=False)
