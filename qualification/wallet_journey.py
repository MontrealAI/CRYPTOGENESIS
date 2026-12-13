"""Install and exercise the desktop wallet against a valueless, certified native network."""

from argparse import ArgumentParser
from base64 import b64decode
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
from subprocess import Popen, PIPE, run
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic, sleep, time
from types import SimpleNamespace

from cryptogenesis import archive, backup, economics, history, history_renewal, ledger, submission, wallet
from cryptogenesis._wallet_qrcode import QrCode
from cryptogenesis.codec import canonical
from cryptogenesis.wallet_network import PROFILE, profile_pin
from cryptogenesis.wallet_sdk import TRANSFER_HANDOFF
from qualification.checkpoint_sync import publish
from qualification.distributed_peer import leader, signed_message
from qualification.live_admission import LiveRoutes, submit
from qualification.native_relay import PeerRelay
from qualification.unified_network import SUSTAINED_SEAL_FORMAT, StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger


PASSPHRASE = "Disposable-qualification-passphrase-2026"
START_FUNDS = 9_007_199_254_740_993


class InterruptedHandler(submission.AdmissionHandler):
    def _json(self, status, record):
        if status == 202 and self.server.interrupt.is_set():
            self.server.interrupt.clear()
            self.close_connection = True
            return
        super()._json(status, record)


class SealingFixture:
    """Sign actual native certificates without running a POSIX validator process."""

    def __init__(self, initial, roles, keys):
        self.ledger, self.roles, self.keys = initial, roles, keys
        self.seals = []

    def include(self, envelope, *, timestamp=None):
        parent = self.ledger
        body = parent.prepare_block([envelope], timestamp=timestamp) if timestamp is not None else parent.prepare_block([envelope])
        from cryptogenesis.evolution_transitions import CONSENSUS_V2, proposer, uses
        from . import direct_round

        def signed(name, message):
            return wallet.sign_message(parent.crypto, self.keys[name], message)

        seats = self.roles[:parent.quorum]
        if uses(parent._state, "consensus", CONSENSUS_V2):
            leader_name = proposer(parent._state, body["height"])
            seats = [leader_name, *(name for name in self.roles if name != leader_name)][:parent.quorum]
            block = {"body": body, "certificate": {name: signed(name, parent.finality_message(body)) for name in seats}}
            seal = {"format": direct_round.FORMAT, "native_block": block}
            self.ledger = verify_certified(parent, seal)
            self.seals.append(seal)
            return
        rules = LiveRoutes(parent, governed=True)
        commitment = rules.add(body)

        def votes(kind):
            return {name: signed(name, signed_message(rules, {"kind": kind, "validator": name, "round": 0,
                                                             "proposal": commitment})) for name in seats}

        announcement = {"kind": "proposal", "validator": leader(self.roles, 0, parent.height + 1),
                        "round": 0, "proposal": commitment, "prior": -1}
        proposal = {**announcement, "signatures": signed(announcement["validator"], signed_message(rules, announcement))}
        phases = {phase + "s": {"round": 0, "phase": phase, "proposal": commitment, "signatures": votes(phase)}
                  for phase in ("prevote", "precommit")}
        block = {"body": body, "certificate": {name: signed(name, parent.finality_message(body)) for name in seats}}
        seal = {"format": SUSTAINED_SEAL_FORMAT, "anchor": rules.anchor, "proposal": proposal, **phases,
                "timeouts": [], "prior_prevotes": None, "native_block": block,
                "candidates": [body], "lock_observations": []}
        self.ledger = verify_certified(parent, seal)
        self.seals.append(seal)


