"""Offline Chromium checks. All addresses are intercepted before any network request."""
import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "route"))
from gate import Gate
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from stage import card, descriptor, digest, stage

raw = lambda x: json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
SITE = "https://site.invalid/CRYPTOGENESIS/"
SESSION = dict(purpose="continuous-test", launch="pq-only-valueless-v1")
ROOM = digest(raw(SESSION))
TRUST = dict(schema="join-trust-1", minimum=1, ice=[], session=SESSION,
             key=base64.b64encode(bytes(range(32))).decode(), bootstrap=["https://node.invalid"])
DATA = raw(TRUST)
PIN = digest(DATA)


def reject(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except ValueError:
        return
    raise AssertionError("Expected refusal")


def check(pages, chromium, build=None):
    assert descriptor(DATA, PIN, ROOM) == TRUST["bootstrap"]
    reject(descriptor, DATA, "0"*64, ROOM)
    reject(descriptor, DATA, PIN, "0"*64)
    for invalid in ([], ["https://localhost"], ["http://node.invalid"], ["https://montrealai.github.io"],
                    ["https://node.invalid/path"], TRUST["bootstrap"]*2):
        data = raw(dict(TRUST, bootstrap=invalid))
        reject(descriptor, data, digest(data), ROOM)

    with TemporaryDirectory() as root, sync_playwright() as driver:
        root = Path(root)
        site = root / "site"
        stage(pages, site)
        reject(stage, pages, site)
        reject(stage, pages, root / "other", pin=PIN)
        for file in pages.rglob("*"):
            if file.is_file() and file.name not in ("index.html", "fr.html"):
                assert file.read_bytes() == (site / file.relative_to(pages)).read_bytes()
        browser = driver.chromium.launch(executable_path=chromium)
        print("Chromium", browser.version)
        page = browser.new_page(service_workers="block")
        attempts = []
        fixture = {}

        def serve(route):
            url = route.request.url
            path = urlsplit(url).path
            if url.startswith(SITE) and route.request.method == "GET":
                name = path.removeprefix("/CRYPTOGENESIS/")
                file = site / (name + "index.html" if not name or name.endswith("/") else name)
                if file.is_file() and file.resolve().is_relative_to(site):
                    route.fulfill(path=file)
                    return
                if route.request.resource_type in ("image", "stylesheet", "font"):
                    route.abort()
                    return
            attempts.append((route.request.method, url))
            if url in fixture and route.request.method == "GET":
                route.fulfill(body=fixture[url], headers={"Access-Control-Allow-Origin": "https://site.invalid"})
                return
            route.abort()

        page.route("**/*", serve)
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            page.goto(SITE + "?net=untrusted#receipt/foo")
            for lang, name in (("en", "index.html"), ("fr", "fr.html")):
                assert (site / name).read_text().replace(card(lang, None), "") == (pages / name).read_text()
                assert page.locator("html").get_attribute("lang") == lang
                assert page.locator(".entrance").is_visible()
                assert page.locator(".entrance :is(.start, script, button, form, input)").count() == 0
                assert page.locator('#test-room').is_visible()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, lang)
                if lang == "en":
                    page.locator("a[lang=fr]").first.click()
        assert not attempts, attempts
        print("PASS closed EN/FR, language switch, no route requests, archive preserved, widths 320/390/1280")

        if build:
            site = root / "candidate"
            trust = root / "trust.json"
            trust.write_bytes(DATA)
            stage(pages, site, build, trust, PIN, ROOM)
            for lang, name in (("en", "index.html"), ("fr", "fr.html")):
                attempts.clear()
                page.goto(SITE + name + "?net=untrusted")
                page.locator(".start").click()
                assert page.url == SITE + "community/?" + lang + "&net=" + PIN
                page.wait_for_load_state("networkidle")
                assert attempts == [("GET", "https://node.invalid/routes.json")], attempts
                assert page.locator("#join[href]").count() == 0
                attempts.clear()
                page.goto(SITE + "community/?" + lang + "&net=" + "0"*64, wait_until="networkidle")
                assert page.locator("#join[href]").count() == 0 and not attempts
            print("PASS pinned candidate EN/FR, one unavailable NODE, wrong URL pin, no wallet entry")
            # Feed transport only, no synthetic finality. Only the native worker can enable Join.
            def cid(value):
                prefix = bytes([1, 85, 18, 32])
                return "b" + base64.b32encode(prefix + bytes.fromhex(digest(value))).decode().lower().rstrip("=")

            proof = cid(b"test")
            manifest = raw(dict(schema="join-native-history-1", profile=proof, seals=[proof],
                                receipts=[proof], checkpoints=[proof]))
            anchor = cid(manifest)
            session = dict(SESSION, pins=dict(chain="test", cid=anchor, height=1))
            room = digest(raw(session))
            gate = Gate(root / "route.db", "node.invalid", session, room, Ed25519PrivateKey.generate())
            gate.initialize(10, 200000)
            gate.mode("read")
            trust.write_bytes(gate.trust)
            site = root / "guarded"
            stage(pages, site, build, trust, gate.pin, room)
            attempts.clear()
            node = "https://node.invalid"
            feed = node + "/feed/" + room
            fixture[node + "/routes.json"] = gate.reserve(None, 16384, False, True)[1]
            fixture[node + "/ipfs/" + anchor + "?format=raw"] = manifest
            fixture[feed] = raw(dict(schema="node-native-feed-2", online=3, closed=False, beat=1, until=2,
                                     entries=[dict(height=8, chain="test", cid=proof, tip="hint",
                                                   ids=[], requests=[])]))
            page.goto(SITE + "community/?fr&net=" + gate.pin, wait_until="networkidle")
            status = page.evaluate("""async () => {
                const f = await (await routes.routeFetch('/feed/' + routes.status().room)).json()
                return [f.entries[0].height, health(f, Date.now()), routes.status().gateway]
            }""")
            assert status == [8, "stale", None], status
            assert page.locator("#join[href]").count() == 0
            assert attempts == [("GET", url) for url in fixture], attempts
            print("PASS real Gate directory signature, CID bootstrap, stale linked tip, no admission")
        browser.close()


if __name__ == "__main__":
    os.umask(0o077)
    check(Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None)
