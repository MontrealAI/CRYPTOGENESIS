"""Signed one-host TEST regression for the pinned Wallet. Never contact deployed services."""
from pathlib import Path
import sys
import tempfile
import time
from cryptogenesis import history, ledger, submission, wallet
from playwright.sync_api import sync_playwright
from test_edge import check, packet
import test_intake
from unittest.mock import patch


def scan(feed, chain, keys, roles, first, c, wp, witnesses, stmt, srv):
    local = srv[0]
    peer = local.other[0]
    for h in range(2,HEIGHT+1):
        tx = chain.transaction('transfer','sponsor',dict(to='recipient',amount=1))
        body = chain.prepare_block([ledger.envelope(tx,wallet.sign_message(c,keys['sponsor'],ledger.tx_message(tx)))])
        block = dict(body=body,certificate={n:wallet.sign_message(c,keys[n],ledger.block_message(body))
                                           for n in roles[:3]})
        chain.commit(block)
        t = int(time.time())
        s = dict(stmt,height=h,block_id=chain.tip,state_root=chain.state_commitment(),
                 issued_at=t,valid_until=t+3600)
        head = history.assemble([history._sign(n,witnesses[n],s,wp,c) for n in list(witnesses)[:2]])
        wallet.write_json(feed/f'block-{h}.json',block)
        wallet.write_json(feed/f'{h}.json',head)
        if h%80==0 or h==HEIGHT:
            wallet.write_json(feed/'head.json',head,replace=True)
            for service in (local,peer):
                service.backend.refresh()
            print('Both feeds verified',h,flush=True)
    verify_pages(srv,first,HEIGHT)


def verify_pages(srv,first,height):
    local, _, site, primary, pins, leaf, backup_leaf, _, _ = srv
    _, backup, _ = local.other
    txid = submission.transaction_id(first['body']['transactions'][0])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=sys.argv[2],
            args=['--ignore-certificate-errors-spki-list='+','.join(pins)])
        pages = []
        for api, lang in ((primary,'index'),(backup,'fr')):
            # Shared-IP run fills both actual ingress windows. No mock clock.
            if height==33:
                for _ in range(152):
                    check(packet(api,leaf if api==primary else backup_leaf,'/head')[0]==200,'preload')
            p = browser.new_page()
            p.set_default_timeout(480000)
            if api==backup:
                p.route(primary+'/**',lambda route:route.abort())
            reads = []
            def record(response, reads=reads):
                if '/bodies/' in response.url:
                    reads.append((response.url,response.status))
            p.on('response',record)
            p.goto(site+'/'+lang+'.html#'+txid)
            pages.append((p,api,reads))
        for p,api,reads in pages:
            p.wait_for_function("""() => !document.querySelector('#receipt').hidden ||
                document.querySelector('#state').dataset.kind==='error'""")
            check(p.is_visible('#receipt') and txid in p.text_content('#block') and
                  (('#' if api==primary else 'nº ')+str(height)) in p.text_content('#progress'),(p.inner_text('#state'),len(reads),reads[-2:]))
            expected = [api+f'/bodies/{min(height,h+3)}/{min(4,height+1-h)}?certified=1' for h in range(1,height+1,4)]
            check([url for url,status in reads if status==200]==expected,'missing, repeated or misrouted page')
            refused = [i for i,(_,status) in enumerate(reads) if status==429]
            check(len(refused)==int(height==33) and all(i>0 and reads[i+1]==(reads[i][0],200)
                  for i in refused),('wrong continuation',refused))
            print('PASS',api==backup and 'backup' or 'primary',len(expected),'verified pages, h1 receipt at',height,'429s',len(refused),flush=True)
        browser.close()


if __name__=='__main__':
    HEIGHT = 641 if '--long' in sys.argv else 33
    # Reuse the exact Wallet fixture, adding only a payments-only worker on
    # the same disposable evidence. Neither gateway has a raised limit.
    servers=test_intake.servers
    def paired(d,feed,*args,**kwargs):
        return servers(d,feed,*args,other_feed=feed,**kwargs)
    with patch.object(test_intake,'servers',paired), tempfile.TemporaryDirectory() as root:
        test_intake.exercise(Path(root),Path(sys.argv[1]),scan)
