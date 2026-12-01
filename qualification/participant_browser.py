"""Exercise the offline EN/FR participant edition and the actual loopback wallet using optional Playwright."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def visit(browser, output, language, width):
    context = browser.new_context(viewport={"width": width, "height": 890}, offline=True)
    try:
        page = context.new_page()
        errors, external = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda req: external.append(req.url) if urlsplit(req.url).scheme in ("http", "https") else None)
        page.goto((ROOT / "START-HERE.html").as_uri() + "?lang=" + language)
        require(page.locator("html").get_attribute("lang") == language, "wrong page language")
        require(page.locator("#height").input_value() == "19", "wrong terminal height")
        visits = {}
        for height, expected in ((0, ("1000", "0")), (2, ("983", "17")), (3, ("983", "17")),
                                 (15, ("974", "26")), (16, ("974", "26")), (19, ("963", "37"))):
            page.locator("#height").select_option(str(height))
            balances = page.locator("#accounts tr td:nth-child(2)").all_text_contents()
            require(balances == list(expected), "ownership disagrees at height " + str(height))
            visits[height] = balances
        page.locator('[data-height="3"]').click()
        require(page.locator("#height").input_value() == "3", "retirement jump failed")
        require("ML-DSA" in page.locator("#chosen").inner_text(), "retired family missing")
        page.screenshot(path=output / f"explorer-{language}-{width}.png", full_page=True)
        page.locator("#navWallet").click()
        page.locator("#amount").fill("964")
        page.locator("#preview").click()
        require(page.locator("#reviewDraft").is_hidden(), "overspend produced a draft")
        page.locator("#amount").fill("1")
        page.locator("#to").select_option("alice")
        page.locator("#preview").click()
        require(page.locator("#reviewDraft").is_hidden(), "self-selection produced draft")
        page.locator("#to").select_option("bob")
        page.locator("#preview").click()
        expected_json = page.locator("#draftBody").text_content()
        with page.expect_download() as pending:
            page.locator("#download").click()
        target = output / f"draft-{language}-{width}.json"
        pending.value.save_as(target)
        require(target.read_text() == expected_json, "download altered reviewed request")
        request = json.loads(expected_json)
        require(request["anchor"]["height"] == 19 and request["transaction"]["payload"] == {"to": "bob","amount": 1},
                "incorrect anchored request")
        page.locator("#amount").fill("2")
        require(page.locator("#reviewDraft").is_hidden(), "changed intent still downloadable")
        page.locator("#navOperate").click()
        page.locator("#serviceDoc").wait_for(state="visible")
        page.locator("#navReview").click()
        page.locator("#replayCommand").wait_for(state="visible")
        require("cmp participant/history.js" in page.locator("#replayCommand").inner_text(), "repro command absent")
        for section in ("review", "operate", "wallet", "explorer"):
            page.locator('#sections a[href="#' + section + '"]').click()
            page.locator("#" + section).wait_for(state="visible")
            require(not page.evaluate("document.documentElement.scrollWidth > innerWidth"), "horizontal overflow")
        page.locator("#navReview").click()
        page.locator("#french" if language == "en" else "#english").click()
        page.locator("#review").wait_for(state="visible")
        require(page.locator("html").get_attribute("lang") != language,
                "language change lost selected desk")
        require(not errors and not external, f"offline error or remote contact: {errors} {external}")
        return {"language":language,"width":width,"heights":visits,"request_sha256":sha256(target.read_bytes()).hexdigest(),
                "outbound_web_requests":external,"browser_errors":errors}
    finally:
        context.close()


def live_wallet(browser, output):
    from playwright.sync_api import expect

    from cryptogenesis.network import LocalNetwork, initialize
    from cryptogenesis.operator import Operator, server_for
    from cryptogenesis.archive import write_archive, verify_archive

    with TemporaryDirectory() as scratch:
        directory = Path(scratch) / "wallet-demo"
        initialize(directory)
        operator = Operator(directory, faucet="alice")
        with LocalNetwork(directory), server_for(operator, 0) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                page = browser.new_page()
                try:
                    page.goto(f"http://127.0.0.1:{server.server_port}/")
                    page.locator('[data-language="fr"]').click()
                    page.locator("#create-wallet").click(timeout=60000)
                    page.locator("#request-assets").click(timeout=60000)
                    expect(page.locator("#wallet-balance")).to_have_text("100", timeout=60000)
                    page.locator("#recipient").fill("bob")
                    page.locator("#amount").fill("1")
                    page.locator("#send-transfer").click()
                    expect(page.locator("#wallet-balance")).to_have_text("99", timeout=60000)
                    owner = page.locator("#wallet-id").inner_text()
                    ledger, blocks = operator.coordinator.snapshot()
                    public = output / "wallet-public-ledger.jsonl"
                    write_archive(public,ledger.genesis,blocks)
                    replayed = verify_archive(public,expected_chain_id=ledger.chain_id,expected_tip=ledger.tip)
                    require(replayed.state["accounts"][owner]["balance"] == 99 and replayed.height == 3,
                            "live wallet disagrees with certified archive")
                    return {"account":owner,"chain_id":replayed.chain_id,"tip":replayed.tip,"height":replayed.height,
                            "balance":99,"archive_sha256":sha256(public.read_bytes()).hexdigest()}
                finally:
                    page.close()
            finally:
                server.shutdown()
                worker.join()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--chromium",default=which("chromium"))
    parser.add_argument("--live-wallet",action="store_true")
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright

    args.output.mkdir(parents=True,exist_ok=False)
    report = {"offline": []}
    launch = {"executable_path": args.chromium, "headless": True, "args": ["--disable-gpu"]}
    with sync_playwright() as automation:
        for language in ("en", "fr"):
            for width in (375, 1280):
                browser = automation.chromium.launch(**launch)
                try:
                    report["browser_version"] = browser.version
                    report["offline"].append(visit(browser, args.output, language, width))
                    print(f"Offline edition passed ({language}, {width}px)", flush=True)
                finally:
                    browser.close()
        (args.output / "offline.json").write_text(json.dumps(report, indent=2) + "\n")
        if args.live_wallet:
            browser = automation.chromium.launch(**launch)
            try:
                report["live_wallet"] = live_wallet(browser, args.output)
            finally:
                browser.close()
    (args.output / "report.json").write_text(json.dumps(report,indent=2) + "\n")
    print(args.output / "report.json")


if __name__ == "__main__":
    main()
