"""Isolated TLS and returning-wallet checks against the published h7 archive.
The historical time applies inside the test processes only. No live pilot claim.
"""
import argparse
import base64
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
import functools
import hashlib
import http.client
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import tempfile
import threading
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
from cryptogenesis import codec, crypto, submission, wallet, wallet_network
from qualification.unified_network import StandardCrypto

import edge
import worker

HERE = Path(__file__).resolve().parent
IP = '127.0.0.1'
H7 = 'ff996f8a32c4fb0895e0dbe1550b5af57a729a9bc577428a13031ceb6c679b61'


class Static(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def cert(d, name):
    key, leaf = d/(name+'.key'), d/(name+'.crt')
    subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256',
        '-nodes','-days','1','-subj','/CN='+IP,'-addext','subjectAltName=IP:'+IP,
        '-keyout',key,'-out',leaf],check=True,stderr=subprocess.DEVNULL)
    pub = subprocess.check_output(['openssl','x509','-in',leaf,'-noout','-pubkey'])
    der = subprocess.check_output(['openssl','pkey','-pubin','-outform','der'],input=pub)
    return edge.tls(leaf,key), base64.b64encode(hashlib.sha256(der).digest()).decode(), leaf


@contextmanager
def serve(server):
    with server:
        t = threading.Thread(target=server.serve_forever,args=(.05,))
        t.start()
        try:
            yield server
        finally:
            server.shutdown()
            t.join()


def packet(gateway, certfile, path, *, method='GET', origin=None, data=None):
    conn = http.client.HTTPSConnection(IP,int(gateway.rsplit(':',1)[1]),timeout=15,
                                        context=ssl.create_default_context(cafile=str(certfile)))
    try:
        headers = {} if not origin else {'Origin':origin}
        if data is not None:
            headers['Content-Type'] = 'application/json'
        conn.request(method,path,body=data,headers=headers)
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


@contextmanager
def servers(d, feed, js, issuer, *, read_only=True, keys=None, daily=100, other_feed=None):
    listener = socket.create_server((IP,0))
    static = ThreadingHTTPServer((IP,0),functools.partial(Static,directory=str(d/'binding/static')))
    gateway = f'https://{IP}:{listener.getsockname()[1]}'
    site = f'https://{IP}:{static.server_port}'
    alternate = None
    if other_feed:
        second = socket.create_server((IP,0))
        alternate = f'https://{IP}:{second.getsockname()[1]}'
    profile = wallet.read_json(feed/'profile.json')
    pin = worker.bind(feed,wallet_network.profile_pin(profile),worker.sha(codec.canonical(
        wallet.read_json(feed/'1.json'))),gateway,site,js,issuer,d/'binding',daily,alternate)
    file = d/'binding/binding.json'
    config = wallet.read_json(file)
    ctx1, spki1, leaf1 = cert(d,'one')
    ctx2, spki2, leaf2 = cert(d,'two')
    static.socket = ctx1.wrap_socket(static.socket,server_side=True)
    path = d/'api.sock'
    def backend(init=False):
        return worker.Backend(feed,d/'state',keys,file,pin,init=init,read_only=read_only)
    with ExitStack() as setup:
        endpoints = {}
        if os.getenv('TEST_SOCKETPAIR') == '1':
            print('TEST transport: anonymous Unix socket pairs, same UID', flush=True)
            local = SimpleNamespace(backend=backend(True),owner=os.getuid())
            serial = threading.Lock()
            def pair_query(path,owner,route,body):
                owner_local = endpoints[path]
                client,server = socket.socketpair()
                with serial, client, server:
                    client.settimeout(12)
                    t = threading.Thread(target=worker.Requests,args=(server,None,owner_local))
                    t.start()
                    try:
                        return edge.exchange(client,owner,route,body)
                    finally:
                        t.join()
            setup.enter_context(patch.object(edge,'query',pair_query))
        else:
            local = setup.enter_context(serve(worker.Local(path,backend(True),os.getuid())))
        endpoints[path] = local
        if alternate:
            b = d/'binding/payments.json'
            role = wallet.read_json(b)
            def standby(init=False):
                return worker.Backend(other_feed,d/'payments',None,b,worker.sha(b.read_bytes()),init=init)
            path2 = d/'payments.sock'
            if os.getenv('TEST_SOCKETPAIR')=='1':
                peer = SimpleNamespace(backend=standby(True),owner=os.getuid())
            else:
                peer = setup.enter_context(serve(worker.Local(path2,standby(True),os.getuid())))
            endpoints[path2] = peer
            setup.callback(lambda:peer.backend.lock.close())
            setup.enter_context(serve(edge.Ingress(second,role,ctx2,path2,os.getuid())))
            def recover():
                peer.backend.lock.close()
                peer.backend = standby()
            local.other = (peer,alternate,recover)
        ingress = edge.Ingress(listener,config,ctx1,path,os.getuid())
        def restart():
            local.backend.lock.close()
            local.backend = backend()
        try:
            with serve(ingress), serve(static):
                print('TEST binding SHA-256',pin,flush=True)
                yield local, ingress, site, gateway, [spki1,spki2], leaf1, leaf2, ctx2, restart
        finally:
            local.backend.lock.close()