class JourneyNetwork:
    def __init__(self, root, resources, *, in_process=False, fee_sponsorship=False):
        self.root, self.resources = root, resources
        self.in_process = in_process
        self.roles = tuple(f"validator-{n}" for n in range(4))
        self.governors = tuple(f"governor-{n}" for n in range(4))
        self.crypto = StandardCrypto()
        payees = {role: f"payee-{role}" for role in self.roles} if fee_sponsorship else {}
        accounts = ("sponsor", "recipient", "treasury", *payees.values())
        identities = (*accounts, *self.roles, *self.governors)
        self.keys = {name: wallet.new_keys(self.crypto, ledger.PQ_ONLY_ALGORITHMS) for name in identities}

        def policy(name):
            return ledger.make_policy(self.keys[name].values())

        genesis = ledger.make_genesis(
            {name: {"balance": START_FUNDS + 100_000 if name == "sponsor" else 0, "policy": policy(name)}
             for name in accounts},
            {name: policy(name) for name in self.roles}, name="SOVEREIGN valueless wallet acceptance",
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={name: policy(name) for name in self.governors},
            native_fees={"collector": "treasury", "transfer": 9, "registration": 14,
                         **({"sponsorship": ledger.FEE_SPONSORSHIP} if fee_sponsorship else {})},
            validator_economics={"share_bps": 5_000, "payees": payees} if fee_sponsorship else None,
            native_batch={"max_transfers": 4, "collect_ms": 1300},
        )
        self.initial = StandardNativeLedger(genesis, self.crypto)
        self.ledger = self.initial
        if in_process:
            self.peers = SealingFixture(self.initial, self.roles, self.keys)
        else:
            from qualification.live_admission_campaign import LiveNetwork

            self.peers = self.resources.enter_context(LiveNetwork(root / "peers", self.initial,
                {name: self.keys[name] for name in self.roles}, tls=True))
            self.ingress = root / "peers" / self.roles[0]
            self.peers.start(self.roles)
        self.lock = Lock()
        self.interrupt, self.deliver, self.done = Event(), Event(), Event()
        self.deliver.set()
        self.error = None
        first = self.payment("sponsor", "recipient", 1)
        self.first_transaction = submission.transaction_id(first)
        if in_process:
            self.peers.include(first)
        else:
            assert submit(self.ingress, first, standard=True)["accepted"]
            self.peers.collect(1, self.roles)
        self.ledger = self.peers.ledger
        self.mirror, self.seals, self.trust = root / "mirror", root / "mirror/seals", root / "trust"
        self._publish(1)
        self.witness_policy, witness_keys = history_renewal._fixture_policy(
            self.initial.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.crypto)
        self.witness_pin = history.policy_digest(self.witness_policy)
        history_input = root / "history.jsonl"
        archive.write_archive(history_input, genesis, [self.peers.seals[0]["native_block"]])
        now = int(time())
        # The installed journey can exceed 15 minutes on a hosted runner.
        # Keep its signed TEST checkpoint within the fixture's pinned policy.
        valid_until = now + self.witness_policy["maximum_age_seconds"]
        checkpoint = history.create_statement(history_input, self.witness_policy, self.witness_pin,
            expected_tip=self.ledger.tip, issued_at=now, valid_until=valid_until, backend=self.crypto)
        bundle = history.assemble([history._sign(name, keys, checkpoint, self.witness_policy, self.crypto)
            for name, keys in list(witness_keys.items())[:self.witness_policy["witness_threshold"]]])
        if not in_process:
            history_renewal.bootstrap(self.trust, history_input, self.witness_policy, self.witness_pin, bundle,
                                      at_unix=now)
        self.bundle_path = root / "bundle.json"
        wallet.write_json(self.bundle_path, bundle)
        self.profile = {"schema": PROFILE, "chain_id": self.initial.chain_id, "genesis": genesis,
                        "witness_policy": self.witness_policy, "witness_pin": self.witness_pin, "minimum_height": 1}
        self.pool = submission.TransactionPool(root / "pool", self.initial.chain_id)
        view = SimpleNamespace(current=self._fixture_head) if in_process else submission.NativeWitnessedView(
            genesis, self.initial.chain_id, self.trust, self.mirror / "head.json", self.seals)
        server = self.resources.enter_context(submission.AdmissionServer(0, view, self.pool,
            submission.PublicSync(root / "snapshot", self.bundle_path, self.seals)))
        server.RequestHandlerClass, server.interrupt = InterruptedHandler, self.interrupt
        publish(self.ledger, root / "snapshot")
        self.origin = f"http://127.0.0.1:{server.server_port}"
        if not in_process:
            self.relay = PeerRelay(genesis, self.initial.chain_id, head=self.mirror / "head.json", seals=self.seals,
                                   intake=SimpleNamespace(offer=lambda item: submit(self.ingress, item, standard=True)))
        http = Thread(target=server.serve_forever, daemon=True)
        http.start()
        self.resources.callback(http.join, 8)
        self.resources.callback(server.shutdown)
        worker = Thread(target=self._fixture_relay if in_process else self._relay, daemon=True)
        worker.start()
        self.resources.callback(worker.join, 35)
        self.resources.callback(self.done.set)

    def payment(self, owner, to, amount):
        body = self.ledger.transaction("transfer", owner, {"to": to, "amount": amount})
        return ledger.envelope(body, wallet.sign_message(self.crypto, self.keys[owner], ledger.tx_message(body)))

    def _publish(self, height):
        wallet.write_json(self.seals / f"{height:08d}.json", self.peers.seals[height - 1])
        wallet.write_json(self.mirror / "head.json", {"height": height, "tip": self.ledger.tip}, replace=True)

    def _relay(self):
        try:
            while not self.done.is_set():
                if self.deliver.is_set():
                    step = self.pool.drive_native(self.relay.snapshot, self.relay.offer, self.trust, batch=True)
                    outcomes = step.get("deliveries", [step])
                    if any(item.get("peer_accepted") for item in outcomes):
                        height = self.ledger.height + 1
                        self.peers.collect(height, self.roles)
                        with self.lock:
                            self.ledger = self.peers.ledger
                            self._publish(height)
                self.done.wait(.15)
        except Exception as error:
            self.error = error

    def _fixture_relay(self):
        try:
            while not self.done.is_set():
                if self.deliver.is_set():
                    blocks = [seal["native_block"] for seal in self.peers.seals]
                    plans = self.pool._plans(self.ledger, blocks, reserve=False, count=1)
                    if plans:
                        self.peers.include(plans[0][1]["transactions"][0])
                        with self.lock:
                            self.ledger = self.peers.ledger
                            self._publish(self.ledger.height)
                self.done.wait(.15)
        except Exception as error:
            self.error = error

    def _fixture_head(self):
        with self.lock:
            return self.ledger

    def wait_receipt(self, identity):
        deadline = monotonic() + 80
        while monotonic() < deadline:
            if self.error:
                raise self.error
            item = self.pool.receipt(identity)
            if item and item["state"] == "certified":
                return item
            sleep(.15)
        raise TimeoutError("native peers did not publish the exact transfer certificate")

    def backup(self, name):
        return backup._seal(canonical(wallet.wallet_document(self.keys[name])), PASSPHRASE)


