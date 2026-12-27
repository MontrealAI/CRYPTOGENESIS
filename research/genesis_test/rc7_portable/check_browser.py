"""Installed EN/FR wallet. Use disposable keys and the real loopback admission server."""
from contextlib import ExitStack
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

from cryptogenesis import wallet
from cryptogenesis.wallet_network import profile_pin
from qualification.wallet_journey import (JourneyNetwork, authorise, click_request,
    go, restore_vault, select_account, sync, verify_receipt)
from check_console import monitored, running


def visit(browser, url, locale, errors):
    page = browser.new_page(locale=locale, viewport={"width": 390, "height": 844})
    page.on("pageerror", lambda error: errors.append(type(error).__name__))
    page.goto(url)
    expect(page.locator('[data-t="testOnly"]')).to_contain_text(
        "TEST local" if locale == "fr-CA" else "TEST only")
    return page


def connect(page, net, root):
    profile, backup = root / "profile.json", root / "backup.json"
    wallet.write_json(profile, net.profile)
    wallet.write_json(backup, net.backup("sponsor"))
    expect(page.locator("#welcome")).to_be_visible(timeout=30000)
    go(page, "settings")
    page.locator("#network-file").set_input_files(profile)
    page.locator("#network-pin").fill(profile_pin(net.profile))
    page.locator("#network-origin").fill(net.origin)
    click_request(page, "connect", '#network-form button[type="submit"]')
    expect(page.locator("#status-height")).to_have_text("1", timeout=90000)
    restore_vault(page, "sponsor", backup)


def run(root, stack, program, browser):
    net = JourneyNetwork(root, stack, in_process=True)
    events = stack.enter_context(monitored())
    store = root / "wallet"
    errors, ids = [], set()
    for height, source, destination, amount in ((2, "en-CA", "fr-CA", 7), (3, "fr-CA", "en-CA", 13)):
        with running(program, store) as url:
            page = visit(browser, url, source, errors)
            if height == 2:
                connect(page, net, root)
            expect(page.locator("#trust-dot.verified")).to_have_count(1, timeout=30000)
            select_account(page, "sponsor")
            go(page, "send")
            page.locator("#recipient").fill("recipient")
            page.locator("#amount").fill(str(amount))
            review = click_request(page, "prepare", '#send-form button[type="submit"]')["review"]
            assert review["recipient"] == "recipient" and int(review["total"]) == amount + 9
            payment = authorise(page, (("authorize", "sponsor"),))
            identity = payment["id"]
            assert identity not in ids
            ids.add(identity)
            net.deliver.clear()
            net.interrupt.set()
            report = click_request(page, "submit", "#submit-envelope")
            assert report == {"id": identity, "delivery": "unknown"}
            expect(page.locator("#outbox-list li").filter(has_text=identity)).to_have_count(1)
            assert net.pool.receipt(identity)["state"] == "queued"
            page.close()
        # The wallet process has been killed. A new browser context and
        # language must recover the ID before a block is available.
        with running(program, store) as url:
            page = visit(browser, url, destination, errors)
            expect(page.locator("#interrupted-outbox")).to_be_visible(timeout=30000)
            page.locator("#interrupted-outbox a").click()
            row = page.locator("#outbox-list li").filter(has_text=identity)
            expect(row.locator("button")).to_have_text("Vérifier" if destination == "fr-CA" else "Verify")
            row.locator("button").click()
            expect(page.locator("#verify-result")).to_contain_text(
                "Aucun reçu" if destination == "fr-CA" else "No receipt")
            expect(page.locator("#forget-verified")).to_be_hidden()
            net.deliver.set()
            receipt = net.wait_receipt(identity)
            assert receipt["included_height"] == height
            sync(page)
            expect(page.locator("#status-height")).to_have_text(str(height), timeout=30000)
            result = verify_receipt(page, identity, receipt, net.initial.chain_id, inject_busy=True)
            assert result["height"] == height
            expect(page.locator("#forget-verified")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert events == [("POST", "/v1/transactions")] * (height - 1)
            print("PASS installed Chromium", source, "signed and lost reply,", destination,
                  "reopened and verified H" + str(height), "without resending")
            page.close()
    accounts = net.ledger.state["accounts"]
    assert accounts["recipient"]["balance"] == 21 and accounts["sponsor"]["nonce"] == 3
    assert len(ids) == 2 and len(events) == 2 and not errors and not net.error
    print("PASS four process starts, two local signatures, two native payments and no gateway receipt query")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    with TemporaryDirectory() as folder, ExitStack() as resources:
        driver = resources.enter_context(sync_playwright())
        chromium = driver.chromium.launch()
        resources.callback(chromium.close)
        run(Path(folder), resources, Path(sys.executable).parent / "sovereign-rc7-recovery", chromium)
