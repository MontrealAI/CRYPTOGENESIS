"""Real-time, local Chromium regression. No field, native round or human credit.

Run with the same dependencies as test_browser.py. Expect several minutes.
"""
import argparse
from pathlib import Path
import os
import tempfile
import time
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from cryptogenesis import codec, history, ledger, submission, wallet, wallet_network
from hashlib import file_digest
from zipfile import ZipFile, ZIP_DEFLATED
import edge
from test_edge import check, packet, servers
from test_intake import exercise

HEIGHT = 1088


def fill(feed,chain,keys,roles,first,c,wp,witnesses,stmt,srv):
    while chain.height < HEIGHT:
        # Cycle the received units back every eleventh transfer, paying
        # the ordinary nine-unit fee on every block, including the first.
        actor, target = ('recipient', 'sponsor') if chain.height % 11 == 10 else ('sponsor', 'recipient')
        tx=chain.transaction('transfer',actor,dict(to=target,amount=1))
        body=chain.prepare_block([ledger.envelope(tx,wallet.sign_message(c,keys[actor],ledger.tx_message(tx)))])
        block=dict(body=body,certificate={n:wallet.sign_message(c,keys[n],ledger.block_message(body)) for n in roles[:3]})
        chain.commit(block)
        s=dict(stmt,height=chain.height,block_id=chain.tip,state_root=chain.state_commitment())
        cp=history.assemble([history._sign(n,witnesses[n],s,wp,c) for n in list(witnesses)[:2]])
        wallet.write_json(feed/f'block-{chain.height}.json',block)
        wallet.write_json(feed/f'{chain.height}.json',cp)
        if chain.height%100==0: print(chain.height,flush=True)
    wallet.write_json(feed/'head.json',cp,replace=True)
    print('ready',chain.tip)


def export_pages(feed, path):
    # Explicit allowlist. Do not package generation state, browser data or TLS files.
    profile = wallet.read_json(feed/'profile.json')
    head = wallet.read_json(feed/'head.json')
    tx = wallet.read_json(feed/'block-1.json')['body']['transactions'][0]
    meta = dict(format='sovereign.test.certified-pages.v1',
                profile=wallet_network.profile_pin(profile), id=submission.transaction_id(tx))
    check(head['statement']['height']==HEIGHT, 'incomplete fixture')
    with ZipFile(path, 'x', compression=ZIP_DEFLATED, compresslevel=1) as z:
        for name, obj in [('receipt',meta), ('profile',profile),
                          ('first',wallet.read_json(feed/'1.json')), ('head',head)]:
            z.writestr(name+'.json', codec.canonical(obj))
        for h in range(1, HEIGHT+1):
            z.write(feed/f'block-{h}.json', f'block-{h}.json')
    with path.open('rb') as stream:
        print('Public history SHA-256', file_digest(stream,'sha256').hexdigest(), flush=True)


