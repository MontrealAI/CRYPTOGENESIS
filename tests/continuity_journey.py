"""Run on a staged tree. Uses local Chromium, no public ingress or wallet."""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
from tempfile import TemporaryDirectory
from time import monotonic
from zipfile import ZipFile, ZipInfo
import os
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docs.continuity.source import mirror

PROOF = 'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip'
DIGEST = '78ed3156dccd6386db92c3797131355d38e241d548aa7cbc1fb49fa9bbc5f151'


class Server(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def state(p, name):
    p.wait_for_selector(f'#result[data-state="{name}"]')
    if name != 'verified':
        assert p.locator('#sharebox').is_hidden()
        assert p.locator('#readback').is_hidden()


def portable(browser, page, lang, width):
    # One fresh offline context sees local files only. No site cache or relay.
    with TemporaryDirectory() as folder:
        root = Path(folder)
        paths = {}
        page.click('#sharebox a[href="#portable"]')
        for name in ('SOVEREIGN-TEST-h1.json', 'SOVEREIGN-TEST-h7-v1.zip', 'SOVEREIGN-Verify-h7-v1.html'):
            with page.expect_download() as download:
                page.click(f'#portable a[href="{name}"]')
            download.value.save_as(root/name)
            paths[name] = root/name
        anchor, proof, verifier = paths.values()
        page.click('#mirror summary')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        with page.expect_download() as download:
            page.click(f'#mirror a[href="{mirror.CAR}"]')
        car = download.value.path().read_bytes()
        recovered = mirror.restore(car, 'bafybeihprdjdsgj22ygveqou3wcwcs74gx3wbeqb542j2q4spr3lbi27ym')
        assert recovered == {mirror.PROOF:proof.read_bytes()}
        proof.unlink()
        proof.write_bytes(recovered[mirror.PROOF])
        context = browser.new_context(offline=True, locale=lang, viewport=dict(width=width, height=820),
                                      is_mobile=width < 600, has_touch=width < 600)
        p = context.new_page()
        requests = []
        context.on('request', lambda r: requests.append(r.url))
        p.goto(verifier.as_uri())
        assert p.locator('html').get_attribute('lang') == lang
        assert p.is_disabled('#verify')
        p.set_input_files('#proof', proof)
        assert p.is_disabled('#verify')
        p.set_input_files('#anchor', anchor)
        start = monotonic()
        p.click('#verify')
        p.wait_for_selector('#state[data-state="verified"]')
        elapsed = monotonic()-start
        assert 'fc13629f2dbd86eabc61386ef9393e9c2ef85c71dab9333a78cbb8f7e6db76da' in p.inner_text('#receipt')
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        print(lang, width, 'offline historical verification seconds', round(elapsed, 3), flush=True)

        def refuse(control, path):
            with p.expect_file_chooser() as chooser:
                p.click(control)
            assert p.is_hidden('#receipt') and p.is_disabled('#verify')
            chooser.value.set_files(path)
            assert p.is_hidden('#receipt') and p.get_attribute('#state', 'data-state') == 'unchecked'
            p.click('#verify')
            p.wait_for_selector('#state[data-state="failed"]')
            assert p.is_hidden('#receipt')

        bad = root/'wrong.json'
        bad.write_bytes(anchor.read_bytes()[:-1]+b'!')
        refuse('#anchor', bad)
        p.set_input_files('#anchor', anchor)
        broken = root/'wrong.zip'
        raw = proof.read_bytes()
        broken.write_bytes(raw[:-10])
        refuse('#proof', broken)
        broken.write_bytes(raw[:10000]+bytes([raw[10000]^1])+raw[10001:])
        refuse('#proof', broken)
        # Recompute the ZIP CRC and sizes for each modified manifest.
        with ZipFile(proof) as z:
            members = {name: z.read(name) for name in z.namelist()}
            assert '1.json' not in members
            assert all(name.endswith(('.json', '.jsonl')) for name in members)
        manifest = json.loads(members['manifest.json'])
        for key, value in [('chain', '0'*len(manifest['chain'])), ('schema', 'sovereign.test.receipt.v2')]:
            with ZipFile(broken, 'w') as z:
                for name, data in members.items():
                    if name == 'manifest.json':
                        data = json.dumps({**manifest, key:value}, separators=(',', ':'), sort_keys=True).encode()
                    item = ZipInfo(name)
                    item.create_system = 3
                    item.external_attr = 0o100644 << 16
                    z.writestr(item, data)
            assert broken.stat().st_size == proof.stat().st_size
            refuse('#proof', broken)
        with ZipFile(broken, 'w') as z:
            for name, data in members.items():
                if name != 'change.json':
                    z.writestr(name, data)
        refuse('#proof', broken)
        p.set_input_files('#proof', proof)
        p.click('#verify')
        p.wait_for_selector('#state[data-state="verified"]')
        with p.expect_file_chooser() as chooser:
            p.click('#proof')
        chooser.value.set_files([])
        assert p.is_hidden('#receipt') and p.is_disabled('#verify')
        assert all(url.startswith(('file:', 'blob:')) for url in requests)
        context.close()


def journey(browser, base, home, lang, width):
    context = browser.new_context(viewport=dict(width=width, height=820), is_mobile=width < 600,
                                  has_touch=width < 600, reduced_motion='reduce',
                                  permissions=['clipboard-write', 'clipboard-read'])
    p = context.new_page()
    p.goto(base + home)
    requests = []
    context.on('request', lambda r: requests.append((r.method, r.url)))
    p.locator(f'a[href="continuity/{home}"]').first.click()
    p.wait_for_url(base + 'continuity/' + home)
    assert p.locator('html').get_attribute('lang') == lang
    state(p, 'unchecked')
    assert not any(url.endswith(PROOF) for _, url in requests)
    assert p.locator('#pay a, #pay button').count() == 0
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    p.keyboard.press('Tab')
    assert p.locator('.skip').evaluate('e => document.activeElement===e')
    p.keyboard.press('Enter')
    assert p.locator('#verify').evaluate('e => document.activeElement===e')
    p.keyboard.press('Enter')
    state(p, 'verified')
    assert p.locator('#sharebox').is_visible()
    for answer in ('ledger', 'live', 'scope'):
        p.click(f'[data-choice="{answer}"]')
        assert p.locator('#answer').get_attribute('data-correct') == str(answer == 'scope').lower()
    p.click('#copy')
    permanent = base + f'continuity/wallet-node-r2-h7-{lang}.html#receipt'
    assert p.evaluate('navigator.clipboard.readText()') == permanent
    portable(browser, p, lang, width)
    with p.expect_download() as download:
        p.click(f'a[download][href="{PROOF}"]')
    saved = download.value.path()
    assert sha256(saved.read_bytes()).hexdigest() == DIGEST
    p.goto(permanent)
    state(p, 'unchecked')
    p.locator('#saved').set_input_files(saved)
    state(p, 'verified')
    raw = bytearray(saved.read_bytes())
    raw[len(raw)//2] ^= 1
    p.locator('#saved').set_input_files(dict(name=PROOF, mimeType='application/zip', buffer=bytes(raw)))
    state(p, 'failed')
    assert p.locator('#health dt').count()==4 and p.locator('#health dd span').count()==4
    p.click('#help summary')
    p.click('#copy-report')
    report=json.loads(p.evaluate('navigator.clipboard.readText()'))
    assert report==dict(build='continuity-h7-v1.1',stage='receipt',code='UNVERIFIED')
    p.select_option('#where',index=4)
    assert json.loads(p.inner_text('#preview'))==dict(report,stage='discovery',code='HELP')
    assert p.locator('#help a').get_attribute('href')=='https://github.com/MontrealAI/CRYPTOGENESIS/issues/184'
    if width==1280 and lang=='en':
        with p.expect_download() as kit:
            p.click('#download-node')
        assert sha256(kit.value.path().read_bytes()).hexdigest()=='5b67a87ac725fa5f40ba2fdde3d37d629cc8c2943517ce9a917f9d1085d01bbb'
    p.locator('#node details').first.locator('summary').click()
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert all(method == 'GET' and url.startswith(base) for method, url in requests)
    p.click('footer a')
    p.click('#verify')
    p.wait_for_selector('#result[data-state="verified"]')
    print(lang, width, 'browser check, feedback, saved proof, corruption refusal, earlier archive OK', flush=True)
    context.close()


def interrupted(browser, base):
    p = browser.new_page()
    p.goto(base + 'continuity/index.html?unrelated=ignored')
    p.context.route('**/' + PROOF, lambda route: route.fulfill(status=404))
    p.click('#verify')
    state(p, 'failed')
    p.context.unroute('**/' + PROOF)
    p.context.route('**/check-h7.js', lambda route: route.fulfill(content_type='application/javascript',
                                                                body='self.onmessage = () => {}'))
    p.click('#verify')
    p.get_by_text("Still checking", exact=False).wait_for()
    state(p, 'checking')
    p.click('#verify')
    state(p, 'unchecked')
    p.context.unroute('**/check-h7.js')
    p.context.route('**/check-h7.js', lambda route: route.abort())
    p.click('#verify')
    state(p, 'failed')
    p.context.unroute('**/check-h7.js')
    p.click('#verify')
    state(p, 'verified')
    assert '?' not in p.locator('#permanent').evaluate('e=>e.href')
    print('Missing archive, slow check, cancellation, missing verifier, clean retry OK')
    p.context.close()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Enable assertions')
    root = Path(sys.argv[1]).resolve(strict=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Server, directory=root)) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'))
        print('Chromium', browser.version)
        for width in (1280, 360):
            for home, lang in [('index.html', 'en'), ('fr.html', 'fr')]:
                journey(browser, base, home, lang, width)
        interrupted(browser, base)
        browser.close()
        server.shutdown()
