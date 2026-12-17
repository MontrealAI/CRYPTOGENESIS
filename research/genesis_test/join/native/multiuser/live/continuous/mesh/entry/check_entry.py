"""Offline test using generated Explorer pages. No server, publication or network probe."""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from entry import ISSUES, PAGES, STYLESHEET, project

# Reserved, non-routable parser fixture only. Never a site setting.
MANIFEST, TRUST = b'fixture manifest', b'fixture trust'
DEMO = dict(scope='community-test-payments-approved', url='https://viewer.invalid/?net='+sha256(TRUST).hexdigest(),
            manifest_sha256=sha256(MANIFEST).hexdigest(), decision=ISSUES+'184#issuecomment-1', evidence=ISSUES+'188#issuecomment-1')
ROOT = Path(sys.argv[1])
SOURCE = {n: (ROOT/n).read_bytes() for n in (*PAGES, STYLESHEET)}


def fixture(**keys):
    raw = json.dumps({**DEMO, **keys}).encode()
    return raw, sha256(raw).hexdigest(), MANIFEST, TRUST


class Links(HTMLParser):
    def __init__(self, data):
        super().__init__()
        self.links, self.ids = [], []
        self.feed(data.decode())

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k == 'href':
                self.links.append(v)
            if k == 'id':
                self.ids.append(v)


class Entry(unittest.TestCase):
    def test_projection(self):
        for params in [(), fixture()]:
            out = project(SOURCE, *params)
            self.assertEqual(set(out), set(SOURCE))
            self.assertTrue(out[STYLESHEET].startswith(SOURCE[STYLESHEET]))
            for name, lang in PAGES.items():
                page, old = out[name], SOURCE[name]
                links, before = Links(page), Links(old)
                extras = links.links.copy()
                extras.remove('#community-test')
                added = DEMO['url'] if params else '#test-room'
                extras.pop(len(extras)-1-extras[::-1].index(added))
                self.assertEqual(extras, before.links)
                self.assertEqual(len(links.ids), len(set(links.ids)))
                self.assertEqual(set(links.ids)-set(before.ids), {'community-test', 'community-title'})
                self.assertTrue(set(before.ids) <= set(links.ids))
                start = old.index(b'<section id="test-room"')
                self.assertTrue(page.endswith(old[start:]))
                self.assertIn(b'#receipt/', page[start:])
                self.assertEqual(page.count(b'<script'), old.count(b'<script'))
                self.assertEqual(page.count(b'/?net='), int(bool(params)))
                panel = page.decode().split('<section id="community-test"', 1)[1].split('</section>', 1)[0]
                self.assertIn('no monetary value' if lang=='en' else 'aucune valeur monétaire', panel)
                self.assertNotIn('href="https:', panel if not params else panel.replace(DEMO['url'],''))
                closed = 'Public access is closed.' if lang=='en' else 'L’accès public est fermé.'
                self.assertEqual(page.count(closed.encode()), int(not params))
                self.assertEqual(old, (ROOT/name).read_bytes())
            self.assertRaises(ValueError, project, out)

    def test_record(self):
        raw, pin, manifest, trust = fixture()
        for args in [(raw, '0'*64, manifest, trust), (raw, pin, manifest, b'wrong'),
                     (raw, pin, b'wrong', trust), (raw, pin), (None, pin)]:
            self.assertRaises(ValueError, project, SOURCE, *args)
        repeated = b'{"scope":"HOLD",' + raw[1:]
        self.assertRaises(ValueError, project, SOURCE, repeated, sha256(repeated).hexdigest(), manifest, trust)
        for changes in [dict(scope='HOLD'), dict(decision=DEMO['evidence']), dict(evidence=''),
                        dict(url='http://viewer.invalid'), dict(url=DEMO['url']+'&extra=1'),
                        dict(url=DEMO['url']+'#receipt/'), dict(url=DEMO['url'].replace('viewer','x@viewer')),
                        dict(manifest_sha256=None), dict(other='unknown')]:
            self.assertRaises(ValueError, project, SOURCE, *fixture(**changes))


def layout(chrome):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome)
        try:
            print('Offline Chromium', browser.version)
            for params in [(), fixture()]:
                out = project(SOURCE, *params)
                ctx = browser.new_context(service_workers='block', offline=True)
                page = ctx.new_page()
                page.route('http*://**/*', lambda r: r.abort())
                for name in PAGES:
                    # Exercise the exact CSP and files via a private scratch copy.
                    with TemporaryDirectory() as tmp:
                        d = Path(tmp).resolve()
                        for f in (name, STYLESHEET, 'style.css', 'ecosystem/gateway.css',
                                  'genesis/genesis-dawn-720.webp', 'genesis/genesis-dawn-1024.webp',
                                  'genesis/genesis-dawn.webp'):
                            (d/f).parent.mkdir(parents=True, exist_ok=True)
                            (d/f).write_bytes(out[f] if f in out else (ROOT/f).read_bytes())
                        page.goto((d/name).as_uri())
                        for w in [320,390,768,1280]:
                            page.set_viewport_size(dict(width=w,height=820))
                            page.locator('a[href="#community-test"]').click()
                            assert page.url.endswith('#community-test')
                            assert page.locator('#community-test').evaluate("""p => {
                                const box=p.querySelector('a').getBoundingClientRect()
                                return getComputedStyle(p).display==='grid' && p.scrollWidth<=p.clientWidth &&
                                  [...p.querySelectorAll('li, h2, p, a')].every(e=>e.scrollWidth<=e.clientWidth+1)
                                  && box.height>=44 && box.left>=0 && box.right<=innerWidth &&
                                  p.querySelectorAll('li').length===5
                            }"""), (name,w)
                            page.locator('#community-test a').focus()
                            assert page.locator('#community-test a:focus').count()==1
                            assert page.locator('#test-room a[href*="#receipt/"]').count()==1
                            assert not page.locator('#community-test script').count()
                        print('handoff fixture' if params else 'closed', name, '320 390 768 1280 OK')
                ctx.close()
        finally:
            browser.close()


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    for name in PAGES:
        print(name, sha256(SOURCE[name]).hexdigest(), len(Links(SOURCE[name]).links), 'original hrefs')
    if not unittest.main(argv=[sys.argv[0]], exit=False, verbosity=2).result.wasSuccessful():
        sys.exit(1)
    if len(sys.argv)>2:
        layout(sys.argv[2])
