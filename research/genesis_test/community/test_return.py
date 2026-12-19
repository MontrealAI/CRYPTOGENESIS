"""Cached verification across a real TEST roster change. Disposable keys, local only."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright
from cryptogenesis import history, ledger, submission, wallet
from test_edge import check
from test_intake import exercise


def trial(feed, chain, keys, roles, first, c, wp, witnesses, stmt, srv):
    _, _, site, gateway, pins, *_ = srv
    keys['new'] = wallet.new_keys(c, ledger.PQ_ONLY_ALGORITHMS)
    voters = roles[:3]
    for height in range(2, 41):
        if height == 13:
            body = chain.transaction('replace_validator', 'governance',
                dict(outgoing='c', incoming='new', policy=ledger.make_policy(keys['new'].values())))
            item = ledger.envelope(body, approvals={
                n: wallet.sign_message(c, keys[n], ledger.tx_message(body)) for n in ('g1','g2','g3')},
                proof=wallet.sign_message(c, keys['new'], ledger.proof_message(body)))
        else:
            body = chain.transaction('transfer', 'sponsor', dict(to='recipient', amount=1))
            item = ledger.envelope(body, wallet.sign_message(c, keys['sponsor'], ledger.tx_message(body)))
        block = chain.prepare_block([item])
        record = dict(body=block, certificate={
            n: wallet.sign_message(c, keys[n], ledger.block_message(block)) for n in voters})
        chain.commit(record)
        if height == 13:
            voters = ('a','b','new')
        statement = dict(stmt, height=height, block_id=chain.tip, state_root=chain.state_commitment())
        cp = history.assemble([history._sign(n,witnesses[n],statement,wp,c) for n in list(witnesses)[:2]])
        wallet.write_json(feed/f'block-{height}.json', record)
        wallet.write_json(feed/f'{height}.json', cp)

    def select(h):
        wallet.write_json(feed/'head.json', wallet.read_json(feed/f'{h}.json'), replace=True)
        srv[0].backend.refresh()

    select(32)
    txid = submission.transaction_id(first['body']['transactions'][0])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,
            args=['--ignore-certificate-errors-spki-list='+','.join(pins)])
        page = browser.new_page()
        reads, workers = [], []
        page.on('worker', lambda w: workers.append(w))
        page.on('response', lambda r: reads.append(r.url) if '/bodies/' in r.url else None)
        page.set_default_timeout(60000)

        def check_receipt(h, expected, reload=False, valid=True):
            reads.clear()
            if reload:
                page.goto('about:blank')
                page.goto(site+'/index.html#'+txid)
            else:
                page.click('#update')
            page.wait_for_selector('#update:enabled')
            check(page.get_attribute('#state','data-kind')!='error' if valid else
                  page.get_attribute('#state','data-kind')=='error', page.inner_text('#state'))
            if valid:
                check(f'#{h} ' in page.inner_text('#progress')+' ', 'wrong tip')
                if reload:
                    check(page.is_visible('#receipt') and txid in page.text_content('#block')
                          and 'c → new' in page.text_content('#block'), 'receipt or transition')
            else:
                check(not page.is_visible('#receipt'), 'exposed unverified receipt')
            check(reads==[gateway+f'/bodies/{i}/4?certified=1' for i in expected], reads)

        # Advance the actual feed while the first history GET is held. Finish
        # the originally signed target. Never infer the newer tip from a body.
        changed=[]
        def advance_during_sync(route):
            select(36)
            changed.append(True)
            route.continue_()
        page.route('**/bodies/4/4?certified=1', advance_during_sync)
        check_receipt(32, range(4,33,4), True)
        check(changed==[True], 'missed mid-sync tip change')
        page.unroute('**/bodies/4/4?certified=1')
        print('PASS tip advanced during download, only the captured checkpoint displayed')
        # Cold reload starts with the saved 32 and must verify the new page.
        check_receipt(36, [36], True)
        check_receipt(36, [], True)
        check(workers, 'no certificate workers')
        count=len(workers)
        select(40)
        check_receipt(40, [40])
        check(len(workers)==count, 'same-tab replay missed memory')
        print('PASS roster change at 13, one new page each on cold and warm continuation')

        def damage(algorithm):
            page.evaluate("""algorithm => new Promise((resolve,reject)=>{
              const request=indexedDB.open('sovereign-test:certified-pages:v1')
              request.onsuccess=()=>{
                const db=request.result, tx=db.transaction('pages','readwrite')
                const cursor=tx.objectStore('pages').openCursor()
                cursor.onsuccess=()=>{
                  const row=cursor.result
                  if(!row){reject(Error('page missing'));return}
                  if(row.key[3]!=='32'){row.continue();return}
                  const blocks=JSON.parse(row.value)
                  const signatures=blocks[0].certificate.new
                  const s=signatures[algorithm]
                  signatures[algorithm]=(s.startsWith('A')?'B':'A')+s.slice(1)
                  row.update(JSON.stringify(blocks))
                }
                tx.oncomplete=()=>{db.close(); resolve()}
                tx.onabort=()=>reject(tx.error)
              }
            })""",algorithm)

        floor="""() => localStorage.getItem(Object.keys(localStorage)
            .find(k=>k.startsWith('sovereign-test:head:')))"""
        before=page.evaluate(floor)
        for family in ('ml-dsa-65','slh-dsa-sha2-128f'):
            damage(family)
            check_receipt(40, [], valid=False)
            check(page.evaluate(floor)==before and len(workers)>count,'bad cache promoted')
            check_receipt(40, [32])
            count=len(workers)
            print('PASS changed',family,'refused, floor intact, repaired just page 32')

        # Evict the entire public page store while keeping the verified floor.
        page.evaluate("""() => new Promise((resolve,reject)=>{
          const req=indexedDB.deleteDatabase('sovereign-test:certified-pages:v1')
          req.onsuccess=()=>resolve()
          req.onerror=req.onblocked=()=>reject(Error('eviction failed'))
        })""")
        check_receipt(40, range(4,41,4), True)
        check(page.evaluate(floor)==before, 'eviction changed the certified floor')
        print('PASS full eviction recovered all ten pages and the historical receipt')

        # A worker startup error must fall back to full verification.
        page.add_init_script("""window.Worker=class {constructor(){throw Error('disabled')}}""")
        check_receipt(40, [], True)
        damage('ml-dsa-65')
        check_receipt(40, [], valid=False)
        check_receipt(40, [32])
        check(page.evaluate(floor)==before, 'fallback floor changed')
        print('PASS unavailable worker, serial verification and refusal')

        page.route('**/head', lambda route: route.fulfill(json=wallet.read_json(feed/'36.json'),
                   headers={'Access-Control-Allow-Origin':site}))
        check_receipt(40, [], valid=False)
        page.unroute('**/head')
        page.clock.set_fixed_time(datetime.fromtimestamp(stmt['valid_until']+1, timezone.utc))
        check_receipt(40, [], valid=False)
        check(page.evaluate(floor)==before, 'rollback or expiry promoted')
        print('PASS stale and expired signed heads refused')
        browser.close()


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('js', type=Path)
    p.add_argument('--chromium', required=True)
    args=p.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp),args.js,trial)
