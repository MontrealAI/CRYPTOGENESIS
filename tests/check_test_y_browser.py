"""Exercise the actual TEST-Y reader using the runner's stock Chrome and ChromeDriver.

Run from the repository root after the corresponding byte-for-byte site check.
Only two fixed public-page roots are supported. No wallet or operator input.
"""
import argparse
from contextlib import contextmanager
from json import dumps, loads
from os import environ
from pathlib import Path
from shutil import which
import re
from subprocess import Popen, TimeoutExpired, STDOUT
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import build_opener, ProxyHandler, Request

ROOTS = {"staged": "http://127.0.0.1:8765/test-y/",
         "published": "https://montrealai.github.io/CRYPTOGENESIS/test-y/"}
LOST = "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0"
COLD = "d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a"


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def wait(read, description):
    deadline = monotonic() + 60
    while monotonic() < deadline:
        result = read()
        if result:
            return result
        sleep(0.2)
    raise RuntimeError("No browser confirmation for " + description)


@contextmanager
def chrome(width):
    # The driver chooses a free loopback port. Use a fresh, disposable profile
    # per language. Never attach to an existing browser or log a session ID.
    with TemporaryDirectory() as scratch:
        log = Path(scratch) / "driver.log"
        binary = which("chromedriver")
        if not binary:
            binary = str(Path(environ["CHROMEWEBDRIVER"]) / "chromedriver")
        with log.open("wb") as output:
            driver = Popen([binary, "--port=0"], stdout=output, stderr=STDOUT)
        try:
            def listening():
                require(driver.poll() is None, "ChromeDriver stopped during startup")
                return re.search(rb"started successfully on port ([1-9][0-9]*)", log.read_bytes())

            port = int(wait(listening, "ChromeDriver startup")[1])
            endpoint = f"http://127.0.0.1:{port}"
            local = build_opener(ProxyHandler({}))

            def command(method, path, data=None):
                request = Request(endpoint + path, method=method,
                                  data=None if data is None else dumps(data).encode(),
                                  headers={"Content-Type": "application/json"})
                with local.open(request, timeout=75) as response:
                    return loads(response.read())["value"]

            options = {"args": ["--headless=new", "--lang=en-US", f"--window-size={width},960"]}
            if width < 600:
                options["mobileEmulation"] = {"deviceMetrics": {
                    "width": width, "height": 860, "pixelRatio": 2, "mobile": True}}
            started = command("POST", "/session", {"capabilities": {"alwaysMatch": {
                "browserName": "chrome", "goog:chromeOptions": options}}})
            print("Chrome", started["capabilities"]["browserVersion"], "width", width, flush=True)
            session = "/session/" + started["sessionId"]
            try:
                yield lambda method, path, data=None: command(method, session + path, data)
            finally:
                command("DELETE", session)
        finally:
            driver.terminate()
            try:
                driver.wait(timeout=5)
            except TimeoutExpired:
                driver.kill()
                driver.wait()


def original_collection():
    """Reproduce #455 at 1b2aa4ce before testing any successor."""
    import hashlib
    import subprocess
    import sys
    import zipfile

    repo = Path(__file__).resolve().parents[1]
    edition = repo / "research/millennium_fast/v1"
    with TemporaryDirectory() as scratch:
        folder = Path(scratch)
        subprocess.run([sys.executable, "-IB", str(edition / "assemble_1_2.py")],
                       cwd=folder, check=True)
        archive = folder / "Millennium-Collection.zip"
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        print("Original collection", digest, archive.stat().st_size, flush=True)
        require(digest == "1db9bd701d5bc9f92006d8636903af52456d6e59be6b8e954f331f25e6e56978"
                and archive.stat().st_size == 350780749, "wrong historical collection")
        with zipfile.ZipFile(archive) as contents:
            require(contents.testzip() is None, "historical ZIP failed CRC")
            require("Frontier-SHA256.txt" not in contents.namelist()
                    and "SHA256SUMS.txt" in contents.namelist(), "unexpected original layout")
        print("Original ZIP and historical naming discrepancy reproduced", flush=True)


