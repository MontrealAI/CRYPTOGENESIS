"""Certify populated Prague storage migration, proofs and actual native gas settlement."""

from contextlib import ExitStack, closing, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import time
from types import SimpleNamespace
import unittest

from cryptogenesis import archive, certified_time, custody, delayed_settlement, evolution_constitution, governance
from cryptogenesis import evolution_registry as registry, history, history_renewal, ledger, monetary_activity, monetary_clock
from cryptogenesis import public_explorer, sdk, state_pages, wallet
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.submission import AdmissionServer, NativeWitnessedView, TransactionPool, transaction_id
from cryptogenesis.wallet_app import WalletApplication
from cryptogenesis.wallet_sdk import Gateway
from qualification import institution_fixture
from qualification.checkpoint_sync import page_name, restore_ledger, state_head
from qualification.live_admission import LivePeer, LiveRoutes, TransferQueue
from qualification.native_history import NativeHistory
from qualification.native_relay import PeerRelay
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
from qualification.wallet_journey import SealingFixture
from sovereign_compute import (
    batch_campaign, evm, monetary_review, native, native_sdk, omega_campaign, prague, prague_resource_execution, prague_rpc,
    prague_resources, prague_state_execution, prague_state_intent, prague_temporal_execution,
    prague_temporal_intent,
)
from sovereign_compute.native_campaign import AS_OF, _snapshot


SOURCE = "f3b6023c9d7c977657e73229682f1ec3dad7b344"
OWNER = "sponsor-0"
SPONSOR = "sponsor-1"


def word(value):
    return f"{value:064x}"


def populate(start, end):
    # Each statement stores slot+1 at its corresponding storage coordinate.
    return "".join(f"61{slot + 1:04x}61{slot:04x}55" for slot in range(start, end))


def constructor(end, runtime):
    initial = populate(0, end)
    size = len(runtime) // 2
    offset = len(initial) // 2 + 13
    return initial + f"61{size:04x}61{offset:04x}5f3961{size:04x}5ff3" + runtime


def growing_runtime():
    # An empty call returns slot zero. Nonempty calldata populates 25 more words.
    load_first = "5f545f5260205ff3"
    jump_destination = 4 + len(load_first) // 2
    return f"3660{jump_destination:02x}57" + load_first + "5b" + populate(96, 121) + "00"


class PragueStateGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend, cls.seats, cls.keys, cls.genesis = batch_campaign.material(StandardCrypto())
        genesis = cls.genesis
        omega_campaign.policies(genesis)
        genesis["native_asset"] = {"symbol": "TEST", "decimals": 2}
        genesis["accounts"][OWNER]["balance"] += 50_000_000
        genesis["accounts"][SPONSOR]["balance"] += 5_000_000
        genesis["native_fees"]["sponsorship"] = ledger.FEE_SPONSORSHIP
        genesis["native_compute"]["fee_sponsorship"] = native.FEE_SPONSORSHIP
        genesis["certified_time"] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
        cls.evidence = digest("governed-authenticated-storage-test", SOURCE)
        reviewers = {name: wallet.new_keys(cls.backend, ledger.PQ_ONLY_ALGORITHMS) for name in registry.BASE}
        cls.reviewer = reviewers["evm"]
        genesis[registry.FIELD] = {
            "constitution": evolution_constitution.pin(),
            "active": {name: registry.descriptor(profile, SOURCE, cls.evidence, cls.evidence, cls.evidence)
                       for name, profile in registry.BASE.items()},
            "reviewers": {name: ledger.make_policy(keys.values()) for name, keys in reviewers.items()},
        }
        fixture = SealingFixture(StandardNativeLedger(genesis, cls.backend), cls.seats, cls.keys)
        for implementation, specification in (
            (evm.PROFILE, evm.specification()), (prague.PROFILE, prague.specification()),
            (prague_resources.PROFILE, prague_resource_execution.specification()),
            (prague_temporal_intent.PROFILE, prague_temporal_execution.specification()),
        ):
            fixture.include(cls.admission(fixture.ledger, implementation, specification))

        cls.v4_activation = fixture.ledger

        runtime = growing_runtime()
        cls.deployment, cls.deployment_receipt = cls.execute(
            fixture, "evm_create", {"gas": 3_000_000, "value": 0, "data": constructor(96, runtime)}, AS_OF + 1,
        )
        cls.address = cls.deployment_receipt["evm"]["address"]
        cls.grow = {"to": cls.address, "code": evm.code_commitment(runtime), "gas": 900_000, "value": 0, "data": "01"}
        cls.v4_deployed = fixture.ledger
        cls.old_growth, cls.old_growth_receipt = cls.execute(fixture, "evm_call", cls.grow, AS_OF + 2)
        cls.v4_terminal = fixture.ledger

        new_profile = cls.admission(cls.v4_terminal, prague_state_intent.PROFILE, prague_state_execution.specification())
        fixture.include(new_profile, timestamp=AS_OF + 3)
        cls.migrated = fixture.ledger

        sponsored = cls.packet(cls.migrated, "evm_call", cls.grow, sponsor=SPONSOR)
        cls.no_sponsor_proof = {**sponsored, "proof": {}}
        cls.growth, cls.growth_receipt = cls.execute(fixture, "evm_call", cls.grow, AS_OF + 4, sponsor=SPONSOR)
        cls.grown = fixture.ledger
        cls.revert, cls.revert_receipt = cls.execute(
            fixture, "evm_create", {"gas": 100_000, "value": 0, "data": "5f5ffd"}, AS_OF + 5,
        )
        cls.after_revert = fixture.ledger
        cls.limit, cls.limit_receipt = cls.execute(fixture, "evm_create", {
            "gas": 8_000_000, "value": 0, "data": constructor(prague_state_intent.MAX_SLOT_WRITES + 1, "00")
        }, AS_OF + 6)
        cls.terminal = fixture.ledger
        cls.seals = tuple(fixture.seals)

    @classmethod
    def admission(cls, chain, profile, specification):
        terms = {"component": "evm", "successor": registry.descriptor(
            profile, SOURCE, prague.dependencies(), specification, cls.evidence),
            "constitution": evolution_constitution.pin(),
            "previous": digest("evolution-capability-v1", registry.active(chain.state, "evm")),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}
        body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
        approvals = {name: wallet.sign_message(cls.backend, cls.keys[name], ledger.tx_message(body))
                     for name in sorted(chain.state["governors"])[:chain.quorum]}
        review = wallet.sign_message(cls.backend, cls.reviewer, ledger.proof_message(body))
        return ledger.envelope(body, approvals=approvals, proof=review)

    @classmethod
    def packet(cls, chain, action, inputs, *, sponsor=None):
        terms = native_sdk.proposal(chain, OWNER, action, inputs, fee_sponsor=sponsor)["payload"]
        body = chain.transaction("compute", OWNER, terms, valid_for=1)
        authorization = wallet.sign_message(cls.backend, cls.keys[OWNER], ledger.tx_message(body))
        proof = (wallet.sign_message(cls.backend, cls.keys[sponsor], ledger.fee_sponsor_message(body))
                 if sponsor is not None else {})
        return ledger.envelope(body, authorization, proof=proof)

    @classmethod
    def execute(cls, fixture, action, inputs, timestamp, *, sponsor=None):
        packet = cls.packet(fixture.ledger, action, inputs, sponsor=sponsor)
        fixture.include(packet, timestamp=timestamp)
        return packet, fixture.ledger.state["compute"]["receipts"][transaction_id(packet)]

    def test_governed_migration_preserves_populated_contract_clock_and_receipts(self):
        deployed = self.v4_deployed.state["compute"]["evm"][self.address]
        migrated = self.migrated.state["compute"]["evm"][self.address]
        grown = self.grown.state["compute"]["evm"][self.address]
        self.assertEqual(len(deployed["storage"]), 96)
        self.assertEqual(self.old_growth_receipt["status"], "reverted")
        self.assertEqual(self.v4_terminal.state["compute"]["evm"][self.address], deployed)
        self.assertEqual(self.migrated.compute_config()["evm"], prague_state_intent.PROFILE)
        self.assertEqual(len(migrated["storage"]), 96)
        self.assertEqual(migrated["code"], deployed["code"])
        self.assertEqual(migrated["nonce"], deployed["nonce"])
        self.assertEqual(migrated["balance"], deployed["balance"])
        for slot, value in deployed["storage"].items():
            self.assertEqual(migrated["storage"].get(slot), value)
            self.assertEqual(grown["storage"].get(slot), value)
        self.assertEqual(len(grown["storage"]), 121)
        self.assertEqual(grown["storage"].get(word(120)), word(121))
        self.assertEqual(self.migrated.state["certified_time"]["activation_height"],
                         self.v4_terminal.state["certified_time"]["activation_height"])
        self.assertEqual(self.migrated.state["certified_time"]["timestamp"], AS_OF + 3)
        receipts = self.terminal.state["compute"]["receipts"]
        self.assertEqual(receipts[transaction_id(self.deployment)], self.deployment_receipt)
        self.assertEqual(receipts[transaction_id(self.old_growth)], self.old_growth_receipt)
        self.assertEqual(self.deployment_receipt["evm_profile"], prague_temporal_intent.PROFILE)

    def test_temporal_wallet_previews_preserve_certified_clock_and_state(self):
        # TIMESTAMP and NUMBER are returned as two distinct words.
        runtime_code = "425f524360205260405ff3"
        for chain in (self.v4_deployed, self.migrated):
            profile = chain.compute_config()["evm"]
            with self.subTest(profile=profile):
                fixture = SealingFixture(chain, self.seats, self.keys)
                certified_timestamp = chain.state["certified_time"]["timestamp"]
                _, deployed = self.execute(
                    fixture, "evm_create",
                    {"gas": 150_000, "value": 0, "data": constructor(0, runtime_code)},
                    certified_timestamp,
                )
                head = fixture.ledger
                retained_head = state_head(head)
                retained_clock = head.state["certified_time"]
                handoff = native_sdk.proposal(head, OWNER, "evm_call", {
                    "to": deployed["evm"]["address"], "code": evm.code_commitment(runtime_code),
                    "data": "", "gas": 100_000, "value": 0,
                })
                body = head.transaction("compute", OWNER, handoff["payload"], valid_for=1)
                preview = native_sdk.simulate(head, body)["execution"]
                reviewed = WalletApplication._review_compute(head, OWNER, handoff)["review"]
                self.assertEqual(preview["status"], "committed")
                self.assertEqual(preview["evm"]["output"], word(certified_timestamp) + word(head.height + 1))
                self.assertEqual(reviewed["compute_status"], "committed")
                self.assertEqual(state_head(head), retained_head)
                self.assertEqual(head.state["certified_time"], retained_clock)

    def test_ethereum_wallet_handoff_preserves_governed_execution_and_certified_state(self):
        for head in (self.v4_deployed, self.migrated):
            with self.subTest(profile=head.compute_config()["evm"]):
                retained = state_head(head)
                clock = head.state[certified_time.FIELD]
                inputs = {**self.grow, "gas": 100_000, "data": ""}
                proposal = native_sdk.proposal(head, OWNER, "evm_call", inputs)
                alias = evm.native_address(head.state["accounts"][OWNER]["compute_id"])
                handoff = {"schema": native_sdk.ETHEREUM_CALL_HANDOFF, "chain_id": head.chain_id,
                           "code": inputs["code"], "max_fee": hex(proposal["payload"]["fee"]),
                           "call": {"from": "0x" + alias, "to": "0x" + self.address, "data": "0x",
                                    "value": "0x0", "gas": hex(inputs["gas"])}}
                review = WalletApplication._review_compute(head, OWNER, handoff)
                self.assertEqual(review, WalletApplication._review_compute(head, OWNER, proposal))
                self.assertEqual(review["review"]["compute_status"], "committed")
                self.assertEqual(state_head(head), retained)
                self.assertEqual(head.state[certified_time.FIELD], clock)
                intent = native_sdk.read_proposal(head, OWNER, handoff)
                body = head.transaction("compute", OWNER, intent, valid_for=1)
                signature = wallet.sign_message(self.backend, self.keys[OWNER], ledger.tx_message(body))
                packet = ledger.envelope(body, signature)
                fixture = SealingFixture(head, self.seats, self.keys)
                fixture.include(packet, timestamp=clock["timestamp"] + 1)
                receipt = fixture.ledger.state["compute"]["receipts"][transaction_id(packet)]
                self.assertEqual(receipt["status"], "committed")
                self.assertEqual(receipt["evm"]["output"], word(1))
                self.assertEqual(sdk.native_supply(fixture.ledger)["total"], sdk.native_supply(head)["total"])

    def test_wallet_preview_at_the_certified_time_anchor(self):
        fixture = SealingFixture(self.v4_activation, self.seats, self.keys)
        admission = self.admission(fixture.ledger, prague_state_intent.PROFILE, prague_state_execution.specification())
        fixture.include(admission, timestamp=AS_OF)
        for head in (self.v4_activation, fixture.ledger):
            with self.subTest(profile=head.compute_config()["evm"]):
                retained_head = state_head(head)
                retained_clock = head.state["certified_time"]
                self.assertEqual((retained_clock["timestamp"], retained_clock["slot"]), (AS_OF, 0))
                # Use TIMESTAMP and NUMBER to construct the returned contract code.
                handoff = native_sdk.proposal(head, OWNER, "evm_create", {
                    "gas": 150_000, "value": 1, "data": "425f524360205260405ff3",
                })
                body = head.transaction("compute", OWNER, handoff["payload"], valid_for=1)
                preview = native_sdk.simulate(head, body)
                self.assertEqual(preview["execution"]["status"], "committed")
                returned_code = word(AS_OF + 1) + word(head.height + 1)
                self.assertEqual(preview["execution"]["evm"]["creation"]["code_commitment"],
                                 evm.code_commitment(returned_code))
                context = {"height": head.height + 1, "timestamp": AS_OF + 1, "slot": 1}
                self.assertEqual(preview["input"]["evm_preview_time"], context)
                review = WalletApplication._review_compute(head, OWNER, handoff)["review"]
                self.assertEqual(review["evm_preview_time"], context)
                item = self.packet(head, "evm_create", {
                    "gas": 150_000, "value": 1, "data": "425f524360205260405ff3",
                })
                with self.assertRaisesRegex(ledger.LedgerError, "invalid certified elapsed slot"):
                    head.prepare_block([item], timestamp=AS_OF)
                self.assertEqual(head.prepare_block([item], timestamp=AS_OF + 1)["slot"], 1)
                self.assertEqual(state_head(head), retained_head)
                self.assertEqual(head.state["certified_time"], retained_clock)

    def test_first_temporal_deployment_survives_live_admission_and_restart(self):
        migration = SealingFixture(self.v4_activation, self.seats, self.keys)
        admission = self.admission(migration.ledger, prague_state_intent.PROFILE, prague_state_execution.specification())
        migration.include(admission, timestamp=AS_OF)
        for head in (self.v4_activation, migration.ledger):
            with self.subTest(profile=head.compute_config()["evm"]), TemporaryDirectory() as temporary:
                root = Path(temporary)
                retained = state_head(head)
                clock = head.state[certified_time.FIELD]
                self.assertEqual((clock["timestamp"], clock["slot"]), (AS_OF, 0))
                packet = self.packet(head, "evm_create", {"gas": 150_000, "value": 1, "data": constructor(0, "00")})
                path = root / "pending.sqlite3"
                with closing(TransferQueue(path, head, governed=True)) as queue:
                    self.assertTrue(queue.admit(head, packet)["accepted"])
                with closing(TransferQueue(path, head, governed=True)) as queue, closing(
                    StandardNativeStore(root / "node", self.genesis, crypto=self.backend, certified_base=head)
                ) as store:
                    self.assertEqual(queue.pending(), [packet])
                    earliest = AS_OF + 1
                    sample = AS_OF + self.genesis[certified_time.FIELD]["max_clock_error"]
                    store.live_clock = certified_time.LiveClock(
                        wall_ns=lambda: sample * certified_time.NS_PER_SECOND,
                        monotonic_ns=lambda: (sample - AS_OF) * certified_time.NS_PER_SECOND,
                    )
                    peer = SimpleNamespace(rules=LiveRoutes(store.ledger, governed=True), queue=queue, store=store)
                    self.assertIsNone(LivePeer.choose_proposal(peer))
                    self.assertEqual(queue.pending(), [packet])
                    sample += 1
                    proposal = store.prepare_live_block(queue.pending())
                    self.assertEqual((proposal["timestamp"], proposal["slot"]), (earliest, 1))
                    self.assertEqual(state_head(store.ledger), retained)
                    self.assertEqual(state_head(head), retained)
                    self.assertEqual(head.state[certified_time.FIELD], clock)

                    fixture = SealingFixture(head, self.seats, self.keys)
                    fixture.include(queue.pending()[0], timestamp=proposal["timestamp"])
                    self.assertEqual(fixture.seals[-1]["native_block"]["body"], proposal)
                    certified = fixture.ledger
                    receipt = certified.state["compute"]["receipts"][transaction_id(packet)]
                    self.assertEqual(receipt["status"], "committed")
                    self.assertEqual(certified.state["compute"]["evm"][receipt["evm"]["address"]]["balance"], 1)
                    self.assertEqual(sdk.native_supply(certified)["total"], sdk.native_supply(head)["total"])
                    queue.prune(certified)
                    self.assertEqual(queue.pending(), [])

    def test_wallet_assembles_and_submits_at_certified_time_activation(self):
        migration = SealingFixture(self.v4_activation, self.seats, self.keys)
        admission = self.admission(migration.ledger, prague_state_intent.PROFILE, prague_state_execution.specification())
        migration.include(admission, timestamp=AS_OF)
        for head in (self.v4_activation, migration.ledger):
            deployment = native_sdk.proposal(head, OWNER, "evm_create", {
                "gas": 150_000, "value": 1, "data": constructor(0, "00"),
            })["payload"]
            for kind, payload in (("transfer", {"to": SPONSOR, "amount": 1}), ("compute", deployment)):
                with TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    retained = state_head(head)
                    clock = head.state[certified_time.FIELD]
                    request = custody.prepare_request(head, kind, OWNER, payload)
                    approval = custody.inspect_request(head, request)["request_id"]
                    fragments = []
                    for algorithm, key in self.keys[OWNER].items():
                        path = root / f"{algorithm}.json"
                        wallet.save_wallet(path, {algorithm: key})
                        fragments.append(custody.sign_request(head, request, approval, path, algorithm))
                    packet = ledger.envelope(request["transaction"], {
                        item["algorithm"]: item["signature"] for item in fragments
                    })
                    identity = transaction_id(packet)
                    encoded_packet = canonical(packet).decode("ascii")
                    with closing(TransferQueue(root / "pending.sqlite3", head, governed=True)) as queue:
                        def submit(item):
                            self.assertTrue(queue.admit(head, item)["accepted"])
                            return {"state": "accepted"}

                        app = WalletApplication(SimpleNamespace(ledger=lambda: head, receipt=lambda _: None),
                                                SimpleNamespace(root=root), SimpleNamespace(submit=submit))
                        with self.subTest(profile=head.compute_config()["evm"], kind=kind, route="assemble"):
                            with self.assertRaisesRegex(ledger.LedgerError, "insufficient distinct"):
                                custody.combine_fragments(head, request, approval, fragments[:1])
                            result = app.assemble({"request": canonical(request).decode("ascii"), "approval": approval,
                                                   "fragments": [canonical(fragments).decode("ascii")]})
                            self.assertEqual(result, {"id": identity, "envelope": encoded_packet})
                        with self.subTest(profile=head.compute_config()["evm"], kind=kind, route="submit"):
                            sent = app.submit({"envelope": encoded_packet})
                            self.assertEqual(sent["id"], identity)
                            self.assertEqual(sent["delivery"], "reported")
                            self.assertEqual(app.local.pending(head.chain_id, identity), packet)
                            self.assertEqual(app.retry({"id": identity})["delivery"], "reported")
                            self.assertEqual(queue.pending(), [packet])
                        self.assertEqual(state_head(head), retained)
                        self.assertEqual(head.state[certified_time.FIELD], clock)

    def test_offline_governance_combines_pinned_capability_at_anchor_and_later_slot(self):
        for head in (self.v4_activation, self.v4_terminal):
            with self.subTest(slot=head.state[certified_time.FIELD]["slot"]), TemporaryDirectory() as temporary:
                root = Path(temporary)
                blocks = [seal["native_block"] for seal in self.seals[:head.height]]
                history_file = root / "ledger.jsonl"
                archive.write_archive(history_file, self.genesis, blocks, crypto=self.backend)
                terms = self.admission(head, prague_state_intent.PROFILE,
                                       prague_state_execution.specification())["body"]["payload"]
                request = governance.prepare_request(head, registry.KIND, terms, valid_for=1)
                checked = governance.inspect_request(head, request)
                approval = checked["request_id"]
                fragments = []
                for identity in sorted(checked["validators"])[:checked["quorum"]] + ["evm"]:
                    keys = self.reviewer if identity == "evm" else self.keys[identity]
                    key_file = root / f"{identity}.json"
                    wallet.save_wallet(key_file, keys)
                    for algorithm in keys:
                        purpose = "proof" if identity == "evm" else "approve"
                        fragments.append(governance.sign_request(
                            head, request, approval, key_file, identity, algorithm, purpose=purpose,
                        ))
                with self.assertRaisesRegex(ledger.LedgerError, "insufficient distinct"):
                    governance.combine_fragments(head, request, approval, fragments[1:])
                expected = governance.combine_fragments(head, request, approval, fragments)
                request_file, output = root / "request.json", root / "signed.json"
                wallet.write_json(request_file, request)
                args = ["combine", "--archive", str(history_file), "--expected-chain-id", head.chain_id,
                        "--expected-tip", head.tip, "--request", str(request_file), "--approved-request", approval,
                        "--output", str(output)]
                for index, fragment in enumerate(fragments):
                    fragment_file = root / f"fragment-{index}.json"
                    wallet.write_json(fragment_file, fragment)
                    args.extend(("--fragment", str(fragment_file)))
                with redirect_stdout(StringIO()):
                    self.assertEqual(governance.main(args), 0)
                self.assertEqual(wallet.read_json(output), expected)
                self.assertEqual(head.tip, request["anchor"]["tip"])

                fixture = SealingFixture(head, self.seats, self.keys)
                timestamp = head.state[certified_time.FIELD]["timestamp"] + 1
                fixture.include(expected, timestamp=timestamp)
                self.assertEqual(fixture.ledger.compute_config()["evm"], prague_state_intent.PROFILE)
                self.assertEqual(fixture.ledger.state[certified_time.FIELD]["timestamp"], timestamp)

    def test_witnessed_wallet_gateway_and_relay_preserve_timed_envelopes(self):
        creation = {"gas": 150_000, "value": 1, "data": constructor(0, "00")}
        call = {**self.grow, "data": ""}
        for head, action, inputs in ((self.v4_activation, "evm_create", creation), (self.migrated, "evm_call", call)):
            with self.subTest(profile=head.compute_config()["evm"]), TemporaryDirectory() as temporary, ExitStack() as resources:
                root = Path(temporary)
                seal_dir, mirror = root / "seals", root / "head.json"
                seals = self.seals[:head.height]
                for height, seal in enumerate(seals, 1):
                    wallet.write_json(seal_dir / f"{height:08d}.json", seal)
                wallet.write_json(mirror, {"height": head.height, "tip": head.tip})
                history_file, trust = root / "ledger.jsonl", root / "trust"
                archive.write_archive(history_file, self.genesis, [seal["native_block"] for seal in seals],
                                      crypto=self.backend)
                policy, keys = history_renewal._fixture_policy(head.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.backend)
                pin = history.policy_digest(policy)
                now = int(time())
                statement = history.create_statement(history_file, policy, pin, expected_tip=head.tip,
                                                     issued_at=now, valid_until=now + 900, backend=self.backend)
                witness_bundle = history.assemble([
                    history._sign(name, keys[name], statement, policy, self.backend)
                    for name in tuple(keys)[:policy["witness_threshold"]]
                ])
                history_renewal.bootstrap(trust, history_file, policy, pin, witness_bundle, at_unix=now)
                view = NativeWitnessedView(self.genesis, head.chain_id, trust, mirror, seal_dir)
                resources.callback(view.history.close)
                # The public service verifies its witness checkpoint before opening HTTP intake.
                self.assertEqual(state_head(view.current()), state_head(head))
                pool = TransactionPool(root / "pool", head.chain_id)
                service = resources.enter_context(AdmissionServer(0, view, pool))
                thread = Thread(target=service.serve_forever, daemon=True)
                thread.start()
                resources.callback(thread.join, 8)
                resources.callback(service.shutdown)
                queue = resources.enter_context(closing(TransferQueue(root / "intake.sqlite3", head, governed=True)))
                relay = PeerRelay(self.genesis, head.chain_id, head=mirror, seals=seal_dir,
                                  intake=SimpleNamespace(offer=lambda packet: queue.admit(view.current(), packet)))
                resources.callback(relay.history.close)
                gateway = Gateway(f"http://127.0.0.1:{service.server_port}", allow_loopback=True)

                packet = self.packet(head, action, inputs)
                identity = transaction_id(packet)
                retained = state_head(head)
                self.assertEqual(gateway.submit(packet)["state"], "queued")
                self.assertEqual(relay.snapshot(history_renewal.retained_checkpoint(trust))[0].tip, head.tip)
                self.assertTrue(pool.drive_native(relay.snapshot, relay.offer, trust)["peer_accepted"])
                self.assertTrue(pool.drive_native(relay.snapshot, relay.offer, trust)["peer_accepted"])
                self.assertEqual(queue.pending(), [packet])
                self.assertEqual(state_head(view.current()), retained)

                timestamp = head.state[certified_time.FIELD]["timestamp"] + 1
                sample = timestamp + self.genesis[certified_time.FIELD]["max_clock_error"]
                clock = certified_time.LiveClock(wall_ns=lambda: sample * certified_time.NS_PER_SECOND,
                                                 monotonic_ns=lambda: 0)
                proposal = certified_time.propose(head, queue.pending(), clock)
                fixture = SealingFixture(head, self.seats, self.keys)
                fixture.include(packet, timestamp=proposal["timestamp"])
                seal = fixture.seals[0]
                self.assertEqual(seal["native_block"]["body"], proposal)
                wallet.write_json(seal_dir / f"{fixture.ledger.height:08d}.json", seal)
                wallet.write_json(mirror, {"height": fixture.ledger.height, "tip": fixture.ledger.tip}, replace=True)

                self.assertEqual(pool.drive_native(relay.snapshot, relay.offer, trust)["state"], "idle")
                receipt = gateway.submit(packet)
                self.assertEqual((receipt["state"], receipt["included_block"]), ("certified", fixture.ledger.tip))
                verified = view.current()
                self.assertEqual(verified.state["compute"]["receipts"][identity]["status"], "committed")
                self.assertEqual(sdk.native_supply(verified)["total"], sdk.native_supply(head)["total"])

    def test_timed_offline_wallet_enrolls_recovery_and_replaces_spending_keys(self):
        fixture = SealingFixture(self.migrated, self.seats, self.keys)
        recovery = wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS)
        replacement = wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS)
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            steps = (("set_recovery", self.keys[OWNER], recovery, 1), ("recover", recovery, replacement, 2))
            for step, (kind, signers, successor, version) in enumerate(steps, 1):
                head = fixture.ledger
                before = state_head(head)
                policy = ledger.make_policy(successor.values(), version=version)
                request = custody.prepare_request(head, kind, OWNER, {"policy": policy})
                approval = custody.inspect_request(head, request)["request_id"]
                fragments = []
                for purpose, keys in (("authorize", signers), ("proof", successor)):
                    for algorithm, key in keys.items():
                        path = root / f"{step}-{purpose}-{algorithm}.json"
                        wallet.save_wallet(path, {algorithm: key})
                        fragments.append(custody.sign_request(head, request, approval, path, algorithm,
                                                              purpose=purpose))
                with self.assertRaises(ledger.LedgerError):
                    custody.combine_fragments(head, request, approval, fragments[:-1])
                packet = custody.combine_fragments(head, request, approval, fragments)
                self.assertEqual(state_head(head), before)
                timestamp = head.state[certified_time.FIELD]["timestamp"] + 1
                fixture.include(packet, timestamp=timestamp)
                self.assertEqual(fixture.ledger.state[certified_time.FIELD]["timestamp"], timestamp)
                self.assertEqual(sdk.native_supply(fixture.ledger)["total"], sdk.native_supply(head)["total"])
                field = "recovery" if kind == "set_recovery" else "policy"
                self.assertEqual(fixture.ledger.state["accounts"][OWNER][field], policy)

    def test_disconnected_wallet_payment_remains_eligible_across_certified_slots(self):
        origin = self.v4_activation
        body = origin.transaction("transfer", OWNER, {"to": SPONSOR, "amount": 1})
        keys = self.keys[OWNER]
        packet = ledger.envelope(body, wallet.sign_message(self.backend, keys, ledger.tx_message(body)))
        bundle = delayed_settlement.pack(origin, packet, keys)
        self.assertEqual(delayed_settlement.reconcile(
            origin, self.v4_deployed, bundle, ancestor_tip=origin.tip,
        )["status"], "nonce-consumed")
        body = origin.transaction("transfer", SPONSOR, {"to": OWNER, "amount": 1})
        keys = self.keys[SPONSOR]
        packet = ledger.envelope(body, wallet.sign_message(self.backend, keys, ledger.tx_message(body)))
        bundle = delayed_settlement.pack(origin, packet, keys)
        result = delayed_settlement.reconcile(origin, self.migrated, bundle, ancestor_tip=origin.tip)
        self.assertEqual(result["status"], "eligible-to-forward")
        self.assertEqual(result["payment"], transaction_id(packet))

    def test_certified_time_allows_enrolled_calendar_and_reward_assembly(self):
        from cryptogenesis import commission_archive, frontier_institution as institution, monetary_constitution

        backend, seats, keys, genesis = institution_fixture.material()
        omega_campaign.policies(genesis)
        reviewer = wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
        reviews = {name: reviewer if name == "evm" else wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
                   for name in registry.BASE}
        genesis[registry.FIELD] = {
            "constitution": evolution_constitution.pin(),
            "active": {name: registry.descriptor(profile, SOURCE, self.evidence, self.evidence, self.evidence)
                       for name, profile in registry.BASE.items()},
            "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviews.items()},
        }
        genesis[certified_time.FIELD] = {"anchor": AS_OF, "max_clock_error": 2, "max_staleness": 20}
        fixture = SealingFixture(StandardNativeLedger(genesis, backend), seats, keys)
        for profile, spec in (
            (evm.PROFILE, evm.specification()), (prague.PROFILE, prague.specification()),
            (prague_resources.PROFILE, prague_resource_execution.specification()),
            (prague_temporal_intent.PROFILE, prague_temporal_execution.specification()),
        ):
            chain = fixture.ledger
            terms = {
                "component": "evm", "successor": registry.descriptor(
                    profile, SOURCE, prague.dependencies(), spec, self.evidence,
                ),
                "constitution": evolution_constitution.pin(),
                "previous": digest("evolution-capability-v1", registry.active(chain.state, "evm")),
                "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1,
            }
            body = chain.transaction(registry.KIND, "governance", terms, valid_for=1)
            voters = sorted(chain.state["governors"])[:chain.quorum]
            approvals = {name: wallet.sign_message(backend, keys[name], ledger.tx_message(body)) for name in voters}
            proof = wallet.sign_message(backend, reviewer, ledger.proof_message(body))
            fixture.include(ledger.envelope(body, approvals=approvals, proof=proof))

        chain = fixture.ledger
        retained = state_head(chain)
        committee = chain.genesis[monetary_constitution.FIELD]["time_attestors"]
        body = chain.transaction(monetary_constitution.CLOCK, committee[0], {"utc": 3600}, valid_for=1)
        approval = monetary_clock.inspect(chain, body)["request"]
        fragments = [monetary_clock.attest(chain, body, approval, name, keys[name]) for name in committee]
        with self.assertRaises(ledger.LedgerError):
            monetary_clock.assemble(chain, body, fragments[:1])
        clock = monetary_clock.assemble(chain, body, fragments)
        self.assertEqual(state_head(chain), retained)
        fixture.include(clock, timestamp=AS_OF + 1)
        self.assertEqual(fixture.ledger.state[monetary_constitution.FIELD]["utc"], 3600)

        index = commission_archive.Index()
        work = "a" * 64
        criteria = "b" * 64
        chain = fixture.ledger
        scope = {"job": "timed-institution", "work_id": work, "criteria": criteria,
                 "payee": "worker-0", "beneficiary": "worker-1", "amount": 5,
                 "category": "verification", "deadline": chain.height + 12}
        payload = institution.prepare(chain, index, "grant", "c" * 64, [scope])
        issue = institution_fixture.govern(chain, keys, institution.ISSUE, payload)
        fixture.include(issue, timestamp=AS_OF + 2)
        index.record(issue, fixture.ledger.height)
        chain = fixture.ledger
        view = monetary_review.inspect_claim(chain, scope["job"], {
            "work_id": work, "criteria_sha256": criteria, "outcome_sha256": "d" * 64, "evidence_sha256": "e" * 64,
        })
        names = ["worker-0", "worker-1", *view["eligible_reviewers"]]
        endorsements = [monetary_review.sign_fragment(chain, view, view["review_id"], name, keys[name]) for name in names]
        with self.assertRaises(ValueError):
            monetary_review.assemble(chain, view, endorsements[:-1], archive_index=index)
        retained = state_head(chain)
        reward = monetary_review.assemble(chain, view, endorsements, archive_index=index)
        self.assertEqual(state_head(chain), retained)
        fixture.include(reward, timestamp=AS_OF + 3)
        self.assertEqual(fixture.ledger.state["accounts"]["worker-0"]["balance"],
                         chain.state["accounts"]["worker-0"]["balance"] + 5)
        self.assertEqual(sdk.native_supply(fixture.ledger)["total"], sdk.native_supply(chain)["total"])

    def test_public_node_state_serializes_authenticated_slot_headers(self):
        legacy = self.v4_deployed.state["compute"]["evm"][self.address]
        tree = self.migrated._state["compute"]["evm"][self.address]["storage"]
        expected = {"root": tree.root, "count": len(tree)}
        with TemporaryDirectory() as temporary, closing(
            StandardNativeStore(Path(temporary) / "observer", self.genesis, crypto=self.backend)
        ) as store:
            for chain, storage in ((self.v4_deployed, legacy["storage"]), (self.migrated, expected)):
                with self.subTest(profile=chain.compute_config()["evm"]):
                    store.ledger = chain
                    before = state_head(chain)
                    public = loads(canonical(store.status()))
                    self.assertEqual(public["state"]["compute"]["evm"][self.address],
                                     {**legacy, "storage": storage})
                    self.assertEqual(public["state"]["certified_time"], chain.state["certified_time"])
                    self.assertEqual(state_head(chain), before)

        self.assertIs(self.migrated._state["compute"]["evm"][self.address]["storage"], tree)

    def assert_fee(self, before, after, packet, receipt, payer, settlement, charged_gas):
        body = packet["body"]
        cfg = before.compute_config()
        reserved = body["payload"]["fee"]
        signed_gas = body["payload"]["input"]["gas"]
        self.assertEqual(receipt["evm_profile"], prague_state_intent.PROFILE)
        self.assertEqual(receipt["evm_meter"], {"reserved_fee": reserved, "gas_limit": signed_gas,
                                               "charged_gas": charged_gas, "settlement": settlement})
        fee = reserved - (signed_gas - charged_gas) * cfg["fuel_price"]
        self.assertEqual(receipt["fee"], fee)
        accounts_before, accounts_after = before.state["accounts"], after.state["accounts"]
        self.assertEqual(accounts_before[payer]["balance"] - accounts_after[payer]["balance"], fee)
        self.assertEqual(accounts_after["collector"]["balance"] - accounts_before["collector"]["balance"], fee)
        self.assertEqual(accounts_after[OWNER]["nonce"] - accounts_before[OWNER]["nonce"], 1)
        if payer != OWNER:
            self.assertEqual(accounts_after[payer]["nonce"] - accounts_before[payer]["nonce"], 1)
            self.assertEqual(accounts_after[OWNER]["balance"], accounts_before[OWNER]["balance"])
        self.assertEqual(sdk.native_supply(before)["total"], sdk.native_supply(after)["total"])

    def test_sponsor_and_actor_pay_actual_use_and_limit_refusal_pays_reserved_fee(self):
        frozen = state_head(self.migrated)
        with self.assertRaises(ledger.LedgerError):
            self.migrated.prepare_block([self.no_sponsor_proof], timestamp=AS_OF + 4)
        self.assertEqual(state_head(self.migrated), frozen)
        self.assertEqual(self.growth_receipt["status"], "committed")
        self.assertEqual(self.growth_receipt["fee_sponsor"], SPONSOR)
        actual = self.growth_receipt["evm"]["gas_used"]
        self.assertLess(actual, self.growth["body"]["payload"]["input"]["gas"])
        self.assert_fee(self.migrated, self.grown, self.growth, self.growth_receipt, SPONSOR, "execution", actual)
        self.assertEqual(self.revert_receipt["status"], "reverted")
        self.assertEqual(self.revert_receipt["evm"]["output"], "")
        actual = self.revert_receipt["evm"]["gas_used"]
        self.assertGreater(actual, 0)
        self.assertLess(actual, self.revert["body"]["payload"]["input"]["gas"])
        self.assert_fee(self.grown, self.after_revert, self.revert, self.revert_receipt, OWNER, "execution", actual)
        self.assertEqual(self.limit_receipt["status"], "reverted")
        self.assertNotIn("evm", self.limit_receipt)
        self.assert_fee(self.after_revert, self.terminal, self.limit, self.limit_receipt, OWNER, "operation-limit", 8_000_000)
        self.assertEqual(self.grown.state["compute"]["evm"], self.terminal.state["compute"]["evm"])

    def test_cold_monetary_reports_reconcile_certified_fees_with_collector_balance(self):
        terminal = self.terminal
        head = state_head(terminal)
        pins = {"chain_id": head["chain_id"], "height": head["height"], "tip": head["block_id"],
                "root": head["state_root"]}
        collected = terminal.state["accounts"]["collector"]["balance"] - self.genesis["accounts"]["collector"]["balance"]
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            genesis = root / "genesis.json"
            wallet.write_json(genesis, self.genesis)
            seals = root / "seals"
            for height, seal in enumerate(self.seals, 1):
                wallet.write_json(seals / f"{height:08d}.json", seal)
            activity = monetary_activity.report(root, pins)
            self.assertEqual(activity["fee_units_separate"], str(collected))

            archive_path, trust = root / "ledger.jsonl", root / "trust"
            archive.write_archive(archive_path, self.genesis, [seal["native_block"] for seal in self.seals],
                                  crypto=self.backend)
            policy, keys = history_renewal._fixture_policy(terminal.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.backend)
            policy_pin = history.policy_digest(policy)
            now = int(time())
            statement = history.create_statement(archive_path, policy, policy_pin, expected_tip=terminal.tip,
                                                 issued_at=now, valid_until=now + 900, backend=self.backend)
            checkpoint = history.assemble([history._sign(name, keys[name], statement, policy, self.backend)
                                           for name in tuple(keys)[:policy["witness_threshold"]]])
            history_renewal.bootstrap(trust, archive_path, policy, policy_pin, checkpoint, at_unix=now)
            snapshot = public_explorer.publish(genesis, trust, root / "explorer", now=now, seals=seals)

        self.assertEqual(snapshot["fees_paid_base_units"], str(collected))
        by_transaction = {event["id"]: event for event in snapshot["events"]}
        for packet, receipt, payer in ((self.old_growth, self.old_growth_receipt, OWNER),
                                      (self.growth, self.growth_receipt, SPONSOR),
                                      (self.revert, self.revert_receipt, OWNER), (self.limit, self.limit_receipt, OWNER)):
            event = by_transaction[transaction_id(packet)]
            self.assertEqual((event["fee"], event["fee_payer"], event["execution"]),
                             (str(receipt["fee"]), payer, receipt["status"]))
        self.assertEqual((snapshot["tip"], snapshot["state_root"]), (head["block_id"], head["state_root"]))
        self.assertEqual(state_head(terminal), head)

    def test_keyless_replay_and_witnessed_checkpoint_verify_exact_slot_commitment(self):
        expected = state_head(self.terminal)
        with closing(NativeHistory(self.genesis, expected["chain_id"], lambda height: self.seals[height - 1])) as history:
            replayed, _ = history.advance(expected["height"], expected["block_id"])
            self.assertEqual(state_head(replayed), expected)
        with TemporaryDirectory() as directory:
            path = Path(directory)
            policy_pin = _snapshot(self.terminal, self.seals, path)
            policy = wallet.read_json(path / "witness-policy.json")
            bundle = wallet.read_json(path / "checkpoint.json")
            snapshot = wallet.read_json(path / "snapshot" / "manifest.json")
            manifest = snapshot["index"]
            self.assertIn(manifest["schema"], {state_pages.SLOT_EVM_COMPUTE_SCHEMA,
                                              state_pages.TERMINAL_SCHEMAS[state_pages.SLOT_EVM_COMPUTE_SCHEMA]})
            self.assertEqual(manifest["evm_storage_activation"], self.migrated.height)
            self.assertEqual(manifest["evm_storage_words"], 121)
            self.assertEqual(state_pages.root(manifest), expected["state_root"])

            def fetch(commitment):
                return wallet.read_json(path / "snapshot" / "pages" / page_name(commitment))

            restored, _ = restore_ledger(self.genesis, expected["chain_id"], policy, policy_pin, bundle,
                                         snapshot, fetch, at_unix=AS_OF, backend=self.backend)
            self.assertEqual(state_head(restored), expected)
            for index, outcome in ((0, word(1)), (120, word(121)), (121, None)):
                slot = word(index)
                proof = native_sdk.storage_proof(restored, self.address, slot)
                self.assertEqual(native_sdk.verify_storage_proof(proof, expected["state_root"], self.address, slot),
                                 outcome)
                self.assertRaises(ledger.LedgerError, native_sdk.verify_storage_proof, proof,
                                  self.migrated.state_commitment(), self.address, slot)
            account_proof = native_sdk.record_proof(restored, "evm", self.address)
            header = native_sdk.verify_record_proof(account_proof, expected["state_root"], "evm", self.address)
            self.assertEqual(header["storage"]["count"], 121)
            tree_digest = header["storage"]["root"]

            def wrong_node(commitment):
                return {} if commitment == tree_digest else fetch(commitment)

            with self.assertRaises(ValueError):
                state_pages.restore(manifest, wrong_node)

    def test_checkpoint_rpc_preserves_governed_storage_and_original_receipts(self):
        expected = state_head(self.terminal)
        caller = "0x" + evm.native_address(self.terminal.state["accounts"][OWNER]["compute_id"])
        address = "0x" + self.address
        with TemporaryDirectory() as directory:
            path = Path(directory)
            for height, seal in enumerate(self.seals, 1):
                wallet.write_json(path / f"{height:08d}.json", seal)
            view = prague_rpc.load_view(self.genesis, path, expected)

        def request(method, *params):
            return view.dispatch(canonical({"jsonrpc": "2.0", "id": 1, "method": method, "params": list(params)}))

        descriptor = request("sovereign_getCheckpoint")["result"]
        self.assertEqual(descriptor["native"], expected)
        selector = {"blockHash": descriptor["projectedBlockHash"], "requireCanonical": True}
        self.assertEqual(request("eth_getStorageAt", address, "0x78", selector)["result"], "0x" + word(121))
        self.assertEqual(request("eth_getStorageAt", address, "0x79", selector)["result"], "0x" + word(0))
        call = {"from": caller, "to": address}
        self.assertEqual(request("eth_call", call, selector)["result"], "0x" + word(1))
        count = request("eth_getTransactionCount", caller, selector)["result"]
        self.assertEqual(count, hex(self.terminal.state["accounts"][OWNER]["nonce"]))
        balance = request("eth_getBalance", caller, selector)["result"]
        self.assertEqual(balance, hex(self.terminal.state["accounts"][OWNER]["balance"]))
        units = request("sov_getBalanceUnits", caller, selector)["result"]
        self.assertEqual((units["asset_symbol"], units["native_decimals"], units["native_atomic_amount"]),
                         ("TEST", 2, balance))
        self.assertEqual(int(units["display_amount"], 16), int(balance, 16) * 10**16)
        self.assertEqual(units["checkpoint"]["block_id"], expected["block_id"])

        for transaction, receipt, chain in ((self.deployment, self.deployment_receipt, self.v4_deployed),
                                            (self.growth, self.growth_receipt, self.grown)):
            archived = request("sovereign_getNativeReceipt", "0x" + transaction_id(transaction))["result"]
            self.assertEqual(archived["receipt"], receipt)
            self.assertEqual(archived["nativeBlockId"], chain.tip)
            self.assertEqual(archived["nativeStateRoot"], chain.state_commitment())

        previous = {"blockNumber": hex(self.grown.height)}
        self.assertEqual(request("eth_call", call, previous)["error"]["code"], -32001)
        self.assertEqual(request("eth_sendRawTransaction", "0x01")["error"]["code"], -32601)
        self.assertEqual(state_head(view.chain), expected)


if __name__ == "__main__":
    unittest.main()
