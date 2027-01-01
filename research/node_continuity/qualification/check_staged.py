"""Repository CI. Test only the candidate's fixed HTTP staging directory.

Use after the normal Explorer byte-for-byte check, from the repository root.
This validates the standalone payload on loopback HTTP, not file-scheme support.
No customer profile, public service, operator secrets or extensions.
"""
from hashlib import sha256
from http.client import HTTPConnection
import json
from pathlib import Path
from runpy import run_path
import sys
from tempfile import TemporaryDirectory

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8765/node/"
ID = "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0"


def sources():
    sys.path[:0] = [str(ROOT/"scripts"), str(HERE)]
    import node_edition
    import check_edition

    expected = node_edition.publish(ROOT, lambda base, path: (base/path).read_bytes())
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for name, raw in expected.items():
            conn = HTTPConnection("127.0.0.1", 8765, timeout=60)
            try:
                conn.request("GET", "/node/" + name)
                res = conn.getresponse()
                if res.status != 200 or res.read(len(raw)+1) != raw:
                    raise ValueError("staged download differs from candidate: " + name)
            finally:
                conn.close()
            (directory/name).write_bytes(raw)
        pin = sha256(expected["SHA256SUMS"]).hexdigest()
        print(json.dumps(check_edition.run(directory, pin), sort_keys=True), flush=True)


def exercise(harness, page, width):
    require = harness["require"]
    wait = harness["wait"]
    initial = "fr-CA" if page == "fr.html" else "en"
    offline = page == "Node-Offline.html"
    with harness["chrome"](width) as request:
        def select(css):
            result = request("POST", "/element", {"using": "css selector", "value": css})
            return "/element/" + result["element-6066-11e4-a52e-4f735466cecf"]

        def click(css):
            request("POST", select(css) + "/click", {})

        def value(css):
            return request("GET", select(css) + "/text")

        def enter(css, sequence):
            field = select(css)
            request("POST", field + "/clear", {})
            request("POST", field + "/value", {"text": sequence})

        def read(script):
            return request("POST", "/execute/sync", {"script": "return " + script, "args": []})

        def layout(lang):
            require(read("[innerWidth, document.documentElement.lang, "
                         "document.documentElement.scrollWidth <= document.documentElement.clientWidth]") ==
                    [width, lang, True], "NODE width or language")
            require(read("[...document.querySelectorAll('input')].every(x => "
                         "x.labels.length || x.getAttribute('aria-label')) && "
                         "[...document.images].every(x=>x.alt.length>0) && "
                         "[...document.querySelectorAll('button')].every(x=>x.textContent.trim().length>0) && "
                         "document.querySelector('progress').hasAttribute('aria-label') && "
                         "document.querySelector('main h1') !== null"), "NODE basic labels")
            require(read("[...document.querySelectorAll('a[href^=\"#\"]')].every("
                         "x=>document.getElementById(x.hash.slice(1)))"), "broken page anchor")
            require(read("document.querySelectorAll('a[download]').length") == (0 if offline else 10),
                    "download inventory")

        def verified():
            wait(lambda: read("document.querySelector('#progress')?.value === 32"), "NODE complete")
            require("180 / 180" in value("#metrics") and
                    read("!document.querySelector('#archive').disabled"), "signature total")

        request("POST", "/url", {"url": URL + page})
        verified()
        layout(initial)
        require(value("#receipt") == "", "unexpected receipt")
        click("#example")
        require(ID in value("#receipt") and "visitor → builder · 250" in value("#receipt"), "H13")
        click("#lang")
        layout("en" if initial == "fr-CA" else "fr-CA")
        require(ID in value("#receipt") and read("document.activeElement.id") == "lang", "switch continuity")
        click("#lang")
        enter("#tx", ID + "e\ue007")
        require("64" in value("#receipt") and ID not in value("#receipt"), "overlong identifier")
        enter("#tx", "0"*64 + "\ue007")
        require(("Ne renvoyez rien." if initial == "fr-CA" else "Do not resend.") in value("#receipt"),
                "absent identifier")
        enter("#tx", ID + "\ue007")
        require(ID in value("#receipt") and request("GET", "/url") == URL + page, "local keyboard search")
        for n in range(4):
            css = f'#choices button[data-role="{n}"]'
            click(css)
            require(request("GET", select(css) + "/attribute/aria-pressed") == "true" and value("#role"),
                    "role choice")
        enter("#search", "ML-DSA")
        require(read("document.querySelectorAll('.chapter[open]:not([hidden])').length") >= 1, "guide results")
        layout(initial)
        request("POST", "/refresh", {})
        verified()
        require(not value("#receipt") and not read("document.querySelector('#tx').value"),
                "receipt data persisted")
        click("#example")
        require(ID in value("#receipt"), "returning readback")
        print(json.dumps(dict(page=page, width=width, lang=initial, chrome_http=True,
                              signed_history=15, keyboard_lookup=True, role_buttons=4,
                              reload_lookup=True, file_scheme_tested=False)), flush=True)


def main():
    sources()
    # Import only the existing isolated sessions. The harness's main guard must not run twice.
    harness = run_path(str(ROOT/"tests/check_test_y_browser.py"))
    for page, width in (("index.html", 1280), ("fr.html", 375), ("Node-Offline.html", 390)):
        exercise(harness, page, width)


if __name__ == "__main__":
    main()