def reader_route(url):
    """Both entry points must reach the exact same immutable reader, in the selected language."""
    path, mark, anchor = url.partition('#')
    if path.endswith(('/index.html', '/fr.html')):
        lang = 'fr-CA' if path.endswith('/fr.html') else 'en'
        path = path.rsplit('/', 1)[0] + '/Millennium-Live.html?lang=' + lang
    return path + mark + anchor


def check_collection(site):
    """Cross-check served bytes with the independent extractor and both static readers."""
    import hashlib
    import subprocess
    import sys
    from shutil import copyfile
    from urllib.request import urlopen

    root = Path(__file__).resolve().parents[1]
    edition = root / 'research/millennium_fast/v1'
    public = site.removesuffix('test-y/') + 'millennium-v1/'

    def open_page(request, url):
        request('POST', '/url', {'url': url})
        wait(lambda: request('GET', '/url') == reader_route(url), 'exact reader destination')
        return lambda js: request('POST', '/execute/sync', {'script': js, 'args': []})

    def fit(run):
        return run('return document.documentElement.scrollWidth <= document.documentElement.clientWidth')

    def visit(base, offline):
        for width, fr in [(320, False), (1280, True)]:
            with chrome(width) as request:
                run = open_page(request, base + ('fr.html' if fr else 'index.html') + '#voyage')
                wait(lambda: run("return document.getElementById('j-check')?.dataset.state==='ok'"), 'shared edition')
                require(fit(run), 'chronology layout')
                result = run("""
                    const e=id=>document.getElementById(id);
                    const marks=[...e('stops').children];
                    marks.at(-1).click();
                    const end=e('voyage-data').textContent;
                    marks[2].click();
                    document.querySelector('[data-route="fast-framed"]').click();
                    e('to-month').click();
                    return [marks.length,end.startsWith('3026-12'),e('j-date').value,e('j-path').value,
                        e('journey-frame').style.backgroundImage.length>1000,e('travel').getAttribute('aria-valuetext')!==null];
                """)
                require(result == [7, True, '2035-12', 'fast-framed', True, True], 'chronology ' + str(result))
                for choice in ('fast-framed', 'fast-single', 'fast-measured'):
                    if choice != 'fast-framed':
                        run("document.querySelector('[data-route=\"" + choice + "\"]').click()")
                    wait(lambda: run("return document.getElementById('j-check').dataset.state==='ok'"), choice)
                run("document.getElementById('sooner').click()")
                require(run("return document.getElementById('f-test').value") == 'earlier-monthly', 'physical case')
                for trial in ('overlap', 'power'):
                    run("document.querySelector('[data-trial=\"" + trial + "\"]').click()")
                    wait(lambda: run("return document.getElementById('j-check').dataset.state==='ok'"), trial)
                require(fit(run), 'counterfactual overflow')
                if offline:
                    targets = run("""return [...document.links].filter(a=>a.protocol==='file:'&&!a.hash)
                                      .map(a=>decodeURIComponent(a.pathname))""")
                    require(all(Path(p).is_file() for p in targets), 'offline links ' + str(
                        [Path(p).name for p in targets if not Path(p).is_file()]))
                run = open_page(request, base + ('fr.html' if fr else 'index.html') + '#collection')
                wait(lambda: run("return document.getElementById('j-check')?.dataset.state==='ok'"), 'collection ready')
                wait(lambda: run("""
                    const save=document.getElementById('save-book').getBoundingClientRect();
                    return save.top>=0 && save.bottom<=innerHeight;
                """), 'collection action in the viewport')
                run = open_page(request, base + 'Millennium-Gallery.html' + ('#fr' if fr else ''))
                require(run("return document.documentElement.lang") == ('fr-CA' if fr else 'en'), 'gallery language')
                for k in range(8):
                    run("document.querySelectorAll('#list button')[" + str(k) + "].click()")
                    wait(lambda: run("return document.getElementById('art').complete && document.getElementById('art').naturalWidth>800"), 'plate')
                    require(fit(run), 'gallery overflow')
                run("document.getElementById('switch').click();document.getElementById('zoom').click()")
                request('POST', '/actions', {'actions': [{'type': 'key', 'id': 'keys', 'actions': [
                    {'type': 'keyDown', 'value': '\ue014'}, {'type': 'keyUp', 'value': '\ue014'}]}]})
                require(run("return document.getElementById('number').textContent.startsWith('01') && "
                            "document.getElementById('zoom').getAttribute('aria-pressed')==='true'"), 'keyboard wrap')
                run = open_page(request, base + 'Briefing.html' + ('#fr' if fr else ''))
                require(fit(run) and run("return document.querySelectorAll('tbody tr').length") == 4, 'brief')
                for selected in (fr, not fr):
                    if selected != fr:
                        run("document.getElementById('language').click()")
                    expected = ('fr-CA', 'Modèle commun · Milliards') if selected else ('en', 'Shared model · Simulated')
                    lang, caption, visible = run("""
                        const caption = document.querySelector('table').caption;
                        return [document.documentElement.lang, caption.textContent, caption.offsetHeight > 0];
                    """)
                    require(visible and lang == expected[0] and caption.startswith(expected[1]), 'localized table name')
                    require(fit(run), 'brief overflow')
                print('Collection landing and bilingual table name PASS', width, offline, flush=True)
                print('Gallery, keyboard, chronology, briefing and counterfactuals PASS', width, offline, flush=True)

    failures = []

    @contextmanager
    def checkpoint(label):
        # Report independent failures in one run. Every failure still blocks publication.
        try:
            yield
        except Exception as exc:
            print(label, repr(exc), flush=True)
            failures.append(exc)

    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if site == ROOTS['staged']:
            build = folder / 'build'
            build.mkdir()
            subprocess.run([sys.executable, '-IB', str(edition / 'assemble.py')], cwd=build, check=True)
            unpacked = folder / 'unpacked'
            unpacked.mkdir()
            for name in ('Millennium-Collection.zip', 'Collection-SHA256.txt'):
                copyfile(build / name, unpacked / name)
            with checkpoint('Extracted manifests and prefixes'):
                subprocess.run([sys.executable, '-IB', str(edition / 'edition/Verify.py'), str(unpacked)], check=True)
            for place in (build, unpacked):
                subprocess.run(['sha256sum', '--quiet', '-c', 'Collection-SHA256.txt'], cwd=place, check=True)
            with checkpoint('After last sale'):
                tail = subprocess.check_output([sys.executable, '-IB', str(edition / 'frontier/after/tail.py'),
                                                str(unpacked / 'living-451'), str(unpacked / 'frontier/framing')])
                require(loads(tail) == loads((edition / 'frontier/after/result.json').read_bytes()), 'after last sale')
                print('After last sale 48000 rows PASS', flush=True)
            with checkpoint('Offline journey'):
                visit(unpacked.as_uri() + '/', True)
        with checkpoint('Hosted journey'):
            visit(public, False)
        with urlopen(public + 'Collection-SHA256.txt', timeout=30) as response:
            detached = response.read()
        if site == ROOTS['staged']:
            require(detached == (build / 'Collection-SHA256.txt').read_bytes(), 'second assembly mismatch')
        hashes = {line[66:]: line[:64] for line in detached.decode().splitlines()}
        for name in ('index.html', 'fr.html', 'Millennium-Live.html', 'Millennium-Gallery.html',
                     'Briefing.html', 'Millennium-Live-EN.pdf', 'Millennium-Live-FR.pdf',
                     'Frontier-SHA256.txt', 'SHA256SUMS.txt', 'Keepsake.png', 'Acceptance.md'):
            with urlopen(public + name, timeout=30) as response:
                data = response.read()
            require(hashlib.sha256(data).hexdigest() == hashes[name], name)
            print('Manifest PASS', hashes[name], name, flush=True)
        with chrome(1280) as request:
            run = open_page(request, public + 'index.html')
            run("document.getElementById('save-book').click()")
            deadline = monotonic() + 180
            while monotonic() < deadline:
                result = run("const s=document.getElementById('build-status');return [s.dataset.state,s.textContent]")
                if result[0] != 'loading':
                    break
                sleep(1)
            require(result[0] == 'ok' and result[1].endswith(hashes['Millennium-Collection.zip']),
                    'Browser ZIP ' + str(result))
            print('Browser ZIP PASS', result[1], flush=True)
        if failures:
            raise ExceptionGroup('MILLENNIUM qualification failed', failures)