def click_request(page, action, target):
    with page.expect_response(lambda response: response.url.endswith("/api/" + action), timeout=90_000) as event:
        page.locator(target).click()
    result = event.value
    assert result.ok, (action, result.status, result.body()[:250])
    return result.json()


def go(page, view):
    page.locator(f'#navigation a[href="#{view}"]').click()
    page.locator(f"#{view}").wait_for(state="visible")


def select_account(page, name, *, watch=False):
    go(page, "overview")
    page.locator("#account-id").fill(name)
    click_request(page, "track" if watch else "overview",
        "#watch-account" if watch else "#account-form button[type=submit]")
    from playwright.sync_api import expect
    expect(page.locator("#active-account")).to_have_text(name, timeout=30_000)


def authorise(page, credentials):
    for role, vault in credentials:
        page.locator("#sign-role").select_option(role)
        page.locator('#sign-form select[name="vault"]').select_option(vault)
        page.locator("#sign-password").fill(PASSPHRASE)
        click_request(page, "sign", '#sign-form button[type="submit"]')
    return click_request(page, "assemble", "#assemble")


def sync(page):
    go(page, "settings")
    return click_request(page, "sync", "#sync-network")


WALLET_BUSY = {"error": "wallet is processing another operation"}


def read_lookup(page, action, button, payload, *, inject_busy=False):
    """Observe one user click. Only the wallet may retry a refused read."""
    from playwright.sync_api import expect

    route_path = "/api/" + action
    pattern = "**" + route_path
    attempts = []
    intercepted = 0

    def observe(response):
        if response.url.endswith(route_path):
            attempts.append(response)

    def refuse_first(route):
        # Keep the route installed until the client settles. Removing a
        # one-shot route can lose the response event for an immediate retry.
        nonlocal intercepted
        intercepted += 1
        if intercepted == 1:
            route.fulfill(status=503, json=WALLET_BUSY)
        else:
            route.continue_()

    if inject_busy:
        page.route(pattern, refuse_first)
    page.on("response", observe)
    try:
        with page.expect_response(pattern, timeout=90_000):
            button.click(timeout=90_000)
        # The wallet re-enables the control after the lookup ends.
        # Inspect response bodies only after the browser has finished them.
        expect(button).to_be_enabled(timeout=90_000)
    finally:
        page.remove_listener("response", observe)
        if inject_busy:
            page.unroute(pattern, refuse_first)

    statuses = [response.status for response in attempts]
    assert 1 <= len(attempts) <= 2, statuses
    if inject_busy:
        assert intercepted == len(attempts) == 2, (intercepted, statuses)
    if len(attempts) == 2:
        assert attempts[0].status == 503 and attempts[0].json() == WALLET_BUSY
    assert all(item.request.post_data_json == payload for item in attempts)
    response = attempts[-1]
    assert response.ok, (response.status, response.body()[:250])
    return response.json()


def receiving_address(page, account, *, inject_busy=False):
    from playwright.sync_api import expect

    page.locator("#address-account").fill(account)
    button = page.locator('#address-form button[type="submit"]')
    result = read_lookup(page, "address", button, {"account": account}, inject_busy=inject_busy)
    expect(page.locator("#address-result")).to_be_visible(timeout=30_000)
    return result["address"]


