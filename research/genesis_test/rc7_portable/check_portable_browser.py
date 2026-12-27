"""Move a pending TEST payment between two fresh installed wallets via Chromium.

Each language direction has a new disposable network, one lost admission
reply, two independent browser contexts and two distinct wallet directories.
Only the public network profile and the browser download cross to wallet B.
"""
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from cryptogenesis.wallet_network import profile_pin
from qualification import wallet_journey as journey
from check_browser import connect, visit
from check_console import monitored, running


def send_and_back_up(page, net, root, amount, download):
    connect(page, net, root)
    expect(page.locator("#trust-dot.verified")).to_have_count(1, timeout=30000)
    journey.select_account(page, "sponsor")
    journey.go(page, "send")
    page.locator("#recipient").fill("recipient")
    page.locator("#amount").fill(str(amount))
    review = journey.click_request(page, "prepare", '#send-form button[type="submit"]')["review"]
    assert review["recipient"] == "recipient" and int(review["total"]) == amount + 9
    identity = journey.authorise(page, (("authorize", "sponsor"),))["id"]
    net.deliver.clear()
    net.interrupt.set()
    reply = journey.click_request(page, "submit", "#submit-envelope")
    assert reply == {"id": identity, "delivery": "unknown"}
    assert net.pool.receipt(identity)["state"] == "queued"
    expect(page.locator("#outbox-list li code")).to_have_text(identity)

    journey.go(page, "vault")
    page.locator("#backup-vault").select_option("sponsor")
    page.locator("#backup-pass").fill(journey.PASSPHRASE)
    journey.save_download(page, '#backup-form button[type="submit"]', download)
    data = download.read_bytes()
    assert data and data != (root / "backup.json").read_bytes()
    assert journey.PASSPHRASE.encode() not in data
    return identity


def restore_and_check_pending(page, net, profile, fingerprint, download, identity, locale):
    # Do not call check_browser.connect here. It would create a second
    # sponsor backup. B must receive the file exported by A through the UI.
    expect(page.locator("#welcome")).to_be_visible(timeout=30000)
    journey.go(page, "settings")
    page.locator("#network-file").set_input_files(profile)
    page.locator("#network-pin").fill(fingerprint)
    page.locator("#network-origin").fill(net.origin)
    journey.click_request(page, "connect", '#network-form button[type="submit"]')
    expect(page.locator("#status-height")).to_have_text("1", timeout=90000)
    expect(page.locator("#trust-dot.verified")).to_have_count(1, timeout=30000)
    expect(page.locator("#outbox-list li")).to_have_count(0)
    journey.restore_vault(page, "sponsor", download)
    expect(page.locator("#interrupted-outbox")).to_be_visible(timeout=30000)
    page.locator("#interrupted-outbox a").click()
    expect(page.locator("#activity")).to_be_visible()
    row = page.locator("#outbox-list li")
    expect(row).to_have_count(1)
    expect(row.locator("code")).to_have_text(identity)
    button = row.locator("button")
    french = locale == "fr-CA"
    expect(row.locator("strong")).to_have_text("Identifiant restauré" if french else "Restored ID")
    expect(button).to_have_text("Vérifier" if french else "Verify")
    pending = journey.read_lookup(page, "verify", button,
                                  {"id": identity, "chain_id": net.initial.chain_id})
    assert pending["certificate"] is None and pending["gateway_report"] is None
    assert not pending["removable"]
    expect(page.locator("#transaction-id")).to_have_value(identity)
    expect(page.locator("#verify-result")).to_contain_text("Aucun reçu" if french else "No receipt")
    expect(page.locator("#forget-verified")).to_be_hidden()
    assert not net.deliver.is_set() and net.ledger.height == 1
    assert net.pool.receipt(identity)["state"] == "queued"


def run(root, stack, program, browser, source, destination, amount):
    net = journey.JourneyNetwork(root, stack, in_process=True)
    # Obtain the profile fingerprint independently of both uploaded files.
    fingerprint = profile_pin(net.profile)
    events = stack.enter_context(monitored())
    errors = []
    download = root / "portable.json"
    with running(program, root / "wallet-a") as url:
        page = visit(browser, url, source, errors)
        try:
            identity = send_and_back_up(page, net, root, amount, download)
        finally:
            page.close()

    # A has exited. No state directory or browser context is reused.
    assert events == [("POST", "/v1/transactions")]
    fresh = root / "wallet-b"
    assert not fresh.exists()
    with running(program, fresh) as url:
        page = visit(browser, url, destination, errors)
        try:
            restore_and_check_pending(page, net, root / "profile.json", fingerprint,
                                      download, identity, destination)
            assert events == [("POST", "/v1/transactions")]
            net.deliver.set()
            receipt = net.wait_receipt(identity)
            assert receipt["included_height"] == 2
            journey.sync(page)
            expect(page.locator("#status-height")).to_have_text("2", timeout=30000)
            certificate = journey.verify_receipt(page, identity, receipt, net.initial.chain_id)
            assert certificate["height"] == 2 and certificate["block_id"] == net.ledger.tip
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        finally:
            page.close()

    accounts = net.ledger.state["accounts"]
    assert accounts["recipient"]["balance"] == 1 + amount
    assert accounts["sponsor"]["nonce"] == 2
    assert events == [("POST", "/v1/transactions")]
    assert not errors and not net.error
    print("PASS portable TEST backup", source, "to", destination,
          "pending ID restored before delivery, H2 verified locally, one admission, no receipt queries")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    program = Path(sys.executable).parent / "sovereign-rc7-recovery"
    with sync_playwright() as driver:
        chromium = driver.chromium.launch()
        try:
            for source, destination, amount in (("en-CA", "fr-CA", 7), ("fr-CA", "en-CA", 13)):
                with TemporaryDirectory() as folder, ExitStack() as resources:
                    run(Path(folder), resources, program, chromium, source, destination, amount)
        finally:
            chromium.close()