def save_payment(p, directory):
    directory.mkdir()
    p.click('#takeTitle')
    for selector, name in [('savePayment','proof.jsonl'), ('saveTrust','trust.json'),
                           ('saveVerifier','verify-payment.html')]:
        with p.expect_download() as download:
            p.click('#'+selector)
        download.value.save_as(directory/name)
    p.click('#takeTitle')
    return directory/'proof.jsonl'


def offline(browser, directory, txid, earlier=None, different=None):
    proof, anchor = directory/'proof.jsonl', directory/'trust.json'
    ctx = browser.new_context(offline=True, locale='fr-CA', viewport={'width':360,'height':800},
                              is_mobile=True,has_touch=True)
    calls = []
    ctx.on('request', lambda req: calls.append(req.url))
    p = ctx.new_page()
    p.goto((directory/'verify-payment.html').resolve().as_uri())
    check(p.is_disabled('#verify') and p.locator('html').get_attribute('lang')=='fr','initial state')

    def run(file, old=None, trusted=anchor, success=False):
        p.set_input_files('#anchor',trusted)
        p.set_input_files('#proof',file)
        p.set_input_files('#original',old or [])
        check(p.is_hidden('#receipt') and p.get_attribute('#state','data-state')=='unchecked','stale success')
        p.focus('#verify')
        p.keyboard.press('Enter')
        p.wait_for_selector('#state[data-state=verified],#state[data-state=failed]')
        check(p.is_visible('#receipt')==success and p.get_attribute('#state','data-state')==
              ('verified' if success else 'failed'),p.inner_text('#state'))
        if success:
            check(txid in p.inner_text('#receipt') and '9 TEST' in p.inner_text('#receipt') and
                  p.evaluate('document.body.scrollWidth<=innerWidth'),'offline result')

    run(proof,success=True)
    check('Historique vérifié' in p.inner_text('#state'),'historical label')
    p.click('#toggle')
    if earlier:
        run(proof,earlier,success=True)
        check('Same receipt 4 → 7' in p.inner_text('#state') and
              'validator-3 → validator-4' in p.inner_text('#receipt'),'handover comparison')
        run(earlier,proof)
        run(proof,different)
        # A valid post-handover payment still passes individually.
        txid = codec.loads(different.read_bytes().splitlines()[0])['id']
        run(different,success=True)
        txid = codec.loads(proof.read_bytes().splitlines()[0])['id']
        for mode in ('missing','mismatched'):
            lines = proof.read_bytes().splitlines()
            if mode=='missing':
                del lines[7]
            else:
                block = codec.loads(lines[8])
                block['certificate'] = codec.loads(lines[6])['certificate']
                lines[8] = codec.canonical(block)
            body = b'\n'.join(lines[1:])+b'\n'
            bad = directory/(mode+'.jsonl')
            bad.write_bytes(codec.canonical(dict(codec.loads(lines[0]),sha256=worker.sha(body)))+b'\n'+body)
            run(bad)
    bad = directory/'anchor.json'
    bad.write_bytes(anchor.read_bytes()+b' ')
    run(proof,trusted=bad)
    line, body = proof.read_bytes().split(b'\n',1)
    for name,data in [('chain',codec.canonical(dict(codec.loads(line),chain='0'*64))+b'\n'+body),
                      ('version',line.replace(b'payment.v1',b'payment.v9')+b'\n'+body),
                      ('truncated',proof.read_bytes()[:-10]), ('altered',line+b'\n'+body+b'\n')]:
        bad = directory/(name+'.jsonl')
        bad.write_bytes(data)
        run(bad)
    run(proof,earlier,success=True)
    p.set_input_files('#anchor',[])
    check(p.is_disabled('#verify') and p.is_hidden('#receipt'),'missing checkpoint')
    check(all(x.startswith(('blob:','file:')) for x in calls),'network request')
    ctx.close()
    print('PASS portable payment, offline EN/FR, invalid evidence refused, paired =',bool(earlier),flush=True)