def verify_lookup(page, button, identity, chain, block, *, inject_busy=False):
    from playwright.sync_api import expect

    result = read_lookup(page, "verify", button, {"id": identity, "chain_id": chain}, inject_busy=inject_busy)
    certificate = result["certificate"]
    assert (certificate["id"], certificate["block_id"]) == (identity, block)
    assert certificate["chain_id"] == chain and certificate["state"] == "verified"
    result = page.locator("#verify-result")
    expect(result).to_be_visible(timeout=30_000)
    expect(result).to_contain_text(block, timeout=30_000)
    return certificate


def verify_receipt(page, identity, expected, chain, *, inject_busy=False):
    go(page, "activity")
    page.locator("#transaction-id").fill(identity)
    button = page.locator('#verify-form button[type="submit"]')
    return verify_lookup(page, button, identity, chain, expected["included_block"], inject_busy=inject_busy)


def check_receipt_refusals(page, identity, chain):
    """Verify never falls back to a stale success or retries another error."""
    from playwright.sync_api import expect

    field = page.locator("#transaction-id")
    button = page.locator('#verify-form button[type="submit"]')
    result = page.locator("#verify-result")
    expect(result).to_be_visible()
    lookup = {"id": identity, "chain_id": chain}
    for error, limit in ((WALLET_BUSY, 2), ({"error": "other failure"}, 1)):
        requests = []

        def refuse(route):
            requests.append(route.request.post_data_json)
            route.fulfill(status=503, json=error)

        page.route("**/api/verify", refuse)
        try:
            button.click()
            expect(button).to_be_enabled()
            expect(result).to_be_hidden()
            expect(page.locator('#notice[data-error="true"]')).to_be_visible()
            assert requests == [lookup] * limit
        finally:
            page.unroute("**/api/verify", refuse)

    # Deliver the real certificate only after the user has changed the query.
    held = []
    page.route("**/api/verify", lambda route: held.append(route), times=1)
    with page.expect_request("**/api/verify"):
        button.click()
    route, = held
    assert route.request.post_data_json == lookup
    field.fill("")
    response = route.fetch(timeout=90_000)
    assert response.ok and response.json()["certificate"]["id"] == identity
    route.fulfill(response=response)
    expect(button).to_be_enabled(timeout=90_000)
    expect(result).to_be_hidden()
    expect(page.locator("#notice")).to_be_hidden()


def verify_received_refresh(page, identity, receipt, chain):
    from playwright.sync_api import expect

    row = page.locator("#activity-list li").filter(has=page.get_by_text("Reçu 31", exact=True))

    def verify_visible_payment(*, inject_busy=False):
        expect(row).to_have_count(1, timeout=90_000)
        verify_lookup(page, row.get_by_role("button"), identity, chain, receipt["included_block"],
                      inject_busy=inject_busy)

    verify_visible_payment()
    go(page, "receive")
    held = []
    page.route("**/api/activity", lambda route: held.append(route), times=1)
    with page.expect_request("**/api/activity", timeout=90_000):
        go(page, "activity")
    expect(row).to_be_visible()
    route, = held
    assert route.request.post_data_json == {"account": "recipient", "before": None}
    refreshed = route.fetch(timeout=90_000)
    assert refreshed.ok, refreshed.status
    assert any(item["id"] == identity and item["block_id"] == receipt["included_block"]
               for item in refreshed.json()["entries"])
    expect(row).to_be_visible()
    with page.expect_response("**/api/activity", timeout=90_000):
        route.fulfill(response=refreshed)
    verify_visible_payment()
    expect(row).to_be_visible()
    # Exercise the same retained row once more. Only the first refusal is
    # injected. The retry must obtain its certificate from the running wallet.
    verify_visible_payment(inject_busy=True)
    expect(row).to_be_visible()


def commit(page, fixture, identity):
    result = click_request(page, "submit", "#submit-envelope")
    assert result["id"] == identity and result["delivery"] == "reported"
    receipt = fixture.wait_receipt(identity)
    sync(page)
    verify_receipt(page, identity, receipt, fixture.initial.chain_id)
    return receipt


def save_download(page, button, destination):
    with page.expect_download(timeout=50_000) as event:
        page.locator(button).click()
    event.value.save_as(destination)


def new_vault(page, name):
    go(page, "vault")
    page.locator("#vault-name").fill(name)
    page.locator("#vault-pass").fill(PASSPHRASE)
    page.locator("#vault-confirm").fill(PASSPHRASE)
    click_request(page, "create", '#create-form button[type="submit"]')


def restore_vault(page, name, source):
    go(page, "vault")
    page.locator("#restore-name").fill(name)
    page.locator("#backup-file").set_input_files(source)
    page.locator("#restore-pass").fill(PASSPHRASE)
    click_request(page, "restore", '#restore-form button[type="submit"]')


