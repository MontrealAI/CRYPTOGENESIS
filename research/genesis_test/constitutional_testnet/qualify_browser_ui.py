"""Exercise the unchanged packaged browser wallet on disposable native proof packets.

The browser stays offline, uses a synthetic clock and receives only public
fixture data. No browser secret entry, external endpoint or actual launch.
"""
import json
from pathlib import Path
import subprocess


def exercise_ui(repo, root, chromium=None):
    from playwright.sync_api import expect, sync_playwright

    build = root / "browser-build"
    subprocess.run(["node", str(repo / "wallet-adapters/browser/build.mjs"), str(build)], check=True)
    html, = build.glob("*-browser.html")
    packets = [json.loads((root / name / "browser-fixture.json").read_bytes())
               for name in ("constitutional", "community-comparison")]

    def upload(page, selector, value):
        page.locator(selector).set_input_files({
            "name": "disposable-public-proof.json", "mimeType": "application/json",
            "buffer": json.dumps(value, separators=(",", ":")).encode("ascii")})

    def lost_registration(context, packet, lang):
        # Keep all traffic offline. Only the checkpoint is native. An inert
        # transport models an unanswered POST or a malformed success body.
        relay, = build.glob("*-browser-relay.html")
        page = context.new_page()
        page.add_init_script("Date.now = () => 1000000;")
        page.goto(relay.as_uri())
        upload(page, "#profile", packet["profile"])
        page.locator("#pin").fill(packet["profile_pin"])
        page.locator("#network button").click()
        expect(page.locator("#actions")).to_be_visible()
        page.locator("#gateway").fill("https://fixture.invalid")
        card = dict(schema="cryptogenesis.wallet.receive.v1",
                    chain_id=packet["profile"]["chain_id"], account="ecosystem")
        row = dict(chain_id=card["chain_id"], kind="sponsor_account",
                   actor="founder", payload=dict(account=card["account"]))
        offer = dict(schema="cryptogenesis.wallet.enrollment-offer.v1",
                     request=dict(transaction=row), checkpoint=packet["checkpoint"])
        page.evaluate("""([offer,drop]) => {
            window.calls = [];
            window.fetch = async (url, options) => {
                const path = new URL(url).pathname;
                calls.push([options.method, path]);
                if (path === '/v1/enrollment/offer') return new Response(offer);
                if (drop) throw new TypeError('reply lost');
                return new Response('{}');
            };
        }""", [json.dumps(offer, separators=(",", ":")), lang == "en-CA"])
        upload(page, "#enrollment-card", card)
        upload(page, "#enrollment-grant", {})
        with page.expect_download():
            page.locator("#enrollment-offer button").click()
        upload(page, "#enrollment-proof", [])
        page.locator("#enrollment-complete button").click()
        notice = "Do not submit again" if lang == "en-CA" else "Ne la soumettez pas de nouveau"
        expect(page.locator("#status")).to_contain_text(notice)
        expect(page.locator("#enrollment-complete")).to_be_hidden()
        expect(page.locator("#accounts")).to_have_value("ecosystem")
        expect(page.locator("#receipt-id")).to_be_hidden()
        if page.evaluate("window.calls") != [["POST", "/v1/enrollment/offer"],
                                             ["POST", "/v1/enrollment/complete"]]:
            raise ValueError("unexpected enrollment dispatch")
        page.close()

    successes = refusals = 0
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium)
        try:
            for lang, verified in (
                ("en-CA", "Witnessed transaction inclusion verified."),
                ("fr-CA", "Inclusion de la transaction attestée et vérifiée."),
            ):
                context = browser.new_context(locale=lang, offline=True)
                try:
                    lost_registration(context, packets[0], lang)
                    page = context.new_page()
                    page.add_init_script("Date.now = () => 1000000;")  # synthetic TEST clock
                    page.goto(html.as_uri())
                    expect(page.locator("#wallet")).to_be_visible()
                    expect(page.locator("html")).to_have_attribute("lang", lang[:2])
                    for idx, packet in enumerate(packets):
                        other = packets[1-idx]
                        upload(page, "#profile", packet["profile"])
                        page.locator("#profile-pin").fill(packet["profile_pin"])
                        page.locator("#network button[type=submit]").click()
                        expect(page.locator("#settlement")).to_be_visible()
                        page.locator("#settlement-id").fill(packet["expected_id"])
                        upload(page, "#settlement-file", packet["settlement"])
                        page.locator("#settlement button[type=submit]").click()
                        expect(page.locator("#wallet-status")).to_have_text(verified)
                        expect(page.locator("#settlement-record")).to_contain_text(packet["expected_id"])
                        successes += 1
                        page.locator("#settlement-id").fill(other["expected_id"])
                        upload(page, "#settlement-file", other["settlement"])
                        page.locator("#settlement button[type=submit]").click()
                        expect(page.locator("#wallet-status")).to_have_class("status error")
                        expect(page.locator("#settlement-record")).to_have_text("")
                        refusals += 1
                    # Switching the profile clears the old receipt, wallet and witness context.
                    upload(page, "#profile", packets[0]["profile"])
                    page.locator("#profile-pin").fill(packets[1]["profile_pin"])
                    page.locator("#network button[type=submit]").click()
                    expect(page.locator("#wallet-status")).to_have_class("status error")
                    expect(page.locator("#settlement")).to_be_hidden()
                    refusals += 1
                finally:
                    context.close()
        finally:
            browser.close()
    return {"scope": "packaged browser wallet, Chromium offline, synthetic proof clock",
            "languages": ["en-CA", "fr-CA"], "verified_receipts": successes,
            "cross_network_receipt_or_profile_refusals": refusals,
            "public_deployment": False, "browser_signing_or_recovery": "NOT TESTED"}
