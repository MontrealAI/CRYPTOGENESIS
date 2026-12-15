"""Synthetic adapter contract. Disposable local certificates, no native peers or pilot credit."""
from pathlib import Path
import argparse
import os
import tempfile
import time
from types import SimpleNamespace

from playwright.sync_api import sync_playwright
from cryptogenesis import archive, history, ledger, submission, wallet
from test_edge import check, packet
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
        p = browser.new_page()
        p.set_default_timeout(30000)
        def click(name):
            p.click('#'+name)
            p.wait_for_selector('#refresh:enabled',state='attached')
        def prepare(name):
            p.route('**/proof/*',lambda route:route.abort())
            click(name)
            check(p.is_visible('#retry') and not p.is_visible('#receipt') and
                  'Pending' in p.inner_text('#state'),'ack gap on '+name+': '+p.inner_text('#state'))
            p.unroute('**/proof/*')
            return include()
        p.goto(site+'/index.html')
        click('create')
        code = p.inner_text('#words')
        check(p.is_disabled('#fund'),'backup first')
        p.check('#saved')
        funded = prepare('fund')
        click('retry')
        check(p.inner_text('#balance')=='100 TEST' and funded in p.inner_text('#block'),'grant recovery')
        paid = prepare('send')
        before = packet(gateway,leaf,'/proof/'+paid)
        restart()
        p.goto(site+'/fr.html')
        p.click('#restore')
        p.fill('#secret',code)
        click('recover')
        check('En attente' in p.inner_text('#state') and p.is_visible('#retry'),'returning wallet')
        click('retry')
        check(p.is_visible('#receipt') and paid in p.inner_text('#block')
              and p.inner_text('#balance')=='84 TEST' and before[0]==200
              and before==packet(gateway,leaf,'/proof/'+paid),'same payment after recovery')
        check(chain.state['accounts']['recipient']['balance']==8 and
              chain.state['accounts']['fees']['balance']==32 and chain.height==3,'settlement')
        print('PASS synthetic browser contract. EN grant, 7 + 9 TEST, interrupted read, FR recovery, same proof')
        browser.close()


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('js',type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp),args.js,lambda *values:journey(args.chromium,*values))