def check_backup(page, source, expected, text):
    from playwright.sync_api import expect

    go(page, "vault")
    page.locator("#backup-file").set_input_files(source)
    page.locator("#restore-pass").fill(PASSPHRASE)
    checked = click_request(page, "check-backup", "#check-backup")
    assert checked["status"] == expected, checked
    expect(page.locator("#notice")).to_contain_text(text)
    expect(page.locator("#restore-pass")).to_have_value("")
    return checked


def import_qr_handoff(page, proposal):
    qr = QrCode.encode_text(proposal.read_text(encoding="ascii"), QrCode.Ecc.MEDIUM)
    matrix = ["".join("1" if qr.get_module(x, y) else "0" for x in range(qr.get_size()))
              for y in range(qr.get_size())]
    png = page.evaluate("""matrix => {
        drawQr(matrix);
        return document.getElementById("address-qr").toDataURL("image/png").split(",")[1];
    }""", matrix)
    with page.expect_response("**/api/prepare-handoff", timeout=90_000) as event:
        page.locator("#handoff-qr-file").set_input_files({"name": "transfer.png", "mimeType": "image/png",
                                                        "buffer": b64decode(png)})
    return event.value


def exercise_fee_sponsorship(page, fixture, root):
    before = fixture.ledger.state["accounts"]
    amount = before["recipient"]["balance"]
    backup_path = root / "recipient-backup.json"
    wallet.write_json(backup_path, fixture.backup("recipient"))
    restore_vault(page, "recipient", backup_path)
    select_account(page, "recipient")
    go(page, "send")
    page.locator("#recipient").fill("new-owner")
    page.locator("#amount").fill(str(amount))
    page.locator("#fee-sponsor").fill("sponsor")
    review = click_request(page, "prepare", '#send-form button[type="submit"]')["review"]
    assert review["fee_sponsor"] == "sponsor" and review["total"] == str(amount)
    assert review["fee"] == str(fixture.ledger.genesis["native_fees"]["transfer"])
    assembled = authorise(page, (("authorize", "recipient"), ("sponsor", "sponsor")))
    certified = commit(page, fixture, assembled["id"])
    assert fixture.pool.submit(json.loads(assembled["envelope"]), fixture.ledger) == certified
    after = fixture.ledger.state["accounts"]
    assert after["recipient"]["balance"] == 0
    assert after["new-owner"]["balance"] == before["new-owner"]["balance"] + amount
    assert after["sponsor"]["balance"] == before["sponsor"]["balance"] - int(review["fee"])
    assert all(after[name]["nonce"] == before[name]["nonce"] + 1 for name in ("sponsor", "recipient"))
    return {"receipt": certified, "amount_base_units": str(amount), "fee_base_units": review["fee"],
            "payer": "sponsor", "owner": "recipient", "exact_retry": True}


def migration(page, kind, replacement, authorize, fixture):
    go(page, "vault")
    page.locator("#migration-action").select_option(kind)
    page.locator("#replacement-vault").select_option(replacement)
    reviewed = click_request(page, "prepare", '#migration-form button[type="submit"]')
    assert reviewed["review"]["new_keys"]
    prepared = authorise(page, (("authorize", authorize), ("proof", replacement)))
    commit(page, fixture, prepared["id"])
    return prepared["id"]