def millennium_exercise(site, lang, width):
    """Exercise the actual bytes built from the four research archives."""
    url = site.removesuffix("test-y/") + "millennium-v1/" + ("index.html" if lang == "en" else "fr.html")
    with chrome(width) as request:
        request("POST", "/url", {"url": url})
        wait(lambda: request("GET", "/url") == reader_route(url), "Millennium language route")

        def run(script):
            return request("POST", "/execute/sync", {"script": script, "args": []})

        wait(lambda: run("return document.getElementById('status')?.hidden"), "Millennium data")
        wait(lambda: run("return document.getElementById('j-check').dataset.state==='ok'"),
             "shared CENTURY calibration")
        state = run("""
            const el = id => document.getElementById(id);
            const init = [el('j-path').length, el('j-path').value, el('j-read').textContent.trim(),
                          el('f-history').length, el('scenario').value];
            el('f-test').value = 'xeon-current-peer';
            el('f-test').onchange();
            return [...init, el('f-net').dataset.amount];
        """)
        require(state == [38, "fast-measured", "0", 7, "fast", "-618751"], "Observatory " + str(state))
        result = run("""
            const el = id => document.getElementById(id);
            const fit = () => document.documentElement.scrollWidth <= document.documentElement.clientWidth;
            const start = [innerWidth, document.documentElement.lang, fit(), el('scenario').length, el('metric').length];
            el('wire-go').click();
            const first = [el('year').value, el('month').value, el('scenario').value, el('versus').value,
                el('metric').value, el('readout').textContent.trim(), fit()];
            el('lang').click();
            const after = [document.documentElement.lang, el('scenario').value, fit()];
            el('loss').click();
            return [start, first, after, el('year').value, el('month').value, el('readout').textContent.trim(), fit()];
        """)
        expected = [[width, lang, True, 17, 40],
                    ["2035", "11", "monthly", "fast", "onchain", "0", True],
                    ["fr-CA" if lang == "en" else "en", "monthly", True],
                    "2287", "6", "0", True]
        require(result == expected, "Millennium reader mismatch " + str(result))
        print("Millennium", lang, "PASS", result, flush=True)


