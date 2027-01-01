"""Real browser handoff from a staged TEST-Y reader to a fresh offline profile."""
import http.server
import json
import shutil
import sys
import tempfile
import threading
from functools import partial
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

LOST = "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0"
COLD = "d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a"


def handoff(browser, origin, d, lang, width):
    en = lang == "en-CA"
    page = browser.new_page(locale=lang, viewport={"width": width, "height": 900})
    page.set_default_timeout(120_000)
    path = "index.html" if en else "fr.html"
    page.goto(origin + path + "#blocks")
    page.click("#example")
    save = page.locator("#saveReceipt")
    save.wait_for()
    assert page.locator("#query").input_value() == LOST
    assert page.evaluate("document.documentElement.scrollWidth") == width
    with page.expect_download() as event:
        save.click()
    original = d / "receipt.json"
    event.value.save_as(original)
    data = json.loads(original.read_bytes())
    assert data["payment"] == dict(height=13, id=LOST, actor="visitor", to="builder", amount=250, fee=9)
    assert data["permissions"] == [] and data["retry"] is False
    page.fill("#query", "0" * 64)
    assert save.is_hidden() and save.get_attribute("href") is None
    page.press("#query", "Enter")
    assert page.locator("#recovery").get_attribute("data-state") == "unresolved"
    assert page.url == origin + path + "#blocks"
    page.close()

    tab = browser.new_page(locale=lang, viewport={"width": width, "height": 900})
    tab.set_default_timeout(120_000)
    tab.context.set_offline(True)
    requests = []
    tab.on("request", lambda r: requests.append(r.url))
    wallet = (d / "WALLET-TEST-Y.html").as_uri()
    tab.goto(wallet)
    tab.set_input_files("#history", str(d / "TEST-Y-H15.zip"))
    tab.locator("#lookup").wait_for()

    def compare(txid, receipt, ok):
        tab.fill("#envelope", txid)
        tab.set_input_files("#saved", str(receipt))
        tab.locator("#match:not(:empty)").wait_for()
        yes = "Exact match" if en else "Correspondance exacte"
        no = "Receipt could not" if en else "Correspondance impossible"
        assert tab.inner_text("#match").startswith(yes if ok else no)
        assert tab.evaluate("document.documentElement.scrollWidth") == width

    compare(LOST, original, True)
    changed = d / "changed.json"
    changed.write_bytes(original.read_bytes().replace(b'"amount":250', b'"amount":251'))
    assert changed.read_bytes() != original.read_bytes()
    compare(LOST, changed, False)
    compare(COLD, original, False)
    tab.fill("#envelope", "0" * 64)
    assert tab.locator("#saved").is_hidden() and not tab.inner_text("#match")
    assert requests == [wallet]
    tab.close()
    print(lang, width, "PASS H13, changed amount, other payment, unresolved ID, offline profile", flush=True)


def run(executable, site):
    with tempfile.TemporaryDirectory() as root, sync_playwright() as api:
        d = Path(root)
        with ZipFile(site / "WALLET-TEST-Y-H15.zip") as z:
            for name in ["WALLET-TEST-Y.html", "TEST-Y-H15.zip"]:
                (d / name).write_bytes(z.read(name))
        public = d / "public"
        for section in ("test-y", "genesis"):
            (public / section).mkdir(parents=True)
        for name in ("index.html", "fr.html", "portal.js", "portal.css", "check.js", "proof.js", "TEST-Y-H15.zip"):
            shutil.copyfile(site / name, public / "test-y" / name)
        for name in ("genesis-dawn-720.webp", "genesis-dawn-1024.webp"):
            shutil.copyfile(site.parent / "genesis" / name, public / "genesis" / name)
        with http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(http.server.SimpleHTTPRequestHandler, directory=public)
        ) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            origin = f"http://127.0.0.1:{server.server_port}/test-y/"
            browser = api.chromium.launch(executable_path=executable, chromium_sandbox=True)
            try:
                handoff(browser, origin, d, "en-CA", 1200)
                handoff(browser, origin, d, "fr-CA", 375)
            finally:
                browser.close()
                server.shutdown()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_receipt.py CHROMIUM_PATH STAGED_PUBLIC_TEST_Y_DIRECTORY")
    run(sys.argv[1], Path(sys.argv[2]))
