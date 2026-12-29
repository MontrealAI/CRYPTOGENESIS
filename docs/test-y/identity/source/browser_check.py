"""Browser checks on the actual standalone file, two separate profiles. No secret logging."""

import http.server
import sys
import secrets
import tempfile
import threading
from functools import partial
from pathlib import Path
from zipfile import ZipFile
from playwright.sync_api import sync_playwright


def run(executable, site):
    with tempfile.TemporaryDirectory() as root, sync_playwright() as api:
        d = Path(root)
        with ZipFile(site / "WALLET-TEST-Y-H15.zip") as z:
            for name in ["WALLET-TEST-Y.html", "TEST-Y-H15.zip"]:
                (d / name).write_bytes(z.read(name))
        public = d / "public"
        public.mkdir()
        (public / "WALLET-TEST-Y.html").write_bytes((d / "WALLET-TEST-Y.html").read_bytes())
        server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0),
            partial(http.server.SimpleHTTPRequestHandler, directory=public),
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = api.chromium.launch(executable_path=executable, chromium_sandbox=True)
        visited = []
        path = d / "WALLET-TEST-Y.html"

        def fresh(lang, width):
            tab = browser.new_page(
                locale=lang,
                viewport={"width": width, "height": 935},
                accept_downloads=True,
            )
            tab.on("request", lambda r: visited.append(r.url.split(":")[0]))
            tab.goto(path.as_uri())
            assert tab.locator("#ready").is_visible(), tab.locator(
                "#blocked"
            ).inner_text()
            assert tab.locator("html").get_attribute("lang") == lang[:2]
            assert tab.evaluate("document.documentElement.scrollWidth") == width
            return tab

        a, b = fresh("en-CA", 983), fresh("fr-CA", 360)
        b.fill("#secret", "Example for status only")
        b.fill("#confirm", "Different phrase for status")
        b.click("#go")
        assert b.locator("#status").inner_text().startswith("Les phrases")
        b.click("#lang")
        assert b.locator("#status").inner_text().startswith("Passphrases")
        b.click("#lang")
        passwd = secrets.token_urlsafe(26)

        def create(t, n):
            t.fill("#secret", passwd)
            t.fill("#confirm", passwd)
            t.click("#go")
            t.locator("#save").wait_for(state="visible")
            with t.expect_download() as di:
                t.click("#save")
            out = d / f"{n}.testy"
            di.value.save_as(out)
            assert out.stat().st_size == 371
            ref = (
                t.locator("#account").inner_text(),
                t.locator("#fingerprint").inner_text(),
            )
            assert list(map(len, ref)) == [64, 193]
            assert t.locator("#secret").input_value() == ""
            t.click("#forget")
            assert not t.locator("#account").inner_text()
            return ref, out

        first, x = create(a, 1)
        second, y = create(b, 2)
        assert first != second and x.read_bytes() != y.read_bytes()
        a.close()
        b.close()
        print(
            "PASS en/fr independent identities, 2 encrypted backups and clear",
            flush=True,
        )

        def recover(t, p, passphrase, ref=None):
            t.click("#return")
            t.set_input_files("#vault", str(p))
            t.fill("#secret", passphrase)
            t.click("#go")
            if ref is not None:
                t.locator("#result").wait_for()
                assert (
                    t.locator("#account").inner_text(),
                    t.locator("#fingerprint").inner_text(),
                ) == ref
                assert t.locator("#save").is_hidden()
            else:
                t.locator("#go:enabled").wait_for()
                assert t.locator("#result").is_hidden()
                assert (
                    t.locator("#status")
                    .inner_text()
                    .startswith(("Ouverture", "Could not"))
                )

        c = fresh("fr-CA", 320)
        recover(c, x, passwd + "X")
        broken = d / "different.testy"
        v = bytearray(x.read_bytes())
        v[-1] ^= 1
        broken.write_bytes(v)
        recover(c, broken, passwd)
        recover(c, x, passwd, first)
        print(
            "PASS altered file and wrong passphrase rejected, exact identity returned in a clean browser context",
            flush=True,
        )
        other = fresh("en-CA", 414)
        recover(other, y, passwd, second)
        assert all(s == "file" for s in visited), visited
        c.set_input_files("#history", str(d / "TEST-Y-H15.zip"))
        c.locator("#lookup").wait_for()
        c.fill(
            "#envelope",
            "d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a",
        )
        assert "888 atomes" in c.locator("#receipt").inner_text()
        c.fill("#envelope", "a" * 64)
        assert "Aucun" in c.locator("#receipt").inner_text()
        c.set_input_files("#history", str(broken))
        c.locator("#lookup").wait_for(state="hidden")
        assert c.locator("#receipt").inner_text() == ""
        assert all(s == "file" for s in visited), visited
        print(
            "PASS offline history, receipt 15 and invalid input. No network calls",
            flush=True,
        )
        guard = browser.new_page()
        guard.goto(f"http://127.0.0.1:{server.server_port}/WALLET-TEST-Y.html")
        assert (
            guard.locator("#ready").is_hidden()
            and guard.locator("#blocked").is_visible()
        )
        print("PASS hosted copy leaves all personal inputs disabled", flush=True)
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: browser_check.py ABSOLUTE_CHROMIUM_PATH DIRECTORY_WITH_WALLET_ZIP"
        )
    run(sys.argv[1], Path(sys.argv[2]))