def exercise(root, lang, width):
    en = lang == "en"
    suffix = "index.html" if en else "fr.html"
    url = root + suffix + "#blocks"
    with chrome(width) as request:
        def element(name):
            found = request("POST", "/element", {"using": "css selector", "value": "#" + name})
            return "/element/" + found["element-6066-11e4-a52e-4f735466cecf"]

        def text(name):
            return request("GET", element(name) + "/text")

        def click(name):
            request("POST", element(name) + "/click", {})

        def search(txid):
            box = element("query")
            request("POST", box + "/clear", {})
            request("POST", box + "/value", {"text": txid})
            require(not text("recovery"), "stale payment confirmation")
            require(request("GET", element("saveReceipt") + "/attribute/href") is None,
                    "stale receipt download")
            click("recover")

        def payment(n, amount):
            expected = f"One signed payment at block {n}." if en else f"Un seul paiement signé au bloc {n}."
            line = text("recovery")
            require(expected in line and f"visitor → builder · {amount} " in line and
                    ("+ 9 fee. Do not resend." if en else "+ 9 de frais. Ne le renvoyez pas.") in line,
                    f"wrong {lang} payment at block {n}")
            txid = request("GET", element("query") + "/property/value")
            require(request("GET", element("saveReceipt") + "/property/download") ==
                    f"TEST-Y-H{n}-{txid}.json", "receipt download does not identify this payment")
            require(request("GET", "/url") == url, "search changed the public URL")
            print(lang, line, flush=True)

        request("POST", "/url", {"url": url})
        require(request("GET", "/url") == url, "unexpected reader destination")
        layout = request("POST", "/execute/sync", {
            "script": "return [innerWidth, document.documentElement.scrollWidth <= "
                      "document.documentElement.clientWidth, document.documentElement.lang]",
            "args": []})
        require(layout == [width, True, lang], "reader language or layout mismatch")
        require(not text("recovery"), "unexpected preverified state")
        click("example")
        done = "Verified through block 15." if en else "Vérification réussie jusqu’au bloc 15."
        wait(lambda: text("result").startswith(done), lang + " signature verification")
        require(request("GET", element("query") + "/property/value") == LOST, "wrong original ID")
        payment(13, 250)
        search("0" * 64)
        require(("No verified payment" if en else "Aucun paiement vérifié") in text("recovery")
                and ("Do not resend." if en else "Ne le renvoyez pas.") in text("recovery"),
                "unknown ID must stay unresolved without retry")
        require(request("GET", element("saveReceipt") + "/attribute/href") is None,
                "unknown ID offers a receipt")
        search(COLD)
        payment(15, 888)
        request("POST", "/refresh", {})
        require(not text("recovery"), "old verification survived reload")
        search(LOST)
        wait(lambda: text("result").startswith(done), lang + " independent recheck")
        payment(13, 250)
        print(lang, "PASS unknown ID, original ID recovery and fresh replay after reload", flush=True)