def exercise(page, fixture, store, root, output):
    from playwright.sync_api import expect

    profile_file, sponsor_backup = root / "profile.json", root / "sponsor.json"
    wallet.write_json(profile_file, fixture.profile)
    wallet.write_json(sponsor_backup, fixture.backup("sponsor"))
    expect(page.locator("#welcome")).to_be_visible(timeout=30_000)
    assert check_backup(page, sponsor_backup, "local", "passed a local check") == {"status": "local"}
    assert not list((store / "vault").glob("*.json"))
    go(page, "settings")
    page.locator("#network-file").set_input_files(profile_file)
    page.locator("#network-pin").fill(profile_pin(fixture.profile))
    page.locator("#network-origin").fill(fixture.origin)
    click_request(page, "connect", '#network-form button[type="submit"]')
    expect(page.locator("#status-height")).to_have_text("1", timeout=90_000)
    restore_vault(page, "sponsor", sponsor_backup)
    select_account(page, "sponsor")
    go(page, "activity")
    expect(page.locator("#activity-scope")).to_have_text("History verified from block 2")
    assert click_request(page, "sync-archive", "#sync-archive") == {"retained_from": 1}
    expect(page.locator("#activity-scope")).to_have_text("History verified from the first block")
    # Check the manual entry path too. Its second response must come from the wallet.
    verify_receipt(page, fixture.first_transaction, {"included_block": fixture.ledger.tip},
                   fixture.initial.chain_id, inject_busy=True)
    check_receipt_refusals(page, fixture.first_transaction, fixture.initial.chain_id)
    go(page, "vault")

    page.locator("#new-name").fill("new-owner")
    page.locator("#new-pass").fill(PASSPHRASE)
    page.locator("#new-confirm").fill(PASSPHRASE)
    click_request(page, "open-account", '#new-account-form button[type="submit"]')
    card = root / "receive.json"
    save_download(page, "#new-card-save", card)
    select_account(page, "sponsor")
    go(page, "send")
    page.locator("#new-card").set_input_files(card)
    page.locator("#seed-amount").fill(str(START_FUNDS))
    reviewed = click_request(page, "prepare", '#sponsor-form button[type="submit"]')
    assert reviewed["review"]["amount"] == str(START_FUNDS)
    funding = authorise(page, (("authorize", "sponsor"), ("proof", "new-owner")))
    commit(page, fixture, funding["id"])

    select_account(page, "new-owner")
    expect(page.locator("#balance")).to_have_text("9,007,199,254,740,993", timeout=30_000)
    page.screenshot(path=output / "wallet-desktop.png", full_page=True)
    go(page, "receive")
    verified_address = receiving_address(page, "recipient")
    qr_image = root / "address.png"
    save_download(page, "#save-qr", qr_image)
    page.screenshot(path=output / "wallet-receive.png", full_page=True)
    go(page, "send")
    page.locator("#qr-file").set_input_files(qr_image)
    expect(page.locator("#recipient")).to_have_value(verified_address, timeout=30_000)
    proposal = root / "handoff.json"
    wallet.write_json(proposal, {"schema": TRANSFER_HANDOFF, "chain_id": fixture.initial.chain_id,
        "actor": "new-owner", "recipient": verified_address, "amount": "31", "fee": "9"})
    page.locator('#send-form summary').click()
    page.locator("#transfer-handoff").set_input_files(proposal)
    imported = click_request(page, "prepare-handoff", "#review-handoff")
    page.locator("#close-review").click()
    wrong_chain = root / "wrong-chain-proposal.json"
    wallet.write_json(wrong_chain, {**wallet.read_json(proposal), "chain_id": fixture.initial.chain_id[::-1]})
    refused = import_qr_handoff(page, wrong_chain)
    assert refused.status == 400 and "pinned network" in refused.json()["error"]
    expect(page.locator("#review-dialog")).to_be_hidden()
    from_qr = import_qr_handoff(page, proposal)
    assert from_qr.ok and from_qr.json() == imported
    page.locator("#close-review").click()
    page.locator("#amount").fill("31")
    reviewed = click_request(page, "prepare", '#send-form button[type="submit"]')
    assert reviewed["review"]["recipient"] == "recipient" and reviewed["review"]["total"] == "40"
    assert imported == reviewed
    payment = authorise(page, (("authorize", "new-owner"),))

    fixture.deliver.clear()
    fixture.interrupt.set()
    result = click_request(page, "submit", "#submit-envelope")
    assert result == {"id": payment["id"], "delivery": "unknown"}
    action = page.locator("#outbox-list li").filter(has_text=payment["id"]).get_by_role("button", name="Retry")
    with page.expect_response(lambda result: result.url.endswith("/api/retry"), timeout=30_000) as event:
        action.click()
    retry = event.value.json()
    assert retry["id"] == payment["id"] and retry["gateway_report"] == "queued"
    fixture.deliver.set()
    receipt = fixture.wait_receipt(payment["id"])
    sync(page)
    verify_receipt(page, payment["id"], receipt, fixture.initial.chain_id)
    go(page, "activity")
    expect(page.locator("#activity-list")).to_contain_text("Sent 31", timeout=30_000)

    backup_file = root / "encrypted-backup.json"
    go(page, "vault")
    page.locator("#backup-vault").select_option("new-owner")
    save_download(page, '#backup-form button[type="submit"]', backup_file)
    files_before = {p.name: p.read_bytes() for p in (store / "vault").glob("*.json")}
    assert check_backup(page, backup_file, "spending", "certified spending policy")["tip"] == fixture.ledger.tip
    assert {p.name: p.read_bytes() for p in (store / "vault").glob("*.json")} == files_before
    restore_vault(page, "restored-owner", backup_file)
    (store / "vault/new-owner.json").rename(root / "original-vault-retained-by-test.json")
    new_vault(page, "rotated")
    rotated = migration(page, "rotate", "rotated", "restored-owner", fixture)
    check_backup(page, backup_file, "mismatch", "neither the spending nor the recovery policy")
    new_vault(page, "emergency")
    recovery = migration(page, "set_recovery", "emergency", "rotated", fixture)
    recovery_backup = root / "emergency-backup.json"
    go(page, "vault")
    page.locator("#backup-vault").select_option("emergency")
    save_download(page, '#backup-form button[type="submit"]', recovery_backup)
    check_backup(page, recovery_backup, "recovery", "enrolled recovery policy")
    (store / "vault/rotated.json").rename(root / "lost-credential-retained-by-test.json")
    new_vault(page, "recovered")
    recovered = migration(page, "recover", "recovered", "emergency", fixture)
    check_backup(page, recovery_backup, "mismatch", "neither the spending nor the recovery policy")
    select_account(page, "recipient", watch=True)
    assert fixture.ledger.state["accounts"]["new-owner"]["balance"] == START_FUNDS - 40
    assert fixture.ledger.state["accounts"]["new-owner"]["policy"]["version"] == 3
    assert "recovery" not in fixture.ledger.state["accounts"]["new-owner"]
    assert fixture.ledger.state["accounts"]["recipient"]["balance"] == 32
    return {"funded": funding["id"], "transferred": payment["id"], "rotated": rotated,
            "recovery_prepared": recovery, "recovered": recovered, "replayed_exact_retry": True,
            "verified_activity": True, "verified_pre_checkpoint_activity": True,
            "qr_read_verified": True, "transfer_handoff_exact_review": True,
            "transfer_qr_exact_review": True, "wrong_chain_qr_refused": True,
            "backup_offline_spending_recovery_verified": True, "retired_backup_keys_refused": True,
            "height": fixture.ledger.height}


