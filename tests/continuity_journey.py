"""Run on a staged tree. Uses local Chromium, no public ingress or wallet."""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import sys

from playwright.sync_api import sync_playwright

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
    with p.expect_download() as download:
        p.click('#sharebox a[download]')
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
