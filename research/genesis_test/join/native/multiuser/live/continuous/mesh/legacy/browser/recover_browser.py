"""Local synthetic TEST only. New temporary chain, no third-party endpoints or accounts."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import inspect
import json
import lzma
import mimetypes
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from network import Network
from port import certified_time
from proof_mirror import cid, local, raw, require
from proofs import receipt, message, current, respond, restore
from recognition import account, challenge, grant, portal, reserve, REWARD
from trial import post, offline, mesh
from wallet_test_client import expect_refusal

LEGACY = Path(inspect.getfile(Network)).resolve().parent
ORIGIN = 'https://legacy-test.invalid'


def assets(kit):
    manifest = (LEGACY / '../../../window/evidence/kit.json').read_bytes()
    require(sha256(manifest).hexdigest() == 'bec05dc23c757dad568f7dce838163ac6cc56dd7ec90b2737136a4a9c9c801ff',
            'Browser manifest differs from #204')
    result = {}
    for path, digest in json.loads(manifest).items():
        data = (kit / path).read_bytes()
        require(sha256(data).hexdigest() == digest, 'Changed kit member ' + path)
        if path.startswith('py/') or path in {'worker.js', 'port.py', 'strict.py', 'pq.js', 'core.zip',
                                             'journal.js', 'mesh.js', 'runtime.js'}:
            result[path] = data
    # Reuse the exact native and recognition checks, without importing the signer or web listener.
    helpers = (require, raw, cid, account, grant, challenge, message, current, receipt)
    field = [f'REWARD = {REWARD}', *(inspect.getsource(f) for f in helpers),
             (HERE / 'holder.py').read_text()]
    result['field.py'] = '\n'.join(field).encode()
    for path in ('app.js', 'index.html'):
        result[path] = (HERE / path).read_bytes()
    return result


class Gateway:
    def __init__(self, net, files):
        self.net = net
        self.files = files
        self.record = self.port = None
        self.db = Path('claims.db')
        self.store = Path('survivor')
        self.witnesses = {}
        self.reads = {}
        self.posts = []

    def admit(self, body):
        return reserve(self.db, self.net.bank, self.record, body)

    def update(self, path, req):
        height = self.net.anchor['height']
        self.posts.append(path)
        if path == 'eligibility' and height == 1 and self.record is None and self.port:
            require(set(req) == {'holder'} and len(bytes.fromhex(req['holder'])) == 32, 'Holder')
            self.record = dict(chain=self.net.anchor['pins']['chain'], slot=secrets.token_hex(32), **req)
            return self.record
        if path == 'claim' and self.port and height == 1 and self.record:
            require(set(req) == {'body', 'proof', 'recognition'}, 'Grant fields')
            post(self.port, dict(req, recognition='00' * 64), 409)
            with ThreadPoolExecutor(2) as clients:
                first, second = clients.map(lambda _: post(self.port, req), range(2))
            require(first == second, 'Conflicting reservations')
            self.net.certify(first)
            require(post(self.port, req) == first, 'Lost confirmation')
            expect_refusal(lambda: certified_time.preview_at_head(self.net.bank.current, [first]))
            return {'submitted': True}
        if path == 'witness' and height in (2, 3, 4):
            require(set(req) == {'nonce'} and len(bytes.fromhex(req['nonce'])) == 32, 'Challenge')
            response = respond(self.net.bank, self.net.anchor, req['nonce'])
            self.witnesses[height] = dict(req, answer=response)
            return response
        if path == 'transfer' and self.port is None and height == 3:
            require(set(req) == {'body', 'signatures', 'proof', 'approvals'} and req['body']['kind'] == 'transfer'
                    and req['body']['payload'] == dict(to='bob', amount=5, fee=9), 'Unexpected transfer')
            self.net.certify(req)
            expect_refusal(lambda: certified_time.preview_at_head(self.net.bank.current, [req]))
            self.final_path = mesh(self.net.anchor, True)
            self.store = Path('final-reader')
            return {'submitted': True}
        raise ValueError('Unexpected API call')

    def route(self, route):
        try:
            self.fulfill(route)
        except Exception:
            route.abort()
            raise

    def fulfill(self, route):
        request = route.request
        u = urlsplit(request.url)
        require(f'{u.scheme}://{u.netloc}' == ORIGIN, 'External request refused')
        path = u.path.lstrip('/')
        mime = 'application/json'
        if request.method == 'POST':
            data = raw(self.update(path, request.post_data_json))
        elif request.method == 'GET' and path in self.files:
            data = self.files[path]
            mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
        elif request.method == 'GET' and path.startswith('ipfs/'):
            data = local(self.store, path[5:])
            key = self.store.name + '-' + str(self.net.anchor['height'])
            self.reads[key] = self.reads.get(key, 0) + 1
        elif request.method == 'GET' and path == 'pins':
            data = raw(self.net.anchor['pins'])
        elif request.method == 'GET' and path == 'head':
            data = raw({k: self.net.anchor[k] for k in ('height', 'root')})
        else:
            raise ValueError('Unexpected request')
        route.fulfill(body=data, content_type=mime, headers={'Cache-Control':'no-store'})


@contextmanager
def desktop(pw, gateway, cold):
    browser = pw.chromium.launch(executable_path=os.environ['CHROMIUM'], args=['--disable-gpu'])
    try:
        ctx = browser.new_context(locale='fr-CA' if cold else 'en-CA', service_workers='block',
                                  viewport={'width':390 if cold else 1100, 'height':850})
        ctx.route('**/*', gateway.route)
        page = ctx.new_page()
        page.set_default_timeout(120000)
        def fail(error):
            print(str(error)[:500], file=sys.stderr)
            raise ValueError('Unexpected browser error')
        page.on('pageerror', fail)
        page.goto(ORIGIN + '/index.html' + ('#restore' if cold else ''))
        page.wait_for_function('!document.querySelector("#action").disabled')
        require(page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Layout overflow')
        yield page, browser.version
    finally:
        browser.close()


def observation(page, height):
    page.wait_for_function(f'window.observation?.height === {height}')
    report = page.evaluate('window.observation')
    require(report['claim']['receipt'] in page.locator('#proof').text_content() and
            str(report['balance']) + ' TEST' in page.locator('#status').text_content() and
            page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Missing proof or balance')
    return report


def exercise(net, pw, files, out):
    gw = Gateway(net, files)
    net.certify(net.bank.pay('alice', 'bob', 1))
    password = secrets.token_urlsafe(32)
    backup = Path('fixture.json').resolve()
    with portal(gw.admit) as port:
        gw.port = port
        with desktop(pw, gw, False) as (page, version):
            page.locator('#phrase').fill(password)
            with page.expect_download() as event:
                page.get_by_role('button', name='Save encrypted backup').click()
            event.value.save_as(backup)
            require(net.bank.current.height == 1, 'Submission before backup')
            page.get_by_role('button', name='Claim 100 TEST').click()
            original = observation(page, 2)
            require(original['balance'] == 100, 'Grant balance')
    offline(port)
    gw.port = None
    gw.db.unlink()
    owner = account(gw.record)
    gw.record = None
    target = net.certify(net.bank.pay('alice', owner, 7))
    paths = mesh(target)
    gw.store = Path('relay')
    offline(port)
    with desktop(pw, gw, True) as (page, other):
        require(version == other, 'Browser version changed')
        button = page.get_by_role('button', name='Restaurer et vérifier')
        obj = json.loads(backup.read_bytes())
        require(set(obj) == {'format', 'iv', 'salt', 'box'} and len(obj['box']) == 96, 'Backup')
        bad = dict(obj, box=('1' if obj['box'][0]=='0' else '0') + obj['box'][1:])
        for bundle, phrase in ((obj, password + '!'), (bad, password)):
            page.locator('#file').set_input_files({'name':'test.json','mimeType':'application/json',
                                                   'buffer':raw(bundle)})
            page.locator('#phrase').fill(phrase)
            button.click()
            page.get_by_text('Vérifiez votre sauvegarde et votre phrase secrète.').wait_for()
            require(not page.locator('#proof').text_content() and 'relay-3' not in gw.reads,
                    'Incorrect backup reached proof retrieval')
        page.locator('#file').set_input_files(backup)
        page.locator('#phrase').fill(password)
        button.click()
        restored = observation(page, 3)
        require(restored['balance'] == 107 and restored['claim'] == original['claim'], 'Wrong holder')
        offline(port)
        page.get_by_role('button', name='Envoyer 5 TEST à Bob · Frais de 9 TEST').click()
        final = observation(page, 4)
    offline(port)
    doc, chain, rows = restore(gw.store, net.anchor)
    require(final['claim'] == original['claim'] and final['balance'] == 93 and final['account_nonce'] == 1
            and rows[-1]['accounts'][owner] == [93, 1] and rows[-1]['accounts']['fees'][0] == 41
            and final['tip'] == chain.tip and final['payment']['tx'] == rows[-1]['ids'][0]
            and final['payment']['settlement'] == rows[-1]['settlements'][0]
            and all(sum(v[0] for v in row['accounts'].values()) == 10000 for row in rows), 'Accounting')
    require(gw.posts == ['eligibility','claim','witness','witness','transfer','witness']
            and gw.reads == {'survivor-1':5, 'survivor-2':8, 'relay-3':11, 'final-reader-4':14},
            'Unexpected gateway traffic')
    archive = lzma.compress(raw(doc))
    proof = raw(gw.witnesses[3])
    report = dict(scope='synthetic TEST, loopback, intercepted browser HTTP, one Linux host',
                  browser=version, physical_field=False, anchor=net.anchor, claim=original['claim'],
                  current_at_recovery=dict(receipt=restored['claim'], balance=restored['balance'], height=3),
                  payment=dict(final['payment'], transport=gw.final_path), fees=41, total=10000,
                  paths=paths, archive_sha256=sha256(archive).hexdigest(),
                  live_proof_sha256=sha256(proof).hexdigest(),
                  browser_assets_sha256=sha256(raw({k: sha256(v).hexdigest() for k,v in files.items()})).hexdigest(),
                  browser_reads=gw.reads, browser_posts=gw.posts,
                  checks=['EN activation', 'pre-claim encrypted download', 'historical signature',
                          'duplicate admission returns identical envelope', 'claim replay refused',
                          'first browser and recognition listener stopped', 'reservation database removed',
                          'FR new browser process', 'wrong passphrase', 'altered backup',
                          'no account or receipt locator', 'old receipt unchanged', 'payment replay refused'])
    out.mkdir(mode=0o700)
    (out / 'result.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    (out / 'history.json.xz').write_bytes(archive)
    (out / 'head.json').write_bytes(proof)
    print('TEST only · verified browser recovery · 100 → 107 → 93 ·', net.anchor['root'])


if __name__ == '__main__':
    require(__debug__ and len(sys.argv) == 3, 'Usage: python recover_browser.py KIT NEW_EVIDENCE_DIR')
    files = assets(Path(sys.argv[1]))
    output = Path(sys.argv[2]).resolve()
    require(not output.exists(), 'Evidence directory must be new')
    os.umask(0o077)
    with TemporaryDirectory() as work, sync_playwright() as pw:
        os.chdir(work)
        net = Network()
        try:
            exercise(net, pw, files, output)
        finally:
            net.close()