def century_exercise(site, language, width, offline=False, frozen=False):
    """Separate century reader. No external resource or signer needed for offline use."""
    page = "index.html" if language == "en" else "fr.html"
    if offline:
        name = 'v1/Century-Fast.html' if frozen else 'framing/Frontier-Observatory.html'
        url = (Path(__file__).resolve().parents[1] / 'research/century_fast' / name).as_uri()
    else:
        url = site.removesuffix("test-y/") + "century/" + page
    with chrome(width) as request:
        def evaluate(code):
            return request("POST", "/execute/sync", {"script": code, "args": []})
        request("POST", "/url", {"url": url})
        require(request("GET", "/url") == url, "unexpected Century URL")
        observation = evaluate("""
            const $=id=>document.getElementById(id);
            const layout=()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth;
            const num=()=>$('value').textContent.replace(/[^0-9]/g,'');
            const start=num(), lang=document.documentElement.lang.slice(0,2);
            const sizes=[layout()];
            const followUp=()=>!$('observatory') ? location.protocol==='file:' :
                $('why').textContent.includes('474') && $('liveSources')!==null &&
                $('differences').innerText.includes('138') && $('policy').value==='measured';
            const noteBefore=followUp();
            const options=$('scenario').options.length;
            $('nextYear').click();const stepped=$('time').value;
            $('backYear').click();$('scenario').value='empty';
            $('scenario').dispatchEvent(new Event('change'));
            const empty=$('value').textContent.includes('-') || $('value').textContent.includes('−');
            $('scenario').value='fast';$('scenario').dispatchEvent(new Event('change'));
            $('assume').open=true;$('sagi').value='2031-01';$('apply').click();
            const rejected=!!$('error').textContent;
            $('reset').click();$('sdemand').value='0';$('apply').click();
            const changed=num()!==start && !$('error').textContent;
            $('reset').click();$('lang').click();$('auditTitle').click();$('mathTitle').click();
            $('zoom').click();sizes.push(layout());
            $('time').value=1199;$('time').dispatchEvent(new Event('input'));
            const last=num();$('metric').value='asiRatio';$('metric').dispatchEvent(new Event('change'));
            const ratio=$('value').textContent.includes('%');
            const external=performance.getEntriesByType('resource').filter(i=>/^https?:/.test(i.name));
            return [innerWidth,lang,options,start,stepped,empty,rejected,changed,last,ratio,
                sizes.every(Boolean),document.documentElement.lang.slice(0,2)!==lang,
                !!document.querySelector('#chart path'),external.length,
                document.querySelectorAll('#evidence a.download').length, noteBefore && followUp()];
        """)
        expected = [width, "en" if offline else language, 29, "254056415", "48", True, True,
                    True, "380062758019" if frozen else "0", True, True, True, True, 0, 4 if frozen else 10, True]
        require(observation == expected, "Century reader observation " + str(observation))
        print("Century", "v1" if frozen else "standalone" if offline else language, "PASS", observation, flush=True)
        if frozen:
            return
        trail = evaluate("""
            const id=k=>document.getElementById(k);
            id('lenses').querySelectorAll('button')[2].click();
            const bounded=id('brief').innerText.includes('12/12') || id('brief').innerText.includes('12');
            id('lenses').querySelectorAll('button')[3].click();
            const science=id('brief').innerText.replace(/[^0-9]/g,'').includes('53248');
            id('policy').value='overlap';id('revise').click();
            return [bounded,science,id('watchItems').childElementCount,id('policy').options.length];
        """)
        require(trail==[True,True,170,10], "unexpected Atlas entries "+str(trail))
        wait(lambda: evaluate("return !document.getElementById('revise').disabled"), "overlap calculation")
        require(evaluate("return document.getElementById('differences').textContent.includes('2029-10')"), "ASI projection")
        for switch, blocks, months in [('switch5', '5015599', '1092'), ('switch6', '20363600751', '1088')]:
            evaluate("document.getElementById('" + switch + "').click()")
            wait(lambda: evaluate("return !document.getElementById('revise').disabled"), "framing calculation")
            reading = evaluate('''
                const number = key => document.getElementById(key).textContent.replace(/[^0-9]/g,'');
                return [number('proofValue'), number('atValue'),
                        document.documentElement.scrollWidth <= document.documentElement.clientWidth,
                        document.getElementById('collection').hidden,
                        document.getElementById('why').textContent.includes('618')];
            ''')
            require(reading == [blocks, months, True, offline, True], 'framing discrepancy ' + str(reading))
            print("Framing", switch, "PASS", reading, flush=True)
        if offline or width==1200:
            evaluate("""
                const id=k=>document.getElementById(k);
                id('horizon').value='12000';id('policy').value='measured';id('revise').click();
            """)
            wait(lambda: evaluate("return !document.getElementById('revise').disabled"),"paired 12000-month calculation")
            observed = evaluate("""
              const id=k=>document.getElementById(k);
              id('time').value=11999;id('time').dispatchEvent(new Event('input'));
              return [id('date').textContent.includes('3026'),id('time').max,
                id('differences').textContent.includes('306'),
                document.documentElement.scrollWidth<=document.documentElement.clientWidth];
            """)
            require(observed == [True,'11999',True,True], "millennium mismatch "+str(observed))
            print("Observatory paired millennium PASS",observed,flush=True)
        print("Observatory primary and transfer PASS",trail,flush=True)



