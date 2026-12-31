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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", choices=ROOTS)
    root = ROOTS[parser.parse_args().site]
    exercise(root, "en", 1200)
    exercise(root, "fr", 375)
