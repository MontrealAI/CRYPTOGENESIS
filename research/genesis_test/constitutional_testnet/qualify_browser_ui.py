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
