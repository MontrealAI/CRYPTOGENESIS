"""Automate actual WALLET forms on loopback. Use disposable test identities only."""
import os
from playwright.sync_api import sync_playwright
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_app import WalletServer
from qualification.ethereum_wallet_handoff import serving
from sovereign_compute.ethereum_intent import review


def authorize(app, actor, password, tx, chain, backup):
    server = WalletServer(app)
    with serving(server), sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = browser.new_page()
        page.on("response", lambda res: print(res.status, res.url.split("/")[-1], flush=True) if "/api/" in res.url else None)
        page.goto(server.origin + "/#" + server.token)
        page.locator("#language").click()
        page.evaluate("location.hash='vault'")
        page.locator("#backup-file").set_input_files({
            "name": "backup.json", "mimeType": "application/json", "buffer": canonical(backup)})
        page.fill("#restore-pass", password)
        page.fill("#restore-name", actor)
        with page.expect_response("**/api/restore") as restored:
            page.click("#restore-form button[type=submit]")
        if not restored.value.ok:
            raise ValueError("browser restore failed")
        draft, expected = review(app, actor, tx, chain_id=chain, max_fee=2100000)
        page.locator("#request-file").set_input_files({
            "name": "request.json", "mimeType": "application/json", "buffer": draft["request"].encode()})
        page.click("#import-form button")
        page.select_option("#sign-form .vault-choice", actor)
        page.fill("#sign-password", password)
        page.click("#sign-form button")
        with page.expect_response("**/api/assemble") as result:
            page.click("#assemble")
        packet = loads(result.value.json()["envelope"])
        browser.close()
        if packet["body"] != expected:
            raise ValueError("browser request mismatch")
        return packet


def verify(app, identity):
    server = WalletServer(app)
    with serving(server), sync_playwright() as driver:
        browser = driver.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        page = browser.new_page()
        page.on("response", lambda res: print(res.status, res.url.split("/")[-1], flush=True) if "/api/" in res.url else None)
        page.goto(server.origin + "/#" + server.token)
        with page.expect_response("**/api/overview") as overview:
            page.reload()
        if not overview.value.ok:
            raise ValueError("wallet overview")
        page.evaluate("location.hash='activity'")
        page.fill("#transaction-id", identity)
        with page.expect_response("**/api/verify") as result:
            page.click("#verify-form button")
        if result.value.json()["certificate"]["id"] != identity:
            raise ValueError("missing certified transaction")
        page.wait_for_selector("#verify-result")
        browser.close()