def main(argv=None):
    from playwright.sync_api import expect, sync_playwright

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wallet-launcher", type=Path, required=True)
    parser.add_argument("--wallet-entry", type=Path, help="entry script for a packaged Python launcher")
    parser.add_argument("--certificate-fixture", action="store_true", help="local exact native certificates without POSIX peers")
    parser.add_argument("--fee-sponsorship", action="store_true",
                        help="exercise co-signed native transfers and reconcile validator compensation")
    parser.add_argument("--chromium", type=Path, help="override the pinned Playwright Chromium executable")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    windows = os.name == "nt"
    if windows and not (args.wallet_entry and args.certificate_fixture):
        parser.error("Windows qualification needs the installed entry and certificate fixture")
    launcher = (args.wallet_launcher, "-IB", args.wallet_entry) if args.wallet_entry else (args.wallet_launcher,)
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="sovereign-wallet-journey-") as temporary, ExitStack() as resources:
        root = Path(temporary)
        fixture = JourneyNetwork(root, resources, in_process=args.certificate_fixture, fee_sponsorship=args.fee_sponsorship)
        store = root / "installed-wallet"
        command = (*launcher, "--data-dir", store, "--valueless-loopback-gateway")
        with Popen(command,
                   stdout=PIPE, text=True) as process:
            try:
                local = process.stdout.readline().strip()
                assert local.startswith("http://127.0.0.1:")
                if windows:
                    second = run(command, timeout=15, capture_output=True, text=True)
                    assert second.returncode == 2 and "already open" in second.stderr
                else:
                    browser_probe = root / "browser-probe"
                    capture = root / "browser-capture.txt"
                    browser_probe.write_text(
                        '#!/bin/sh\nprintf "%s\\n" "$1" > "$SOVEREIGN_BROWSER_CAPTURE"\n', encoding="ascii")
                    browser_probe.chmod(0o700)
                    run((*command, "--launch"),
                        env={**os.environ, "BROWSER": str(browser_probe), "SOVEREIGN_BROWSER_CAPTURE": str(capture)},
                        check=True, timeout=15, capture_output=True)
                    assert capture.read_text(encoding="ascii").strip() == local
                with sync_playwright() as engine:
                    browser = engine.chromium.launch(executable_path=args.chromium)
                    desktop = browser.new_page(viewport={"width": 1440, "height": 920}, accept_downloads=True)
                    desktop.goto(local)
                    result = exercise(desktop, fixture, store, root, args.output)
                    # An idle overview can start another network sync every 45 s.
                    # Keep both windows open, but drain desktop work before the
                    # mobile checks deliberately consume the one busy retry.
                    go(desktop, "receive")
                    expect(desktop.locator("#watch-account")).to_be_enabled(timeout=30_000)
                    expect(desktop.locator("#sync-network")).to_be_enabled(timeout=30_000)
                    expect(desktop.locator("#active-account")).to_have_text("recipient")
                    mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
                    waiting = []

                    def delay_initial_overview(request):
                        if not waiting:
                            waiting.append(request)
                        else:
                            request.continue_()

                    mobile.route("**/api/overview", delay_initial_overview)
                    with mobile.expect_request("**/api/overview"):
                        mobile.goto(local)
                    mobile.locator("#account-id").fill("recipient")
                    overview_attempts = []

                    def observe_overview(response):
                        if response.url.endswith("/api/overview"):
                            overview_attempts.append(response)

                    mobile.on("response", observe_overview)
                    try:
                        # Reproduce the real cross-window pre-admission refusal.
                        # The second response must come from the actual wallet,
                        # not a fixture that marks the network verified.
                        with mobile.expect_response(
                                lambda response: response.url.endswith("/api/overview") and response.ok,
                                timeout=30_000):
                            waiting[0].fulfill(status=503, json=WALLET_BUSY)
                        expect(mobile.locator("#trust-dot.verified")).to_be_visible(timeout=30_000)
                        expect(mobile.locator("#account-id")).to_have_value("recipient")
                        assert [response.status for response in overview_attempts] == [503, 200]
                        assert overview_attempts[0].json() == WALLET_BUSY
                        assert (overview_attempts[0].request.post_data_json
                                == overview_attempts[1].request.post_data_json)
                    finally:
                        mobile.remove_listener("response", observe_overview)
                        mobile.unroute("**/api/overview", delay_initial_overview)
                    result["initial_refresh_preserved_typed_account"] = True
                    mobile.locator("#language").click()
                    expect(mobile.locator("h1:visible")).to_have_text("Vue d’ensemble")
                    select_account(mobile, "recipient")
                    assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth")
                    mobile.screenshot(path=args.output / "wallet-mobile-fr.png", full_page=True)
                    expect(mobile.locator("#navigation a:visible")).to_have_count(6)
                    expect(mobile.locator("#work-nav")).to_be_hidden()
                    go(mobile, "receive")
                    mobile_address = receiving_address(mobile, "recipient", inject_busy=True)
                    assert mobile_address.endswith(":recipient")
                    receipt = fixture.wait_receipt(result["transferred"])
                    with mobile.expect_response("**/api/activity", timeout=90_000) as activity:
                        go(mobile, "activity")
                    response = activity.value
                    assert response.ok, (response.status, response.body()[:250])
                    assert response.request.post_data_json == {"account": "recipient", "before": None}
                    payment, = [item for item in response.json()["entries"] if item["id"] == result["transferred"]]
                    assert (payment["from"], payment["to"], payment["amount"], payment["block_id"]) == (
                        "new-owner", "recipient", "31", receipt["included_block"])
                    verify_received_refresh(mobile, result["transferred"], receipt, fixture.initial.chain_id)
                    expect(desktop.locator("#receive")).to_be_visible()
                    expect(desktop.locator("#active-account")).to_have_text("recipient")
                    result["french_mobile_qr_and_finality"] = True
                    if args.fee_sponsorship:
                        result["sponsored_transfer"] = exercise_fee_sponsorship(desktop, fixture, root)
                        result["height"] = fixture.ledger.height
                    browser.close()
            finally:
                process.terminate()
                process.wait(timeout=12)
        platform = {"linux": "Linux", "darwin": "macOS", "win32": "Windows x64"}[sys.platform]
        fixture_scope = "in-process valueless native certificates" if args.certificate_fixture else "valueless four-validator mTLS fixture"
        result["scope"] = f"Installed {platform} application, Chromium desktop and emulated mobile browser, {fixture_scope}"
        result["source_chain"] = fixture.initial.chain_id
        result["checkpoint"] = fixture.ledger.tip
        if windows:
            result["second_desktop_process_excluded"] = True
        else:
            result["desktop_reopened_existing_private_session"] = True
        public = args.output / "public"
        wallet.write_json(public / "genesis.json", fixture.initial.genesis)
        wallet.write_json(public / "witness-policy.json", fixture.witness_policy)
        wallet.write_json(public / "checkpoint.json", wallet.read_json(fixture.bundle_path))
        for height, seal in enumerate(fixture.peers.seals, 1):
            wallet.write_json(public / "seals" / f"{height:08d}.json", seal)
        archive.write_archive(public / "ledger.jsonl", fixture.initial.genesis,
                              [seal["native_block"] for seal in fixture.peers.seals])
        if args.fee_sponsorship:
            initial = sum(record["balance"] for record in fixture.initial.state["accounts"].values())
            reconciled = sum(record["balance"] for record in fixture.ledger.state["accounts"].values())
            assert initial == reconciled
            report = economics.report(public / "ledger.jsonl", chain_id=fixture.initial.chain_id,
                                      start_tip=fixture.initial.tip, end_tip=fixture.ledger.tip)
            for name, value in report["fee_credits_base_units"].items():
                assert fixture.ledger.state["accounts"][name]["balance"] == int(value)
            result["accounted_supply_base_units"] = str(reconciled)
            result["fee_reconciliation"] = report
        (args.output / "wallet-journey.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
