"""Exercise the two exact static site journeys using the enrolled Chromium."""
from functools import partial
from hashlib import file_digest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
BROWSER = Path('/workspace/scratch/1b07bc1d5923/issue73-render-evidence.TrOGQ3Tn')
LOCALES = {'en': ('index.html', 'fr.html', 'docs.html', 'worldwide.html', 'Build'),
           'fr': ('fr.html', 'index.html', 'docs-fr.html', 'worldwide-fr.html', 'Développer')}
WIDTHS = (320, 390, 768, 1024, 1440)
AXE = """async () => (await axe.run({
    runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}
})).violations.map(({id, impact, nodes}) => ({id, impact, targets: nodes.map(n => n.target)}))"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, _text, *_args):
        pass


def digest(path):
    with Path(path).open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def static_observations(page):
    return page.evaluate("""() => {
      const section = document.querySelector('#build-on-sovereign');
      const cards = [...section.querySelectorAll('article')];
      const ids = [...document.querySelectorAll('[id]')].map(n => n.id);
      const horizontal = el => {
          const {left, right} = el.getBoundingClientRect();
          return left < -1 || right > innerWidth + 1 || el.scrollWidth > el.clientWidth + 1;
      };
      const detached = [...section.querySelectorAll('a[href^="#"]')].filter(a => !document.getElementById(a.hash.slice(1)));
      return {scroll_width: document.documentElement.scrollWidth, viewport: innerWidth,
              lang: document.documentElement.lang, headings: document.querySelectorAll('h1').length,
              title: section.querySelector('h2').textContent, duplicates: ids.length - new Set(ids).size,
              forms_or_scripts: document.querySelectorAll('input, textarea, form, script, iframe, object, embed').length,
              csp: document.querySelector('meta[http-equiv="Content-Security-Policy"]').content,
              horizontal_overflow: [...cards, ...document.querySelectorAll('header nav a')].filter(horizontal).map(c => c.id || c.textContent),
              unresolved_internal_links: detached.map(a => a.getAttribute('href')),
              routes: cards.map(card => ({id: card.id, title: card.querySelector('h3').textContent,
                status: card.querySelector('.vision-index').textContent,
                links: [...card.querySelectorAll('a')].map(a => ({name: a.textContent.trim(), href: a.getAttribute('href')}))}))};
    }""")


def keyboard_path(page):
    page.keyboard.press('Tab')
    assert page.evaluate('document.activeElement.hash') == '#main'
    assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle !== 'none'")
    page.keyboard.press('Enter')
    assert urlsplit(page.url).fragment == 'main'
    page.keyboard.press('Tab')
    assert page.evaluate("document.querySelector('main').contains(document.activeElement)")
    for _ in range(10):
        if page.evaluate('document.activeElement.hash') == '#build-on-sovereign':
            break
        page.keyboard.press('Tab')
    else:
        raise ValueError('Build link inaccessible after the hero skip')
    page.keyboard.press('Enter')
    assert urlsplit(page.url).fragment == 'build-on-sovereign'
    expected = page.locator('#build-on-sovereign a').evaluate_all("links => links.map(a => a.href)")
    focused = []
    for _ in expected:
        page.keyboard.press('Tab')
        assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle !== 'none'")
        focused.append(page.evaluate('document.activeElement.href'))
    assert focused == expected, 'Build links are not traversed in DOM order'
    return len(focused)


def execute(site, baseline, output):
    web = output / 'web'
    web.mkdir()
    (web / 'CRYPTOGENESIS').symlink_to(site, target_is_directory=True)
    (web / 'canonical').symlink_to(baseline, target_is_directory=True)
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(web)))
    Thread(target=server.serve_forever, daemon=True).start()
    host = f'http://127.0.0.1:{server.server_port}'
    origin = host + '/CRYPTOGENESIS/'
    observations = {'views': [], 'journeys': [], 'failures': []}
    browser_path = (BROWSER / 'browser-path.txt').read_text().strip()
    try:
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=browser_path, headless=True, args=['--no-sandbox'])
            observations['browser'] = browser.version
            for width in WIDTHS:
                prod = browser.new_context(viewport={'width': width, 'height': 850}, reduced_motion='reduce')
                audit = browser.new_context(viewport={'width': width, 'height': 850}, reduced_motion='reduce', bypass_csp=True)
                for lang, (name, *_rest) in LOCALES.items():
                    page = prod.new_page()
                    requests = []
                    page.on('request', lambda req: requests.append((req.method, req.url)))
                    response = page.goto(origin + name, wait_until='networkidle')
                    assert response.status == 200
                    observation = static_observations(page)
                    assert observation['lang'] == lang and observation['headings'] == 1
                    assert observation['duplicates'] == observation['forms_or_scripts'] == 0
                    assert "default-src 'none'" in observation['csp'] and "form-action 'none'" in observation['csp']
                    assert all(method == 'GET' and url.startswith(origin) for method, url in requests)
                    assert observation['scroll_width'] == width, (lang, width, observation)
                    assert not observation['horizontal_overflow'] and not observation['unresolved_internal_links'], observation
                    assert len(observation['routes']) == 8
                    assert all(len(row['links']) == 2 and row['status'] for row in observation['routes'])
                    observation['static_requests'] = sorted({url[len(origin):] for _method, url in requests})
                    if width in (390, 1440):
                        page.locator('header nav a[href="#build-on-sovereign"]').click()
                        page.screenshot(path=output / f'{lang}-{width}.png', animations='disabled')
                    page.close()
                    probe = audit.new_page()
                    axe = {}
                    for version, base in [('candidate', origin), ('canonical', host + '/canonical/')]:
                        assert probe.goto(base + name).status == 200
                        probe.add_script_tag(path=BROWSER / 'node_modules/axe-core/axe.min.js')
                        axe[version] = probe.evaluate(AXE)
                    probe.close()
                    observation['width'] = width
                    observation['axe'] = axe
                    if axe['candidate'] != axe['canonical'] or axe['candidate']:
                        observations['failures'].append({'lang': lang, 'width': width, 'axe': axe})
                    observations['views'].append(observation)
                audit.close()
                prod.close()

            for lang, (page_name, switch, docs, hub, _label) in LOCALES.items():
                phone = browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True,
                                            reduced_motion='reduce', accept_downloads=True, locale=lang)
                page = phone.new_page()
                page.goto(origin + page_name)
                key_count = keyboard_path(page)
                for selector in ('header nav', '.vision-hero', '#get-started'):
                    page.goto(origin + page_name)
                    page.locator(f'{selector} a[href="#build-on-sovereign"]').click()
                    assert urlsplit(page.url).fragment == 'build-on-sovereign'
                page.locator(f'#build-path-2 a[href="{docs}"]').click()
                assert page.locator('main h1').is_visible() and urlsplit(page.url).path.endswith('/' + docs)
                page.goto(origin + page_name + '#build-on-sovereign')
                page.locator('#build-path-7 a[href="#archive"]').click()
                assert urlsplit(page.url).fragment == 'archive'
                archive_heading = page.locator('#archive [id=title]').inner_text()
                page.locator(f'header nav a[href="{switch}"]').click()
                assert page.locator('html').get_attribute('lang') != lang
                page.goto(origin + page_name + '#build-on-sovereign')
                page.locator(f'#build-path-6 a[href="{hub}"]').click()
                assert page.locator('main h1').is_visible() and urlsplit(page.url).path.endswith('/' + hub)
                with page.expect_download() as download:
                    page.locator('a[href="worldwide-operator-kit.zip"]').first.click()
                assert download.value.suggested_filename == 'worldwide-operator-kit.zip'
                kit_hash = digest(download.value.path())
                assert kit_hash == digest(site / 'worldwide-operator-kit.zip') == digest(baseline / 'worldwide-operator-kit.zip')
                observations['journeys'].append({'lang': lang, 'keyboard_links': key_count, 'entry_routes': 3,
                    'technical_docs': docs, 'archive_heading': archive_heading, 'language_switch': switch,
                    'operator_kit_from_mobile': kit_hash})
                phone.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        with (output / 'browser-receipt.json').open('x') as file:
            json.dump(observations, file, ensure_ascii=False, indent=2)
            file.write('\n')
    print(f"Verified {len(observations['views'])} responsive views and both keyboard and download journeys")
    if observations['failures']:
        raise ValueError(f"Accessibility findings in {len(observations['failures'])} views")


if __name__ == '__main__':
    paths = [Path(value).resolve() for value in sys.argv[1:]]
    execute(*paths)
