"""Synthetic adapter contract. Disposable local certificates, no native peers or pilot credit."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import os
import tempfile
import time
from types import SimpleNamespace

from playwright.sync_api import sync_playwright
from cryptogenesis import archive, history, ledger, submission, wallet
from test_edge import check, offline, packet, save_payment
from test_intake import exercise


def journey(chromium, feed, chain, keys, roles, first, c, wp, witnesses, statement, srv):
    local, _, site, gateway, pins, leaf, _, _, restart = srv
    blocks = [first]

    def include():
        queued = []
        def offer(tx):
            queued.append(tx)
            return {'accepted':True}
        intake = SimpleNamespace(offer=offer)
        local.backend.pump(intake)
        tx, = queued
        body = chain.prepare_block([tx])
        cert = {n:wallet.sign_message(c,keys[n],ledger.block_message(body)) for n in roles[:3]}
        block = dict(body=body,certificate=cert)
        chain.commit(block)
        blocks.append(block)
        wallet.write_json(feed/f'block-{chain.height}.json',block)
        archive.write_archive(feed/'next',chain.genesis,blocks)
        os.replace(feed/'next',feed/'history.jsonl')
        t = int(time.time())
        s = dict(statement,height=chain.height,block_id=chain.tip,state_root=chain.state_commitment(),
                 issued_at=t,valid_until=t+3600)
        head = history.assemble([history._sign(n,witnesses[n],s,wp,c) for n in list(witnesses)[:2]])
        wallet.write_json(feed/f'{chain.height}.json',head)
        wallet.write_json(feed/'head.json',head,replace=True)
        check(local.backend.pump(intake)['state']=='idle','unsettled queue')
        return submission.transaction_id(tx)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium,args=['--ignore-certificate-errors-spki-list='+pins[0]])
        def open_page(fr=False):
            page = browser.new_page(viewport={'width':360 if fr else 1280,'height':812},
                                    reduced_motion='reduce',has_touch=fr,is_mobile=fr)
            page.set_default_timeout(45000)
            page.goto(site+('/fr.html' if fr else '/index.html'))
            page.wait_for_selector('#create:enabled')
            return page

        def fit(page):
            check(page.evaluate('document.documentElement.scrollWidth<=innerWidth'),'horizontal overflow')

        def click(name, page=None):
            page = page or p
            page.click('#'+name)
            page.wait_for_selector('#refresh:enabled',state='attached')
            fit(page)

        def pending(page):
            check(page.is_visible('#retry') and not page.is_visible('#receipt') and
                  page.is_disabled('#send') and page.is_disabled('#fund') and
                  ('Pending' in page.inner_text('#state') or 'En attente' in page.inner_text('#state')),
                  'pending behavior '+page.inner_text('#state'))

        # Obtain two quotes against the same sponsor nonce. Delay the
        # second POST until another wallet has claimed that nonce.
        # Status is read-only. A paused faucet cannot imply a halted chain or vice versa.
        reader = open_page()
        reader.get_by_text('Faucet reports · accepting requests').wait_for()
        check('Not checked' in reader.inner_text('#progress'), 'page load implied progress')
        click('update',reader)
        check('#1' in reader.inner_text('#progress'), 'first reading')
        check('UTC' in reader.inner_text('#access') and 'Checked' in reader.inner_text('#progress')
              and 'Unverified' in reader.inner_text('#discovery'), 'evidence scope')
        reader.click('#problem')
        reader.wait_for_selector('#diagnostic:visible')
        check(reader.inner_text('#diagnostic')=='{"build":"wallet-3.3.3-test-r10","stage":"status","code":"UNSPECIFIED"}',
              'diagnostic allowlist')
        reader.click('#problem')
        pause = local.backend.state/'PAUSE'
        pause.touch()
        click('update',reader)
        reader.get_by_text('Faucet reports · paused').wait_for()
        check('Same height' in reader.inner_text('#progress'), 'same height')
        pause.unlink()
        other = open_page(True)
        click('create',other)
        other.check('#saved')
        other.route('**/fund',lambda route:route.abort())
        click('fund',other)
        pending(other)
        other.unroute('**/fund')
        p = open_page()
        click('create')
        code = p.inner_text('#words')
        check(p.is_disabled('#fund') and p.is_disabled('#send'),'backup first')
        p.click('#lang')
        check(p.inner_text('#words')==code and p.url.endswith('/index.html'),'lost unsaved backup')
        p.check('#saved')
        check(p.is_disabled('#send'),'fund before payment')
        p.route('**/proof/*',lambda route:route.abort())
        click('fund')
        pending(p)
        p.unroute('**/proof/*')
        funded = include()
        click('retry')
        p.click("#expand")
        check(p.inner_text('#balance')=='100 TEST' and funded in p.inner_text('#block'),'grant recovery')
        other.route('**/proof/*',lambda route:route.abort())
        click('retry',other)
        pending(other)
        other.unroute('**/proof/*')
        second = include()
        click('retry',other)
        other.click("#expand")
        check(other.inner_text('#balance')=='100 TEST' and second in other.inner_text('#block'),'stale grant')
        print('PASS two simultaneous grant quotes, delayed submission, authenticated refresh, both funded once')
        posted = []
        def lose_ack(route):
            posted.append(route.request.post_data_buffer)
            # Deliver the entire payment. Drop the response before the page sees it.
            status,_ = packet(gateway,leaf,'/send',method='POST',origin=site,data=posted[-1])
            check(status==200,'payment not accepted')
            route.abort()
        p.route('**/send',lose_ack)
        p.fill('#amount','92')
        click('send')
        check('9 TEST' in p.inner_text('#state') and not posted,'unaffordable fee')
        p.fill('#amount','7')
        p.click('#send')
        p.wait_for_selector('#review:visible')
        check(p.inner_text('#total')=='Total · 16 TEST' and '84 TEST' in p.inner_text('#remaining')
              and p.inner_text('#target')==p.input_value('#to') and p.evaluate(
                  'document.querySelector("#amount").readOnly && document.querySelector("#to").readOnly'),
              'payment details')
        p.keyboard.press('Escape')
        p.wait_for_selector('#send:enabled')
        check(not posted and not p.is_visible('#retry'),'cancelled payment')
        p.click('#send')
        click('confirm')
        pending(p)
        check(len(posted)==1,'unexpected post count')
        paid = include()
        before = packet(gateway,leaf,'/proof/'+paid)
        restart()
        p.unroute('**/send')
        p.route('**/send',lambda route:(posted.append(route.request.post_data_buffer),route.continue_()))
        p.goto(site+'/fr.html')
        p.click('#restore')
        p.fill('#secret',code)
        click('recover')
        pending(p)
        click('retry')
        check(len(posted)==2 and posted[0]==posted[1],'payment retry bytes')
        p.click("#expand")
        check(p.is_visible('#receipt') and paid in p.inner_text('#block')
              and p.inner_text('#balance')=='84 TEST' and before[0]==200
              and before==packet(gateway,leaf,'/proof/'+paid),'same payment after recovery')
        check(chain.state['accounts']['recipient']['balance']==8 and
              chain.state['accounts']['fees']['balance']==46 and chain.height==4,'settlement')
        check(code not in p.evaluate('JSON.stringify(localStorage)'),'backup persisted')
        link = p.locator('#share').evaluate('a=>a.href')
        click('update',reader)
        check('#4' in reader.inner_text('#progress') and 'Advanced' in reader.inner_text('#progress'),
              'missed progress')
        reader.click('#openProof')
        reader.fill('#tx',paid)
        reader.click('#inspect')
        reader.wait_for_selector('#receipt:visible')
        check(reader.locator('#share').evaluate('a=>a.href')==site+'/index.html#'+paid, 'receipt lookup')
        reader.clock.set_fixed_time(datetime.fromtimestamp(time.time()+3700, timezone.utc))
        reader.evaluate('window.dispatchEvent(new Event("pageshow"))')
        check('Stale' in reader.inner_text('#progress') and not reader.is_visible('#receipt'), 'expired')
        print('PASS page, advisory faucet pause, same height, progress, receipt lookup and stale refusal')
        fresh = open_page(True)
        fresh.goto(link)
        fresh.wait_for_selector('#receipt:visible')
        with tempfile.TemporaryDirectory() as temp:
            saved = Path(temp)/'payment'
            save_payment(fresh,saved)
            check(all(code.encode() not in file.read_bytes() for file in saved.iterdir()),'private export')
            offline(browser,saved,paid)
        fresh.click("#expand")
        check('Finalisé' in fresh.inner_text('#result') and paid in fresh.inner_text('#block'),'share')
        fit(fresh)
        check(fresh.input_value('#tx')==paid,'incorrect transaction in lookup')
        fresh.click('#openProof')
        fresh.fill('#tx','invalid')
        check(fresh.is_hidden('#receipt') and not fresh.get_attribute('#savePayment','href'),'stale result')
        fresh.click('#restore')
        fresh.fill('#secret',code)
        fresh.check('#fromOrigin')
        click('recover',fresh)
        check(fresh.inner_text('#balance')=='84 TEST' and not fresh.is_visible('#receipt'),'new context')
        fresh.route('**/accounts',lambda route:route.abort())
        click('refresh',fresh)
        check(fresh.is_disabled('#send') and not fresh.is_visible('#receipt')
              and 'indisponible' in fresh.inner_text('#state'),'offline')
        check('inconnue' in fresh.inner_text('#progress') and '4' in fresh.inner_text('#progress'),
              'last verified checkpoint missing')
        print('PASS EN review, cancel, 7 + 9 TEST, lost POST acknowledgment, FR identical retry after restart')
        print('PASS shared receipt, fresh mobile recovery, no saved secret, offline refusal')
        browser.close()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('js',type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp),args.js,lambda *values:journey(args.chromium,*values))