def productive_readers(root, lang, width):
    """Use the actual published controls in a clean browser without a wallet."""
    from urllib.parse import urljoin
    page = "index.html" if lang == "en" else "fr.html"
    locale = "en" if lang == "en" else "fr-CA"
    with chrome(width) as request:
        def read(script):
            return request("POST", "/execute/sync", {"script": script, "args": []})

        def key(value):
            request("POST", "/actions", {"actions": [{"type": "key", "id": "keyboard",
                    "actions": [{"type": k, "value": value} for k in ("keyDown", "keyUp")]}]})

        def open_reader(path):
            request("POST", "/url", {"url": urljoin(root, "../" + path)})
            require(read("return document.documentElement.lang") == locale, "reader language")
            require(read("return document.documentElement.scrollWidth <= document.documentElement.clientWidth"),
                    "reader overflow " + path)
            key("\ue004")
            require(read("return document.activeElement.id === 'skip' && document.activeElement.getBoundingClientRect().top >= 0"),
                    "first tab must expose skip link")
            key("\ue007")
            wait(lambda: read("return document.activeElement.id === 'main'"), "skip navigation")

        open_reader("productive-economy/" + page)
        read("document.querySelector('button.range[data-id=\"1\"]').focus()")
        key("\ue00d")
        require(read("""return document.activeElement.matches('button.range[aria-pressed=true][data-id="1"]')
                       && document.querySelector('#receipt .order[aria-pressed=true]').dataset.id === '1'"""),
                "keyboard order selection and focus")
        read("""const q=document.querySelector('#search'); q.value='H42'; q.dispatchEvent(new Event('input'))""")
        require(read("return document.querySelectorAll('#matches details').length") == 1, "H42 lookup")
        repair = read("return document.querySelector('#batch a').getAttribute('href')")
        require(repair == "Restore-H15.html" + ("#fr" if lang == "fr" else ""), "repair language")
        open_reader("productive-economy/" + repair)
        read("""document.querySelector('button[data-batch="H15"]').focus()""")
        key("\ue007")
        require(read("""return document.activeElement.matches('button[data-batch="H15"][aria-pressed=true]')"""),
                "repair range and keyboard focus")
        print("Productive economy H42 and H15 PASS", lang, width, flush=True)


        open_reader("productive-economy-2/" + page)
        read("document.getElementById('run').focus()")
        key("\ue007")
        wait(lambda: read("return document.querySelectorAll('#restored code').length === 2"),
             "two repaired files")
        for origin, height in (("56", "H56"), ("42", "H29")):
            read("document.querySelector('#origins button[data-key=\"" + origin + "\"]').focus()")
            key("\ue00d")
            require(read("return document.activeElement.dataset.key") == origin, "origin focus")
            read("document.getElementById('verify').click()")
            wait(lambda: read("return document.querySelector('#outcome.good')?.textContent || ''").find(height) >= 0,
                 "original receipt " + height)
            read("""
                const input = document.getElementById('expected');
                input.value = '0' + input.value;
                input.dispatchEvent(new Event('input'));
                document.getElementById('verify').click();
            """)
            wait(lambda: read("return !!document.querySelector('#outcome.bad')"), "changed receipt refusal")
            read("document.getElementById('reset').click()")
            require(read("return !document.getElementById('outcome').textContent"), "clear stale receipt")
        print("Productive economy II two-file repair and separate receipts PASS", lang, width, flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", choices=ROOTS)
    root = ROOTS[parser.parse_args().site]
    millennium_exercise(root, "en", 1200)
    millennium_exercise(root, "fr-CA", 375)
    exercise(root, "en", 1200)
    exercise(root, "fr", 375)
    century_exercise(root, "en", 1200)
    century_exercise(root, "fr", 375)
    check_collection(root)
    if root == ROOTS["staged"]:
        original_collection()
        century_exercise(root, "en", 375, offline=True, frozen=True)
        century_exercise(root, "en", 375, offline=True)
        from subprocess import run
        import sys
        run([sys.executable, "-IB", "research/node_continuity/qualification/check_staged.py"], check=True)
        run([sys.executable, "-IB", "research/node_internet/checks/edition.py", "--staged"], check=True)
        run([sys.executable, "-IB", "research/node_internet/checks/ui.py"], check=True)

    productive_readers(root, "en", 1200)
    productive_readers(root, "fr", 375)
