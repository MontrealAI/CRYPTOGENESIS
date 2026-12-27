"""Linux TEST. A loopback UI, ephemeral keys, native receipts and an in-memory sink."""
from contextlib import ExitStack
from hashlib import sha256
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import patch
import os
import sys

from cryptogenesis import wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import WalletServer, desktop_instance
from cryptogenesis.wallet_sdk import Vault, certify
from desktop import DesktopReview
from test_guard import network, request, signed, Sink


class Recorder(Sink):
    origin = "https://test.invalid"

    def __init__(self):
        super().__init__()
        self.queries = []

    def receipt(self, identity):
        self.queries.append(identity)
        return {"state": "reported"}


def exercise(root, stack, browser=None):
    net = network(4)
    chain = net.ledger.chain_id
    history = SimpleNamespace(chain_id=chain, ledger=lambda: net.ledger,
        receipt=lambda i: certify([s["native_block"] for s in net.seals], i))
    sink = Recorder()
    vault = Vault(root / "vault", net.ledger.crypto)
    stack.enter_context(desktop_instance(vault.root))
    app = DesktopReview(history, vault, sink)
    server = stack.enter_context(WalletServer(app))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    stack.callback(worker.join, 5)
    stack.callback(server.shutdown)
    errors = []

    def post(route, data, expected=200):
        with ExitStack() as resources:
            client = HTTPConnection(server.authority, timeout=12)
            resources.callback(client.close)
            client.request("POST", "/api/" + route, canonical(data), {
                "Authorization": "Bearer " + server.token,
                "Content-Type": "application/json", "Origin": server.origin})
            reply = client.getresponse()
            assert reply.status == expected, (route, reply.status, expected)
            return loads(reply.read())

    def visit(language):
        page = browser.new_page(locale=language, viewport={"width": 390, "height": 844})
        page.on("pageerror", lambda e: errors.append(type(e).__name__))
        page.goto(server.origin + "/#" + server.token)
        page.locator("#trust-dot.verified").wait_for(state="attached", timeout=15000)
        return page

    def signature(path):
        info = path.lstat()
        return (info.st_ino, info.st_nlink, info.st_mode, info.st_ctime_ns, sha256(path.read_bytes()).digest())

    if browser:
        from playwright.sync_api import expect
        stale = visit("fr-CA")
        expect(stale.locator("#interrupted-outbox")).to_be_hidden()
    first, second, other, later = [signed(net, f"actor-{i}") for i in range(4)]
    a, b, c, d = map(transaction_id, (first, second, other, later))
    rival = signed(net, "actor-1", 12)
    # Both crash layouts in one private directory under the normal Linux mask.
    app.local.stage(chain, second)
    folder = app.local._network(chain) / "pending"
    wallet.write_json(folder / ".cryptogenesis-11111111", first)
    os.link(folder / (b + ".json"), folder / ".cryptogenesis-22222222")
    before = {p: signature(p) for p in folder.iterdir()}
    net.include(first)

    summary = post("overview", {"account": ""})
    assert summary["pending"] == sorted([a, b])
    assert summary["outbox_review"] == {"incomplete": False, "interrupted": sorted([a, b])}
    for identity in (a, b):
        post("forget", {"id": identity, "chain_id": chain}, 400)
    assert post("retry", {"id": a}) == {"delivery": "verified", "id": a}
    post("retry", {"id": b}, 400)
    post("verify", {"id": a, "chain_id": "other"}, 400)
    assert post("verify", {"id": b, "chain_id": chain}) == {
        "certificate": None, "gateway_report": None, "removable": False}
    for field, invalid in [("chain_id", "other"), ("id", a), ("state", "reported")]:
        report = dict(history.receipt(a), id=b)
        report[field] = invalid
        with patch.object(history, "receipt", return_value=report):
            post("verify", {"id": b, "chain_id": chain}, 400)
            post("retry", {"id": b}, 400)
    post("submit", request(rival), 400)
    if browser:
        # Leave this tab on its old screen, then issue the original RPC.
        for route, arg in [("retry", {"id": b}), ("forget", {"id": b}), ("submit", request(rival))]:
            message = stale.evaluate("""async ([route, payload]) => {
              try { await rpc(route, payload); return "dispatched"; }
              catch (e) { return e.message; }
            }""", [route, arg])
            assert "Ne renvoyez pas" in message, (route, message)
    assert not sink.calls and not sink.queries
    # A separate payment is still available without exposing the held IDs.
    assert post("submit", request(other)) == {"id": c, "delivery": "unknown"}
    post("forget", {"id": c, "chain_id": chain}, 400)
    post("retry", {"id": c}, 400)
    assert not post("verify", {"id": c})["removable"]
    net.include(other)
    post("forget", {"id": c}, 400)
    post("forget", {"id": c, "chain_id": "other"}, 400)
    assert post("verify", {"id": c, "chain_id": chain})["removable"]
    assert sink.calls == [c] and not sink.queries
    print("PASS staged + linked IDs, stale routes, three mismatched receipts, one unrelated local delivery")
    if browser:
        for locale, heading, verify in (("fr-CA", "Vérifiez vos paiements", "Vérifier"),
                                        ("en-CA", "Check your saved payments", "Verify")):
            page = visit(locale)
            expect(page.locator("#interrupted-outbox")).to_contain_text(heading)
            page.locator("#interrupted-outbox a").click()
            expect(page.locator("#outbox-list button")).to_have_text([verify] * 3)
            expect(page.locator("#outbox-list strong")).to_have_text(
                ["Enregistrement interrompu" if locale.startswith("fr") else "Interrupted save"] * 2)
            expect(page.locator("#submit-envelope")).to_be_enabled()
            for identity, height in [(a, 1), (b, None), (c, 2)]:
                page.locator("#outbox-list li").filter(has_text=identity).locator("button").click()
                result = page.locator("#verify-result")
                expect(result).to_be_visible()
                expect(page.locator("#transaction-id")).to_have_value(identity)
                if height:
                    block = history.receipt(identity)["block_id"]
                    expect(result).to_contain_text(block)
                else:
                    expect(result).to_contain_text("Aucun reçu" if locale.startswith("fr") else "No receipt")
                assert page.locator("#forget-verified").is_visible() == (identity == c)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.locator("#language").click()
            expect(page.locator("#interrupted-outbox")).not_to_contain_text(heading)
            if locale == "en-CA":
                page.once("dialog", lambda dialog: dialog.accept())
                page.locator("#forget-verified").click()
                expect(page.locator("#outbox-list button")).to_have_count(2)
            page.close()
        print("PASS Chromium EN/FR, 390px, unknown and verified receipts, explicit removal of ordinary verified copy")
    else:
        assert post("forget", {"id": c, "chain_id": chain}) == {"id": c}
    assert not (folder / (c + ".json")).exists()
    # Interruption can happen after page load. Reject the subsequent submit
    # even though the prior snapshot showed a usable gateway.
    damaged = folder / ".cryptogenesis-33333333"
    damaged.write_bytes(b"{")
    damaged.chmod(0o600)
    summary = post("overview", {"account": ""})
    assert summary["pending"] == [] and summary["outbox_review"] == {"incomplete": True, "interrupted": []}
    assert post("verify", {"id": a, "chain_id": chain})["certificate"]["id"] == a
    post("submit", request(later), 400)
    if browser:
        stale.evaluate("""payload => {
          signed = payload;
          document.getElementById("submit-envelope").click();
        }""", request(later))
        expect(stale.locator("#outbox-incomplete")).to_be_visible()
        expect(stale.locator("#submit-envelope")).to_be_disabled()
        for locale, paused in [("fr-CA", "envois sont suspendus"), ("en-CA", "Sending is paused")]:
            page = visit(locale)
            expect(page.locator("#outbox-incomplete")).to_contain_text(paused)
            expect(page.locator("#submit-envelope")).to_be_disabled()
            expect(page.locator("#outbox-list button")).to_have_count(0)
            page.close()
        stale.close()
    assert {path: signature(path) for path in before} == before
    assert damaged.read_bytes() == b"{" and not errors
    assert sink.calls == [c] and d not in sink.calls and not sink.queries
    print("PASS malformed outbox held, retained files unchanged, no gateway lookups or duplicate submissions")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    os.umask(0o022)
    with TemporaryDirectory() as folder, ExitStack() as resources:
        if sys.argv[1:] == ["--http-only"]:
            exercise(Path(folder), resources)
        else:
            from playwright.sync_api import sync_playwright
            driver = resources.enter_context(sync_playwright())
            browser = driver.chromium.launch()
            resources.callback(browser.close)
            exercise(Path(folder), resources, browser)
