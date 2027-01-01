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
        subprocess.run([sys.executable, "-IB", str(edition / "assemble.py")],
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


def millennium_exercise(site, lang, width):
    """Exercise the actual bytes built from the four research archives."""
    url = site.removesuffix("test-y/") + "millennium-v1/" + ("index.html" if lang == "en" else "fr.html")
    with chrome(width) as request:
        request("POST", "/url", {"url": url})
        require(request("GET", "/url") == url, "unexpected Millennium reader destination")

        def run(script):
            return request("POST", "/execute/sync", {"script": script, "args": []})

        wait(lambda: run("return document.getElementById('status').hidden"), "Millennium data")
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
    if root == ROOTS["staged"]:
        original_collection()
        century_exercise(root, "en", 375, offline=True, frozen=True)
        century_exercise(root, "en", 375, offline=True)