def archived(d, js, chromium):
    feed = d/'feed'
    feed.mkdir()
    source = HERE.parent/'seat-h7.zip'
    check(worker.sha(source.read_bytes())==H7,'archived ZIP')
    with ZipFile(source) as z:
        for name in ['profile.json',*(f'{h}.json' for h in range(1,8))]:
            (feed/name).write_bytes(z.read(name))
        lines = z.read('history.jsonl').splitlines()
        for i in range(1,8):
            wallet.write_json(feed/f'block-{i}.json',codec.loads(lines[i]))
    def head(h):
        return wallet.read_json(feed/f'{h}.json')
    def select(h):
        footer = dict(format='cryptogenesis.archive.end.v1',height=h,chain_id=head(h)['statement']['chain_id'],
                      tip=head(h)['statement']['block_id'])
        (feed/'history.jsonl').write_bytes(b'\n'.join([*lines[:h+1],codec.canonical(footer)])+b'\n')
        wallet.write_json(feed/'head.json',head(h),replace=True)
    txs = {i:submission.transaction_id(codec.loads(lines[i])['body']['transactions'][0]) for i in (4,5,6,7)}
    t = head(7)['statement']['issued_at']+3
    def deny(*args,**kw):
        raise RuntimeError('signer forbidden')
    select(4)
    with ExitStack() as stack:
        for cls, name in ((crypto.OpenSSLCrypto,'generate'),(crypto.OpenSSLCrypto,'sign'),(StandardCrypto,'sign')):
            stack.enter_context(patch.object(cls,name,deny))
        stack.enter_context(patch('time.time',return_value=t))
        srv = stack.enter_context(servers(d,feed,js,'0'*64))
        local, ingress, site, gateway, pins, leaf1, leaf2, ctx2, restart = srv
        for path in ('/round/0','/round/-1','/round/01','/round/1?x','/round/1/key'):
            check(packet(gateway,leaf1,path)[0]==404,'round namespace')
        check(packet(gateway,leaf1,'/round/5')[0]==400,'unwitnessed round')
        check(packet(gateway,leaf1,'/admin')[0]==404 and packet(gateway,leaf1,'/profile')[0]==200,'routes')
        check(packet(gateway,leaf1,'/fund',method='POST',origin='https://wrong.invalid',data=b'{}')[0]==403,'CORS')
        try:
            check(packet(gateway,leaf1,'/send',method='POST',origin=site,data=b'x'*131073)[0]==400,'body cap')
        except (ConnectionError,ssl.SSLError):
            pass  # permitted early close before consuming an oversized request
        check(packet(gateway,leaf1,'/head')[0]==200,'service after refusal')
        check(codec.loads(packet(gateway,leaf1,'/availability')[1])['faucet']=='paused','read-only status')
        pw = stack.enter_context(sync_playwright())
        browser = pw.chromium.launch(executable_path=chromium,args=['--ignore-certificate-errors-spki-list='+','.join(pins)])
        stack.callback(browser.close)
        def page(fr=False):
            p = browser.new_page(viewport={'width':390 if fr else 1340,'height':844},is_mobile=fr,has_touch=fr)
            p.set_default_timeout(45000)
            p.clock.set_fixed_time(datetime.fromtimestamp(t,timezone.utc))
            return p
        def open_receipt(p,h,fr=False,refuse=False):
            p.goto('about:blank')
            p.goto(site+('/fr.html#' if fr else '/index.html#')+txs[h])
            p.wait_for_function("""() => !document.querySelector('#receipt').hidden ||
              /Could not verify|Vérification impossible/.test(document.querySelector('#state').textContent)""")
            check(p.is_visible('#receipt')!=refuse, (h,refuse,p.inner_text('#state')))
            if not refuse:
                p.click("#expand")
                check(txs[h] in p.inner_text('#block') and p.evaluate('document.body.scrollWidth<=innerWidth'),'receipt')
                check(('validator-3 → validator-4' in p.inner_text('#block')) == (local.backend.chain.height>=5),'transition')
                if h==5:
                    check('siège' in p.inner_text('#result') if fr else 'seat' in p.inner_text('#result'),'handover label')
        en = page()
        open_receipt(en,4)
        early = save_payment(en,d/'early')
        first = packet(gateway,leaf1,'/proof/'+txs[4])[1]
        binding = d/'binding/binding.json'
        verifier = worker.Backend(feed,d/'audit',None,binding,worker.sha(binding.read_bytes()),
                                  init=True,read_only=True)
        select(5)
        fr = page(True)
        open_receipt(fr,5,True)
        select(6)
        open_receipt(fr,6,True)
        different = save_payment(fr,d/'different')
        select(7)
        verifier.refresh()
        for h in (4,5,6,7):
            proof = verifier.request('/proof/'+txs[h],b'')
            check(proof['packet']['checkpoint']==head(h), 'catch-up missed an intermediate checkpoint')
        verifier.lock.close()
        print('PASS single h4 to h7 catch-up with all intermediate proofs')
        open_receipt(en,4)
        check('#4' in en.inner_text('#trust'),'lost h4 checkpoint across reload')
        print('PASS archived h4 → h5 → h6 → h7 · older wallet advanced, both languages',flush=True)
        restart()
        ingress.context = ctx2
        open_receipt(en,4)
        save_payment(en,d/'later')
        offline(browser,d/'later',txs[4],early,different)
        check(packet(gateway,leaf2,'/proof/'+txs[4])[1] == first,'rotation changed receipt')
        try:
            packet(gateway,leaf1,'/head')
        except ssl.SSLCertVerificationError:
            pass
        else:
            raise RuntimeError('old certificate still served')
        for h in (4,5,6,7):
            open_receipt(fr,h,True)
        print('PASS worker reopen, new TLS leaf and unchanged h4 bytes',flush=True)
        # The same-origin disk cache is an untrusted source. A corrupt
        # signature must fail closed and leave the signed floor intact.
        before = en.evaluate("""() => localStorage.getItem(Object.keys(localStorage)
            .find(k=>k.startsWith('sovereign-test:head:')))""")
        en.evaluate("""() => new Promise((resolve,reject)=>{
            const req=indexedDB.open('sovereign-test:certified-pages:v1')
            req.onerror=()=>reject(req.error)
            req.onsuccess=()=>{
                const db=req.result, tx=db.transaction('pages','readwrite')
                const cursor=tx.objectStore('pages').openCursor()
                cursor.onsuccess=()=>{
                    const row=cursor.result
                    if(!row){reject(Error('missing cached page'));return}
                    const blocks=JSON.parse(row.value)
                    blocks[0].certificate={}
                    row.update(JSON.stringify(blocks))
                }
                tx.oncomplete=()=>{db.close();resolve()}
                tx.onabort=()=>reject(tx.error)
            }
        })""")
        open_receipt(en,4,refuse=True)
        check(before and en.evaluate("""() => localStorage.getItem(Object.keys(localStorage)
            .find(k=>k.startsWith('sovereign-test:head:')))""")==before,'floor changed')
        open_receipt(en,4)
        print('PASS untrusted cached quorum refused, floor preserved, missing page recovered')
        en.route('**/head',lambda r:r.fulfill(json=head(4),headers={'Access-Control-Allow-Origin':site}))
        open_receipt(en,4,refuse=True)
        en.unroute('**/head')
        en.route('**/anchor',lambda r:r.fulfill(json=head(4),headers={'Access-Control-Allow-Origin':site}))
        open_receipt(en,4,refuse=True)
        en.unroute('**/anchor')
        for what in ['missing','retired','branch']:
            def tamper(route):
                status, blocks = packet(gateway,leaf2,'/bodies/7/3?certified=1')
                check(status==200,'body fixture')
                blocks = codec.loads(blocks)
                if what=='missing':
                    blocks.pop()
                elif what=='retired':
                    blocks[1]['certificate'] = codec.loads(lines[4])['certificate']
                else:
                    blocks[-1]['body']['parent_hash'] = head(1)['statement']['block_id']
                route.fulfill(json=blocks,headers={'Access-Control-Allow-Origin':site})
            en.route('**/bodies/7/**',tamper)
            open_receipt(en,6,refuse=True)
            en.unroute('**/bodies/7/**')
        # Speed up only the retry timer here. test_long_history.py uses
        # real wall time and the actual 160/IP limit on both TLS paths.
        limited = page()
        limited.add_init_script("""{
          const original = window.setTimeout
          window.setTimeout = (fn, ms, ...args) => original(fn, ms===61000 ? 1 : ms, ...args)
        }""")
        attempts = []
        def once(route):
            attempts.append(route.request.url)
            if len(attempts)==1:
                route.fulfill(status=429,headers={'Access-Control-Allow-Origin':site})
            else:
                route.continue_()
        limited.route('**/bodies/7/**',once)
        open_receipt(limited,4)
        check(len(attempts)==2 and attempts[0]==attempts[1], 'wrong read retry')
        limited.unroute('**/bodies/7/**')
        attempts.clear()
        def always(route):
            attempts.append(route.request.url)
            route.fulfill(status=429,headers={'Access-Control-Allow-Origin':site})
        limited.route('**/bodies/7/**',always)
        limited.reload()
        limited.get_by_text('Service limit reached.',exact=False).wait_for()
        check(len(attempts)==2 and not limited.is_visible('#receipt'), 'retry limit')
        limited.clock.set_fixed_time(datetime.fromtimestamp(head(7)['statement']['valid_until']-30,timezone.utc))
        attempts.clear()
        limited.goto('about:blank')
        open_receipt(limited,4,refuse=True)
        check(len(attempts)==1, 'waited beyond expiry')
        print('PASS single identical page retry, persistent limit and expiry refused')
        expired = page()
        expired.clock.set_fixed_time(datetime.fromtimestamp(t+3700,timezone.utc))
        open_receipt(expired,4,refuse=True)
        select(4)
        check(packet(gateway,leaf2,'/head')[0]!=200,'worker rollback')
        select(7)
        open_receipt(en,7)
        en.evaluate("localStorage.setItem(Object.keys(localStorage).find(k=>k.startsWith('sovereign-test:head:')), '{}')")
        open_receipt(en,7,refuse=True)
        (d/'state/retained/5.json').unlink()
        try:
            restart()
        except (ValueError, OSError):
            pass
        else:
            raise RuntimeError('missing retained receipt')
        print('PASS missing retained original refused on cold start')
        print('PASS stale signed head, missing transition, retired signer, branch, expiry, worker rollback, corrupt storage refused')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('js',type=Path)
    p.add_argument('--chromium')
    args = p.parse_args()
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        archived(Path(tmp), args.js, args.chromium)
