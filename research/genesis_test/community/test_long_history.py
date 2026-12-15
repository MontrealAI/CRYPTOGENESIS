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
from cryptogenesis import history, ledger, submission, wallet
import edge
from test_edge import check, servers
from test_intake import exercise

def fill(feed,chain,keys,roles,first,c,wp,witnesses,stmt,srv):
    while chain.height < 652:
        tx=chain.transaction('transfer','sponsor',dict(to='recipient',amount=1))
        body=chain.prepare_block([ledger.envelope(tx,wallet.sign_message(c,keys['sponsor'],ledger.tx_message(tx)))])
        block=dict(body=body,certificate={n:wallet.sign_message(c,keys[n],ledger.block_message(body)) for n in roles[:3]})
        chain.commit(block)
        s=dict(stmt,height=chain.height,block_id=chain.tip,state_root=chain.state_commitment())
        cp=history.assemble([history._sign(n,witnesses[n],s,wp,c) for n in list(witnesses)[:2]])
        wallet.write_json(feed/f'block-{chain.height}.json',block)
        wallet.write_json(feed/f'{chain.height}.json',cp)
        if chain.height%100==0: print(chain.height,flush=True)
    wallet.write_json(feed/'head.json',cp,replace=True)
    print('ready',chain.tip)


def qualify(d, feed, js, chromium):
    # Same signed input, independent worker state and two actual TLS edges.
    # Observe each real rolling window without changing either limit or clock.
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
    tip = wallet.read_json(feed/'652.json')['statement']['block_id']
    with patch.object(edge.Limits, 'take', counted), servers(
            d, feed, js, 'a'*64, other_feed=feed) as srv, sync_playwright() as pw:
        local, _, site, primary, pins, *_ = srv
        _, alternate, _ = local.other
        browser = pw.chromium.launch(executable_path=chromium, args=[
            '--ignore-certificate-errors-spki-list='+','.join(pins)])
        clients = []
        for i, origin in enumerate((primary, alternate)):
            page = browser.new_page()
            page.set_default_timeout(300000)
            if i:
                # Only this context loses A. The wallet must select B.
                page.route(primary+'/**', lambda route: route.abort())
            pages = []
            def record(response, rows=pages):
                if '/bodies/' in response.url:
                    rows.append((response.url, response.status,
                                 int(response.headers.get('content-length', 0))))
            page.on('response', record)
            clients.append((page, origin, pages))
        for returning in (False, True):
            start = time.monotonic()
            for i, (page, origin, pages) in enumerate(clients):
                pages.clear()
                page.goto('about:blank')
                page.goto(site+('/fr.html#' if i else '/index.html#')+txid)
            for page, origin, pages in clients:
                page.wait_for_function("""() => !document.querySelector('#receipt').hidden ||
                    document.querySelector('#state').dataset.kind === 'error'""")
                check(page.is_visible('#receipt'), (len(pages), page.inner_text('#state')))
                check(('652' in page.inner_text('#trust')) == returning, 'wrong saved checkpoint')
                check('652' in page.inner_text('#progress') and txid in page.text_content('#block'),
                      'wrong receipt or height')
                saved = page.evaluate("""() => JSON.parse(localStorage.getItem(
                    Object.keys(localStorage).find(k=>k.startsWith('sovereign-test:head:')))).bundle.statement""")
                check(saved['height'] == 652 and saved['block_id'] == tip, 'wrong tip')
                check([(url,status) for url,status,_ in pages] ==
                      [(origin+f'/bodies/{h}/4?certified=1',200) for h in range(4,653,4)], 'page gap')
                print('PASS', 'returning' if returning else 'fresh', 'A' if origin==primary else 'B',
                      len(pages), 'pages', sum(row[2] for row in pages), 'bytes',
                      round(time.monotonic()-start,2), 's', flush=True)
        check(len(peaks)==2 and max(peaks.values())<=160 and not refused, 'traffic limit')
        print('peak calls in 60s', sorted(peaks.values()), 'refused', len(refused), flush=True)
        browser.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('js', type=Path)
    p.add_argument('--chromium', required=True)
    a = p.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d/'generation').mkdir()
        exercise(d/'generation', a.js, fill)
        qualify(d, d/'generation/feed', a.js, a.chromium)
