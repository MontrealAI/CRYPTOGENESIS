"""Disposable Linux TEST of the desktop hold, two languages and a stale tab."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock
import os

from playwright.sync_api import expect, sync_playwright

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import WalletApplication, WalletServer
from cryptogenesis.wallet_sdk import Vault, certify
from qualification.native_history import NativeHistory
from qualification.wallet_journey import JourneyNetwork


def stopped(operation, payload):
    try:
        operation(payload)
    except ValueError as error:
        assert str(error) == "interrupted outbox requires offline review"
    else:
        raise AssertionError("expected the interrupted outbox to block publication or removal")


def exercise(root, stack, browser):
    net = JourneyNetwork(root, stack, in_process=True)
    chain = net.initial.chain_id
    first = net.peers.seals[0]["native_block"]["body"]["transactions"][0]
    next_payment = net.payment("sponsor", "recipient", 2)
    other = net.payment("sponsor", "recipient", 3)
    signed_id, next_id = map(transaction_id, [first, next_payment])
    mirror = NativeHistory(net.initial.genesis, chain, lambda h: net.peers.seals[h - 1])
    stack.callback(mirror.close)
    mirror.advance(1, net.ledger.tip)
    history = SimpleNamespace(chain_id=chain, ledger=lambda: mirror.ledger,
                              receipt=lambda i: certify(mirror.blocks, i))
    gateway = Mock(origin=net.origin)
    gateway.receipt.return_value = {"state": "unknown"}
    app = WalletApplication(history, Vault(root / "vault", net.crypto), gateway)
    server = stack.enter_context(WalletServer(app))
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    stack.callback(worker.join, 5)
    stack.callback(server.shutdown)
    errors = []

    def visit(locale):
        page = browser.new_page(locale=locale, viewport={"width": 390, "height": 844})
        page.on("pageerror", lambda error: errors.append(type(error).__name__))
        page.goto(server.origin + "/#" + server.token)
        page.locator("#trust-dot.verified").wait_for(state="attached", timeout=12000)
        return page

    def snapshot():
        return {p.name: (p.stat().st_ino, p.stat().st_nlink, p.stat().st_mtime_ns,
                         p.stat().st_ctime_ns, sha256(p.read_bytes()).digest()) for p in folder.iterdir()}

    app.local.stage(chain, next_payment)
    folder = app.local._network(chain) / "pending"
    stale = visit("en-CA")
    stale.evaluate("location.hash='activity'")
    expect(stale.locator("#interrupted-outbox")).to_be_hidden()
    expect(stale.locator("#outbox-list button")).to_have_count(2)
    # Simulate a stopped writer before link, then a second one after link.
    hidden = folder / ".cryptogenesis-11111111"
    wallet.write_json(hidden, first)
    assert app.local.interrupted(chain) == {"ids": [signed_id]}
    assert app.local.interrupted(chain + "-other") is None
    os.link(folder / (next_id + ".json"), folder / ".cryptogenesis-22222222")
    before = snapshot()
    assert app.local.interrupted(chain) == {"ids": sorted([signed_id, next_id])}
    for call, arg in [(app.submit, {"envelope": canonical(other).decode()}),
                      (app.retry, {"id": next_id}), (app.forget, {"id": next_id})]:
        stopped(call, arg)
    stale.locator("#outbox-list button").first.click()
    expect(stale.locator("#notice")).to_contain_text("Keep all local files")
    for lang, pause, verify in [("fr-CA", "Envois suspendus", "Vérifier"),
                                ("en-CA", "Sending paused", "Verify")]:
        page = visit(lang)
        expect(page.locator("#interrupted-outbox")).to_contain_text(pause)
        page.locator("#interrupted-outbox a").click()
        expect(page.locator('#outbox [data-t="outboxGuide"]')).to_be_hidden()
        expect(page.locator("#outbox-list button")).to_have_text([verify, verify])
        expect(page.locator("#submit-envelope")).to_be_disabled()
        for identity in [next_id, signed_id]:
            row = page.locator("#outbox-list li").filter(has_text=identity)
            row.locator("button").click()
            result = page.locator("#verify-result")
            expect(result).to_be_visible()
            assert (mirror.ledger.tip in result.text_content()) == (identity == signed_id)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.locator("#language").click()
        expect(page.locator("#interrupted-outbox")).not_to_contain_text(pause)
        page.close()
    gateway.receipt.assert_not_called()
    assert snapshot() == before
    assert not gateway.submit.called and not errors
    print("PASS two staged IDs, one alias, verified and unknown receipts, two locales and stale retry")
    # Separate residue cases. Never modify the evidence above.
    alternate = WalletApplication(history, Vault(root / "other", net.crypto), gateway)
    directory = alternate.local._network(chain) / "pending"
    directory.mkdir(mode=0o700, parents=True)
    path = directory / ".cryptogenesis-33333333"
    for case in ("truncated", "wrong_chain", "symlink", "fifo", "public"):
        if case == "truncated":
            path.write_bytes(b"{")
            path.chmod(0o600)
        elif case == "wrong_chain":
            wallet.write_json(path, {**first, "body": {**first["body"], "chain_id": "elsewhere"}})
        elif case == "symlink":
            path.symlink_to(hidden)
        elif case == "fifo":
            os.mkfifo(path, 0o600)
        else:
            wallet.write_json(path, first)
            path.chmod(0o644)
        assert alternate.overview({"account": ""})["interrupted_outbox"] == {"ids": []}
        stopped(alternate.submit, {"envelope": canonical(next_payment).decode()})
        path.unlink()
    assert not gateway.submit.called and snapshot() == before
    # Positive control on the independent and now empty disposable directory.
    gateway.submit.return_value = {"state": "accepted"}
    report = alternate.submit({"envelope": canonical(next_payment).decode()})
    assert report["id"] == next_id and report["delivery"] == "reported"
    gateway.submit.assert_called_once_with(next_payment)
    alternate.forget({"id": next_id})
    assert alternate.local.pending(chain) == [] and not errors
    print("PASS five unreadable or mismatched fragments, no dispatch on hold, healthy control submitted to a mock once")


if __name__ == "__main__":
    with TemporaryDirectory() as folder, sync_playwright() as driver, ExitStack() as resources:
        browser = driver.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        resources.callback(browser.close)
        exercise(Path(folder), resources, browser)