def qualify(d, feed, js, chromium):
    # Count real rolling windows on two independent workers on the same host.
    peaks = {}
    refused = []
    original = edge.Limits.take

    def counted(limits, ip, payout=False):
        ok = original(limits, ip, payout)
        if not ok:
            refused.append(time.monotonic())
        peaks[limits] = max(peaks.get(limits, 0), len(limits.calls))
        return ok

    txid = submission.transaction_id(wallet.read_json(feed/'block-1.json')['body']['transactions'][0])
    tip = wallet.read_json(feed/f'{HEIGHT}.json')['statement']['block_id']
    split = 128
    with patch.object(edge.Limits, 'take', counted), servers(
            d, feed, js, 'a'*64, other_feed=feed) as srv, sync_playwright() as pw:
        local, _, site, primary, pins, leaf, backup_leaf, *_ = srv
        _, alternate, _ = local.other
        paths = [primary, alternate]
        print('Verified workers', HEIGHT, tip, 'receipt', txid, flush=True)
        # Other traffic on this IP consumes real slots. Do not change the edge,
        # wallet pacing, retry timer or freshness clock.
        for origin, cert in zip(paths, [leaf, backup_leaf]):
            for _ in range(148):
                check(packet(origin, cert, '/head')[0] == 200, 'preload')
        sessions = [[], []]
        elapsed = [0, 0]
        retries = 0
        for phase in ('fresh', 'restart', 'return'):
            clients = []
            for i in range(2):
                gateway = i if phase == 'fresh' else 1-i
                api = paths[gateway]
                context = pw.chromium.launch_persistent_context(
                    d/f'browser-{i}', executable_path=chromium,
                    args=['--ignore-certificate-errors-spki-list='+','.join(pins)])
                page = context.pages[0]
                page.set_default_timeout(600000)
                if gateway:
                    page.route(primary+'/**', lambda route: route.abort())
                if phase == 'fresh':
                    # Interrupt immediately after a durable page, before the next GET.
                    page.route(api+f'/bodies/{split+4}/**', lambda route: route.abort())
                    if not gateway:
                        page.route(alternate+'/**', lambda route: route.abort())
                rows = []
                def record(response, rows=rows):
                    if response.url.startswith((primary+'/', alternate+'/')):
                        rows.append((response.url, response.status,
                                     int(response.headers['content-length'])))
                page.on('response', record)
                page.add_init_script("""new MutationObserver(() => {
                  if (window.finishedAt === undefined &&
                     (document.querySelector('#receipt')?.hidden === false ||
                      document.querySelector('#state')?.dataset.kind === 'error'))
                    window.finishedAt = performance.now()
                }).observe(document,{attributes:true,subtree:true})""")
                page.goto(site+('/fr.html#' if i else '/index.html#')+txid)
                clients.append((i, gateway, context, page, rows))
            for i, gateway, context, page, rows in clients:
                api = paths[gateway]
                page.wait_for_function('() => window.finishedAt !== undefined')
                seconds = page.evaluate('window.finishedAt') / 1000
                pages = [r for r in rows if '/bodies/' in r[0]]
                saved = page.evaluate("""() => {
                    const key=Object.keys(localStorage).find(k=>k.startsWith('sovereign-test:head:'))
                    return key ? JSON.parse(localStorage.getItem(key)).bundle.statement : null
                }""")
                limited = [k for k,r in enumerate(pages) if r[1]==429]
                retries += len(limited)
                check(all(k+1<len(pages) and pages[k+1][:2]==(pages[k][0],200)
                          for k in limited), 'wrong page after throttle')
                if phase == 'fresh':
                    check(not saved and not page.is_visible('#receipt'), 'partial scan promoted')
                    check(len(limited)==1 and limited[0]>0, ('retry', limited))
                    start, stop = 4, split
                else:
                    check(page.is_visible('#receipt'), (phase, len(pages), page.inner_text('#state')))
                    check((str(HEIGHT) in page.inner_text('#trust')) == (phase=='return'), 'saved floor')
                    check(str(HEIGHT) in page.inner_text('#progress') and txid in page.text_content('#block'),
                          'wrong receipt or height')
                    check(saved['height']==HEIGHT and saved['block_id']==tip, 'wrong tip')
                    start, stop = (split+4 if phase=='restart' else HEIGHT+4), HEIGHT
                check([url for url,status,_ in pages if status==200] ==
                      [api+f'/bodies/{h}/4?certified=1' for h in range(start,stop+1,4)],
                      (phase, 'gap, repeat, or wrong path', len(pages)))
                check(not page.inner_text('#historyCache'), 'storage unavailable')
                print('PASS', phase, 'AB'[gateway], 'API responses', len(rows),
                      'bytes', sum(r[2] for r in rows), 'page responses', len(pages),
                      'page bytes', sum(r[2] for r in pages), '429s', len(limited), 'seconds', round(seconds,3), flush=True)
                if phase != 'return':
                    sessions[i].extend(rows)
                    elapsed[i] += seconds
                if phase == 'restart':
                    print('COMBINED', 'AB'[i]+' to '+'AB'[gateway], len(sessions[i]),
                          'API responses', sum(r[2] for r in sessions[i]), 'bytes',
                          round(elapsed[i],3), 'active seconds', flush=True)
                if phase=='return':
                    # Same-tab reuse stays memory-only. No history reads, and
                    # both receipt and checkpoint must still come from the API.
                    rows.clear()
                    page.click('#openProof')
                    started = time.monotonic()
                    page.click('#inspect')
                    page.wait_for_function("""() => !document.querySelector('#receipt').hidden ||
                        document.querySelector('#state').dataset.kind==='error'""")
                    check(page.is_visible('#receipt') and txid in page.text_content('#block')
                          and str(HEIGHT) in page.inner_text('#progress'), 'same-tab verification')
                    check([r[0] for r in rows]==[api+'/proof/'+txid, api+'/head'], 'same-tab reads')
                    print('PASS same tab', 'AB'[gateway], 'API responses', len(rows),
                          'bytes', sum(r[2] for r in rows), 'seconds', round(time.monotonic()-started,3),
                          flush=True)
                context.close()
        check(len(peaks)==2 and max(peaks.values())<=160 and len(refused)==retries>=2, 'traffic limit')
        print('peak calls in 60s', sorted(peaks.values()), 'refused', len(refused), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('js', type=Path)
    p.add_argument('--chromium', required=True)
    p.add_argument('--export', type=Path, help='new public-only historical TEST archive')
    a = p.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d/'generation').mkdir()
        exercise(d/'generation', a.js, fill)
        if a.export:
            export_pages(d/'generation/feed', a.export)
        qualify(d, d/'generation/feed', a.js, a.chromium)
