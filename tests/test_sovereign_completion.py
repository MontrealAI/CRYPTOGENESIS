"""Adversarial controls for the sustained native, custody and extension boundaries."""

from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from http.client import HTTPConnection
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
from time import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cryptogenesis import archive, economics, extensions, financial_gate, history, history_renewal, ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.wallet_app import WalletApplication, WalletServer
from cryptogenesis.wallet_sdk import Vault
from qualification import commissioning_handoff, financial_continuity
from qualification.checkpoint_sync import Follower, page_name, publish, restore_ledger, state_head
from qualification.device_broker import SignerJournal
from qualification.distributed_peer import leader, signed_message
from qualification.intake_bridge import SCHEMA as INTAKE, process
from qualification.live_admission import LiveNode, LiveRoutes
from qualification.sustained_peer import PROGRESS, SustainedPeer
from qualification.unified_network import SUSTAINED_SEAL_FORMAT, StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
from qualification.wallet_journey import SealingFixture


class CompletionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = StandardCrypto()
        cls.validators = tuple(f"validator-{n}" for n in range(4))
        cls.governors = tuple(f"governor-{n}" for n in range(4))
        cls.payees = tuple(f"payee-{n}" for n in range(4))
        identities = ("alice", "bob", "treasury", "app", *cls.validators, *cls.governors, *cls.payees)
        cls.keys = {name: wallet.new_keys(cls.backend, ledger.PQ_ONLY_ALGORITHMS) for name in identities}

    def policy(self, actor):
        return ledger.make_policy(self.keys[actor].values())

    def chain(self, *, compensation=False):
        operators = dict(zip(self.validators, self.payees, strict=True))
        genesis = ledger.make_genesis(
            {name: {"balance": 10**17 if name == "alice" else 0, "policy": self.policy(name)}
             for name in ("alice", "bob", "treasury", *self.payees)},
            {name: self.policy(name) for name in self.validators},
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={name: self.policy(name) for name in self.governors},
            native_fees={"collector": "treasury", "transfer": 9, "registration": 14},
            validator_economics={"share_bps": 5_000, "payees": operators} if compensation else None,
        )
        return StandardNativeLedger(genesis, self.backend)

    def transfer(self, chain, value=11):
        body = chain.transaction("transfer", "alice", {"to": "bob", "amount": value})
        return ledger.envelope(body, wallet.sign_message(self.backend, self.keys["alice"], ledger.tx_message(body)))

    def packet(self, rules, **fields):
        return dict(fields, signatures=wallet.sign_message(self.backend, self.keys[fields["validator"]],
                                                           signed_message(rules, fields)))

    def timeout(self, rules, round_number):
        return [self.packet(rules, kind="timeout", validator=name, round=round_number)
                for name in self.validators[:3]]

    def seal(self, chain, item, number=0):
        body = chain.prepare_block([item])
        rules = LiveRoutes(chain, governed=True)
        commitment = rules.add(body)
        owner = leader(self.validators, number, chain.height + 1)
        proposal = self.packet(rules, kind="proposal", validator=owner, round=number, proposal=commitment, prior=-1)
        phases = {}
        for phase, label in (("prevote", "prevotes"), ("precommit", "precommits")):
            phases[label] = {"round": number, "phase": phase, "proposal": commitment, "signatures": {
                name: self.packet(rules, kind=phase, validator=name, round=number, proposal=commitment)["signatures"]
                for name in self.validators[:3]}}
        native = {"body": body, "certificate": {name: wallet.sign_message(self.backend, self.keys[name],
                                                                        ledger.block_message(body))
                                              for name in self.validators[:3]}}
        return {"format": SUSTAINED_SEAL_FORMAT, "anchor": rules.anchor, "proposal": proposal, **phases,
                "timeouts": [self.timeout(rules, number - 1)] if number else [], "prior_prevotes": None,
                "native_block": native, "candidates": [body], "lock_observations": []}

    def witnesses(self, chain):
        return history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.backend)

    def witness_bundle(self, chain, policy, keys, now):
        statement = {"schema": history.STATEMENT, "chain_id": chain.chain_id,
                     "policy_digest": history.policy_digest(policy), "policy_version": policy["version"],
                     "height": chain.height, "block_id": chain.tip, "state_root": chain.state_commitment(),
                     "issued_at": now, "valid_until": now + 90}
        return {"schema": history.BUNDLE, "statement": statement, "approvals": {
            name: wallet.sign_message(self.backend, keys[name], history.checkpoint_message(statement))
            for name in list(keys)[:policy["witness_threshold"]]}}

    def test_pacemaker_crosses_six_rounds_and_catches_up_after_reopen(self):
        chain = self.chain()
        with TemporaryDirectory() as root:
            path = Path(root) / "round.sqlite3"
            server = SimpleNamespace(sealed={})
            store = SimpleNamespace(keys=self.keys[self.validators[0]])

            def peer(database):
                return SustainedPeer(self.validators[0], store, database, LiveRoutes(chain, governed=True),
                                     server, SimpleNamespace(pending=lambda: []), lambda *_: False)

            with sqlite3.connect(path, isolation_level=None) as db:
                replica = peer(db)
                for number in range(9):
                    for packet in self.timeout(replica.rules, number):
                        replica.receive(packet)
                    replica.consensus()
                    self.assertEqual(replica.number, number + 1)
                replica.publish()
                self.assertEqual(db.execute("SELECT count(*) FROM peer_timeouts").fetchone()[0], 1)
            with sqlite3.connect(path, isolation_level=None) as db:
                replica = peer(db)
                self.assertEqual(replica.number, 9)
                progress = loads(server.sealed[PROGRESS])
                with sqlite3.connect(":memory:", isolation_level=None) as late_db:
                    late = peer(late_db)
                    late.receive_progress({**progress, "timeout": progress["timeout"][:2]})
                    self.assertEqual(late.number, 0)
                    late.receive_progress(progress)
                    self.assertEqual(late.number, 9)
            sealed = self.seal(chain, self.transfer(chain), 9)
            self.assertEqual(verify_certified(chain, sealed).height, 1)
            adverse = {**sealed, "timeouts": [sealed["timeouts"][0][:2]]}
            with self.assertRaises(ValueError):
                verify_certified(chain, adverse)

    def test_native_checkpoint_bootstrap_verified_suffix_and_atomic_pruning(self):
        chain = self.chain(compensation=True)
        seal1 = self.seal(chain, self.transfer(chain), 9)
        first = verify_certified(chain, seal1)
        seal2 = self.seal(first, self.transfer(first))
        second = verify_certified(first, seal2)
        policy, keys = self.witnesses(chain)
        now = int(time())
        pin = history.policy_digest(policy)
        with TemporaryDirectory() as root:
            one, two, directory = (Path(root) / name for name in ("one", "two", "follower"))
            snapshot1, snapshot2 = publish(first, one), publish(second, two)

            def get(parent, commitment):
                return wallet.read_json(parent / "pages" / page_name(commitment))

            with Follower(directory, chain.genesis, chain.chain_id, policy, pin) as follower:
                signed = self.witness_bundle(first, policy, keys, now)
                with self.assertRaises(ValueError):
                    follower.bootstrap(signed, snapshot1, lambda _: [], at_unix=now)
                self.assertEqual(follower.ledger.height, 0)
                follower.bootstrap(signed, snapshot1, lambda key: get(one, key), at_unix=now)
                self.assertEqual(follower.apply(seal2), state_head(second))
                follower.bootstrap(self.witness_bundle(second, policy, keys, now), snapshot2,
                                   lambda key: get(two, key), at_unix=now)
                self.assertEqual(follower.db.execute("SELECT count(*) FROM seals").fetchone()[0], 0)
            with Follower(directory, chain.genesis, chain.chain_id, policy, pin) as follower:
                self.assertEqual(follower.ledger.state, second.state)
                self.assertEqual(follower.base_height, 2)
            native = Path(root) / "native"
            store = StandardNativeStore(native, chain.genesis, crypto=self.backend, certified_base=first)
            store.commit(seal2["native_block"])
            store.close()
            with self.assertRaisesRegex(ValueError, "originally authenticated checkpoint"):
                StandardNativeStore(native, chain.genesis, crypto=self.backend)
            reopened = StandardNativeStore(native, chain.genesis, crypto=self.backend, certified_base=first)
            self.assertEqual(reopened.ledger.tip, second.tip)
            self.assertIsNone(reopened._pinned_validator)
            reopened.close()
        accounts = {f"a{index:05d}": {"balance": index, "nonce": 0} for index in range(1041)}
        state = {"accounts": accounts, "epoch": 0}
        manifest = state_pages.index(state)
        parts = {state_pages.page_digest(page): page for page in state_pages.batches(accounts)}
        self.assertEqual(state_pages.restore(manifest, parts.__getitem__), state)
        self.assertGreater(chain.account_capacity, 1024)

    def test_interrupted_checkpoint_replacement_and_same_height_writer_recovery(self):
        from cryptogenesis import evolution_constitution, evolution_registry, evolution_transitions, sdk
        from sovereign_compute import native

        genesis = self.chain(compensation=True).genesis
        genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
        reviewers = {name: wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for name in evolution_registry.BASE}
        evidence = digest("test-checkpoint-review", "funded Job across a storage transition")
        source = "1" * 40
        installed = {name: evolution_registry.descriptor(implementation, source, evidence, evidence, evidence)
                     for name, implementation in evolution_registry.BASE.items()}
        genesis[evolution_registry.FIELD] = {
            "constitution": evolution_constitution.pin(), "active": installed,
            "reviewers": {name: ledger.make_policy(keys.values()) for name, keys in reviewers.items()},
        }
        chain = StandardNativeLedger(genesis, self.backend)
        job = {"job": "sample", "worker": "bob", "reviewer": "payee-0", "arbiter": "payee-1",
               "amount": 15, "expires": 20, "spec": evidence}
        body = chain.transaction("compute", "alice", {"action": "job_commission", "input": job})
        first_seal = self.seal(chain, ledger.envelope(body, wallet.sign_message(
            self.backend, self.keys["alice"], ledger.tx_message(body))))
        first = verify_certified(chain, first_seal)
        self.assertEqual(first.state["compute"]["jobs"]["sample"]["escrow"], job["amount"])

        successor = evolution_registry.descriptor(evolution_transitions.STORAGE_V2, source, evidence,
                                                  evolution_transitions.specification("storage"), evidence)
        plan = {"component": "storage", "previous": digest("evolution-capability-v1", installed["storage"]),
                "successor": successor, "constitution": evolution_constitution.pin(), "parent": first.tip,
                "state_root": first.state_commitment(), "height": first.height + 1}
        change = first.transaction(evolution_registry.KIND, "governance", plan, valid_for=1)
        votes = {name: wallet.sign_message(self.backend, self.keys[name], ledger.tx_message(change))
                 for name in self.governors[:first.quorum]}
        review = wallet.sign_message(self.backend, reviewers["storage"], ledger.proof_message(change))
        next_seal = self.seal(first, ledger.envelope(change, approvals=votes, proof=review))
        second = verify_certified(first, next_seal)
        self.assertEqual(evolution_registry.active(second.state, "storage"), successor)
        self.assertEqual(first.state["compute"]["jobs"], second.state["compute"]["jobs"])
        self.assertEqual(sdk.native_supply(first), sdk.native_supply(second))
        policy, keys = self.witnesses(chain)
        pin, now = history.policy_digest(policy), int(time())
        bundle = self.witness_bundle(first, policy, keys, now)
        with TemporaryDirectory() as root:
            snapshot, directory = Path(root) / "snapshot", Path(root) / "follower"
            manifest = publish(first, snapshot)

            # Every enrolled witness must have dedicated keys, including a seat
            # whose signature was unnecessary for this checkpoint's quorum.
            overlap = deepcopy(policy)
            spare = list(keys)[-1]
            family, reused = next(iter(reviewers["storage"].items()))
            overlap["witnesses"][spare]["keys"][family] = reused.public_key
            with self.assertRaisesRegex(history.HistoryError, "reserved for capability review"):
                history._observes_history({reused.public_key})(chain, None)
            with Follower(Path(root) / "overlap", genesis, chain.chain_id, overlap,
                          history.policy_digest(overlap), backend=self.backend) as candidate:
                with self.assertRaisesRegex(history.HistoryError, "reserved for capability review"):
                    candidate.bootstrap(self.witness_bundle(first, overlap, keys, now), manifest,
                                        lambda _: self.fail("refuse before fetching state"), at_unix=now)

            def open_follower():
                return Follower(directory, chain.genesis, chain.chain_id, policy, pin, backend=self.backend)

            def fetch(commitment):
                return wallet.read_json(snapshot / "pages" / page_name(commitment))

            with open_follower() as prior:
                self.assertEqual(prior.apply(first_seal), state_head(first))
                with open_follower() as interrupted:
                    # Fail pruning after the new base was written in the same transaction.
                    interrupted.db.execute("""CREATE TEMP TRIGGER interrupt_pruning BEFORE DELETE ON seals
                        BEGIN SELECT RAISE(ABORT, 'interrupted pruning'); END""")
                    with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted pruning"):
                        interrupted.bootstrap(bundle, manifest, fetch, at_unix=now)
                with open_follower() as resumed:
                    self.assertEqual(resumed.base_height, 0)
                    self.assertEqual(state_head(resumed.ledger), state_head(first))
                    resumed.bootstrap(bundle, manifest, fetch, at_unix=now)
                    self.assertTrue(resumed.witness_keys)
                    self.assertEqual(resumed.base_height, first.height)
                # Both processes have the very same certified monetary head.
                with self.assertRaisesRegex(ledger.LedgerError, "checkpoint changed"):
                    prior.apply(next_seal)
            with open_follower() as current:
                self.assertEqual(state_head(current.ledger), state_head(first))
                self.assertEqual(current.apply(next_seal), state_head(second))
            with open_follower() as cold:
                self.assertEqual(state_head(cold.ledger), state_head(second))
                self.assertEqual(cold.ledger.state, second.state)

    def test_validator_fee_rounding_and_owner_authorized_payee_change(self):
        chain = self.chain(compensation=True)
        first = self.seal(chain, self.transfer(chain))
        advanced = verify_certified(chain, first)
        self.assertEqual(advanced.state["accounts"]["treasury"]["balance"], 5)
        self.assertTrue(all(advanced.state["accounts"][name]["balance"] == 1 for name in self.payees))
        body = advanced.transaction("set_validator_payee", "governance",
                                    {"validator": self.validators[0], "payee": "bob"})
        approvals = {name: wallet.sign_message(self.backend, self.keys[name], ledger.tx_message(body))
                     for name in self.governors[:3]}
        with self.assertRaises(ValueError):
            advanced.prepare_block([ledger.envelope(body, approvals=approvals)])
        consent = wallet.sign_message(self.backend, self.keys["bob"], ledger.proof_message(body))
        second = self.seal(advanced, ledger.envelope(body, proof=consent, approvals=approvals))
        advanced = verify_certified(advanced, second)
        third = self.seal(advanced, self.transfer(advanced))
        terminal = verify_certified(advanced, third)
        self.assertEqual(terminal.state["accounts"]["bob"]["balance"], 24)
        with TemporaryDirectory() as root:
            path = Path(root) / "chain.jsonl"
            archive.write_archive(path, chain.genesis, [s["native_block"] for s in (first, second, third)])
            report = economics.report(path, chain_id=chain.chain_id, start_tip=chain.tip, end_tip=terminal.tip)
        self.assertEqual(report["fees_base_units"]["total"], "18")
        self.assertEqual(report["fee_credits_base_units"]["bob"], "2")
        self.assertEqual(report["collector"]["net_non_fee_flows_base_units"], "0")

    def test_encrypted_wallet_signs_exact_large_amount_and_local_routes_are_origin_bound(self):
        chain = self.chain()
        chain_view = SimpleNamespace(ledger=lambda: chain, receipt=lambda identity: None)
        password = "phrase locale chiffrée et jetable"
        encoded = b64encode(password.encode()).decode()
        with TemporaryDirectory() as root:
            path = Path(root)
            vault = Vault(path / "vault", self.backend)
            encrypted = wallet.wallet_document(self.keys["alice"])
            from cryptogenesis.backup import _seal
            vault.restore("owner", _seal(canonical(encrypted), password), password)
            vault.restore("reopened", vault.extract("owner"), password)
            app = WalletApplication(chain_view, vault)
            amount = "9007199254740993"
            plan = app.prepare({"operation": "transfer", "actor": "alice", "input": {"to": "bob", "amount": amount}})
            self.assertEqual(plan["review"]["amount"], amount)
            fields = {"request": plan["request"], "approval": plan["review"]["approval"],
                      "credentials": [{"vault": "reopened", "password": encoded, "purpose": "authorize"}]}
            result = app.sign(fields)
            signed = app.assemble({"request": fields["request"], "approval": fields["approval"],
                                   "fragments": [result["fragments"]]})
            self.assertEqual(loads(signed["envelope"])["body"]["payload"]["amount"], int(amount))
            self.assertNotIn("PRIVATE KEY", (path / "vault/owner.json").read_text())
            with WalletServer(app) as server:
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    def request(origin):
                        client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                        client.request("POST", "/api/overview", canonical({"account": "alice"}),
                                       {"Authorization": "Bearer " + server.token,
                                        "Content-Type": "application/json", "Origin": origin})
                        response = client.getresponse()
                        status, data = response.status, loads(response.read())
                        client.close()
                        return status, data
                    self.assertEqual(request("https://untrusted.example")[0], 403)
                    self.assertEqual(request(server.origin)[1]["account"]["balance"], str(10**17))
                finally:
                    server.shutdown()
                    worker.join()

    def test_extension_docket_is_non_privileged_and_replay_checked(self):
        chain = self.chain()
        registration = {"schema": extensions.REGISTRY, "chain_id": chain.chain_id, "version": 1,
                        "extensions": {"agi-jobs": {"capabilities": ["job-docket"], "policy": self.policy("app")}}}
        pin = extensions.registry_pin(registration)
        content = b"valueless docket"
        now = int(time())
        body = {"schema": extensions.RECORD, "chain_id": chain.chain_id, "height": chain.height,
                "tip": chain.tip, "registry": pin, "principal": "agi-jobs", "capability": "job-docket",
                "sequence": 1, "issued_at": now, "expires_at": now + 20,
                "artifact": {"sha256": sha256(content).hexdigest(), "size": len(content), "format": "text/plain"}}
        record = {"body": body, "signatures": wallet.sign_message(self.backend, self.keys["app"], extensions.message(body))}
        with TemporaryDirectory() as root:
            path = Path(root)
            path.joinpath("evidence.txt").write_bytes(content)
            with extensions.Inbox(path / "box", chain.chain_id, pin) as box:
                approved = box.accept(chain, registration, record, path / "evidence.txt", at_unix=now)
                self.assertEqual(approved["status"], "evidence-only")
                self.assertEqual(box.accept(chain, registration, record, path / "evidence.txt", at_unix=now), approved)
                with self.assertRaises(ValueError):
                    box.accept(chain, registration, record, path / "evidence.txt", at_unix=now + 21)
                self.assertEqual(chain.height, 0)
        overlap = deepcopy(registration)
        overlap["extensions"]["agi-jobs"]["policy"] = self.policy("alice")
        with self.assertRaises(ValueError):
            extensions.validate_registry(chain, overlap, extensions.registry_pin(overlap))

    def test_device_journal_verifies_phase_proofs_and_retains_exact_lock(self):
        chain = self.chain()
        fixture = self.seal(chain, self.transfer(chain), 9)
        body = fixture["native_block"]["body"]
        rules = LiveRoutes(chain, governed=True)
        value = rules.add(body)
        who = self.validators[0]
        key = self.keys[who]["ml-dsa-65"]
        wire = signed_message(rules, {"kind": "precommit", "round": 9, "validator": who, "proposal": value})
        context = {"candidate": body, "announcement": {"body": body, "packet": fixture["proposal"]},
                   "prevotes": fixture["prevotes"], "timeout": fixture["timeouts"][0]}
        with TemporaryDirectory() as root:
            args = (root, chain.chain_id, who, "ml-dsa-65", key.public_key)
            with SignerJournal(*args, initialize=True) as guard:
                with self.assertRaises(ValueError):
                    guard.sign(chain, wire, {**context, "prevotes": None}, lambda _: self.fail("unverified phase signed"))
                signature = guard.sign(chain, wire, context, lambda raw: self.backend.sign(key, raw))
            old = self.seal(chain, self.transfer(chain, 12), 8)
            alternate = old["native_block"]["body"]
            previous = rules.add(alternate)
            alternate_wire = signed_message(rules, {"kind": "prevote", "round": 8, "validator": who, "proposal": previous})
            alternate_context = {"candidate": alternate, "announcement": {"body": alternate, "packet": old["proposal"]},
                                 "prevotes": None, "timeout": old["timeouts"][0]}
            with SignerJournal(*args) as guard:
                self.assertEqual(guard.sign(chain, wire, context, lambda _: self.fail("device re-signed")), signature)
                with self.assertRaisesRegex(ValueError, "durable round"):
                    guard.sign(chain, alternate_wire, alternate_context, lambda _: self.fail("device signed a stale phase"))

    def test_financial_scope_requires_an_exact_independent_release_approval(self):
        chain = self.chain(compensation=True)
        names = [f"reviewer-{n}" for n in range(4)]
        keysets = {name: wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for name in names}
        policy = {"schema": financial_gate.POLICY,
                  "authorities": {name: ledger.make_policy(keysets[name].values()) for name in names}}
        genesis = {**chain.genesis, "financial_authority": financial_gate.policy_pin(policy),
                   "native_asset": {"symbol": "TEST", "decimals": 0}}
        staged = StandardNativeLedger(genesis, self.backend)
        now, release, topology = int(time()), "a" * 40, "b" * 64
        statement = {"schema": financial_gate.APPROVAL, "chain_id": staged.chain_id, "release": release,
                     "topology_sha256": topology, "issued_at": now, "valid_until": now + 60,
                     "review_evidence": {key: digest("fixture-evidence", key)
                                         for key in ("security", "operators", "hardware", "recovery", "economics")}}
        body = {"statement": statement, "approvals": {
            name: wallet.sign_message(self.backend, keysets[name], financial_gate.message(statement))
            for name in names[:3]}}
        approved = financial_gate.verify(staged, policy, body, release_sha=release, topology_sha256=topology, at_unix=now)
        self.assertEqual(approved.chain_id, staged.chain_id)
        with self.assertRaisesRegex(ValueError, "exact chain"):
            financial_gate.verify(staged, policy, body, release_sha="c" * 40, topology_sha256=topology, at_unix=now)
        del body["approvals"][names[0]]
        with self.assertRaisesRegex(ValueError, "quorum"):
            financial_gate.verify(staged, policy, body, release_sha=release, topology_sha256=topology, at_unix=now)

    def test_founding_authority_requires_separate_decisions_and_exact_retained_files(self):
        base = self.chain(compensation=True)
        authorities = {f"authority-{i}": wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for i in range(4)}
        founder = wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS)
        policy = {
            "schema": financial_gate.FOUNDING_POLICY,
            "authorities": {name: ledger.make_policy(keys.values()) for name, keys in authorities.items()},
            "founder": {"identity": "founder-activation", "policy": ledger.make_policy(founder.values())},
        }
        chain = StandardNativeLedger({**base.genesis, "financial_authority": financial_gate.policy_pin(policy),
                                      "native_asset": {"symbol": "SOV", "decimals": 9}}, self.backend)
        release, topology, now = "a" * 40, "b" * 64, 100
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for filename in financial_gate.FOUNDING_FILES.values():
                (root / filename).write_text(f"Disposable qualification input for {filename}\\n")
            statement = {
                "schema": financial_gate.FOUNDING_APPROVAL, "chain_id": chain.chain_id, "release": release,
                "topology_sha256": topology, "issued_at": now, "valid_until": now + 60,
                "founding_package": financial_gate.package_commitments(root),
                "review_evidence": {label: digest("test-evidence", label)
                                    for label in ("security", "operators", "hardware", "recovery", "economics", "legal")},
            }
            adoption = wallet.sign_message(self.backend, founder, financial_gate.constitution_message(statement))
            confirmation = wallet.sign_message(self.backend, founder, financial_gate.founder_activation_message(statement))
            approvals = {
                "statement": statement, "constitution_adoption": adoption, "founder_activation": confirmation,
                "approvals": {name: wallet.sign_message(self.backend, authorities[name], financial_gate.message(statement))
                              for name in tuple(authorities)[:3]},
            }
            arguments = {"release_sha": release, "topology_sha256": topology, "at_unix": now, "founding_package": root}
            decision = financial_gate.verify(chain, policy, approvals, **arguments)
            self.assertEqual(decision.chain_id, chain.chain_id)
            self.assertEqual(decision.founding_decisions.constitution, statement["founding_package"]["constitution"])
            self.assertNotEqual(decision.founding_decisions.adoption_id, decision.founding_decisions.activation_id)

            revised_evidence = {**statement["review_evidence"], "legal": digest("test-evidence", "revised-legal")}
            for field, value in (("review_evidence", revised_evidence), ("issued_at", now - 1), ("valid_until", now + 61)):
                revised = {**statement, field: value}
                revised_activation = {
                    **approvals,
                    "statement": revised,
                    "founder_activation": wallet.sign_message(
                        self.backend, founder, financial_gate.founder_activation_message(revised)),
                    "approvals": {name: wallet.sign_message(self.backend, authorities[name], financial_gate.message(revised))
                                  for name in tuple(authorities)[:3]},
                }
                with self.subTest(field=field):
                    with self.assertRaisesRegex(ValueError, "invalid cryptographic signature"):
                        financial_gate.verify(chain, policy, revised_activation, **arguments)

            with self.assertRaisesRegex(ValueError, "activation approval"):
                financial_gate.verify(chain, policy, {k: v for k, v in approvals.items() if k != "founder_activation"},
                                      **arguments)
            with self.assertRaises(ValueError):
                financial_gate.verify(chain, policy, {**approvals, "founder_activation": adoption}, **arguments)
            with self.assertRaisesRegex(ValueError, "quorum"):
                financial_gate.verify(chain, policy, {**approvals, "approvals": {}}, **arguments)
            with self.assertRaisesRegex(ValueError, "unavailable or expired"):
                financial_gate.verify(chain, policy, approvals, **{**arguments, "at_unix": now + 60})
            with self.assertRaisesRegex(ValueError, "exact chain"):
                financial_gate.verify(chain, policy, approvals, **{**arguments, "release_sha": "c" * 40})
            with self.assertRaisesRegex(ValueError, "review evidence"):
                incomplete = {key: value for key, value in statement["review_evidence"].items() if key != "legal"}
                financial_gate.verify(chain, policy, {**approvals, "statement": {**statement, "review_evidence": incomplete}},
                                      **arguments)

            for filename in financial_gate.FOUNDING_FILES.values():
                path = root / filename
                original = path.read_bytes()
                path.write_bytes(original + b"Changed reviewed bytes")
                with self.subTest(filename=filename), self.assertRaisesRegex(ValueError, "signed commitments"):
                    financial_gate.verify(chain, policy, approvals, **arguments)
                path.write_bytes(original)
            with self.assertRaisesRegex(ValueError, "four retained founding files"):
                financial_gate.verify(chain, policy, approvals, **{**arguments, "founding_package": None})

    @unittest.skipUnless(os.name == "posix", "The native operator path requires POSIX custody and service APIs")
    def test_commissioned_sov_resumes_after_expiry_with_current_certified_membership(self):
        from qualification.live_peer import _OperatorPeer

        base = self.chain(compensation=True)
        authority_keys = {f"authority-{i}": wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for i in range(4)}
        founder_keys = wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS)
        policy = {
            "schema": financial_gate.FOUNDING_POLICY,
            "authorities": {name: ledger.make_policy(keys.values()) for name, keys in authority_keys.items()},
            "founder": {"identity": "founder-activation", "policy": ledger.make_policy(founder_keys.values())},
        }
        genesis = {**base.genesis, "native_asset": {"symbol": "SOV", "decimals": 9},
                   "financial_authority": financial_gate.policy_pin(policy)}
        chain = StandardNativeLedger(genesis, self.backend)
        fixture = SealingFixture(chain, self.validators, self.keys)
        fixture.include(self.transfer(chain))
        first_tip = fixture.ledger.tip
        old_seat = self.validators[-1]
        entrant_keys = wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS)
        previous = fixture.ledger
        body = previous.transaction("replace_validator", "governance", {
            "outgoing": old_seat, "incoming": "successor-seat", "payee": self.payees[-1],
            "policy": ledger.make_policy(entrant_keys.values()),
        })
        fixture.include(ledger.envelope(
            body, proof=wallet.sign_message(self.backend, entrant_keys, ledger.proof_message(body)),
            approvals={name: wallet.sign_message(self.backend, self.keys[name], ledger.tx_message(body))
                       for name in self.governors[:3]},
        ))
        self.assertIn(old_seat, fixture.ledger.state["retired_validators"])

        def quorum(message):
            return {name: wallet.sign_message(self.backend, authority_keys[name], message)
                    for name in tuple(authority_keys)[:3]}

        with TemporaryDirectory() as directory:
            root = Path(directory)
            for filename in financial_gate.FOUNDING_FILES.values():
                (root / filename).write_text(f"Disposable founding file {filename}")
            release, topology = "a" * 40, "b" * 64
            statement = {
                "schema": financial_gate.FOUNDING_APPROVAL, "chain_id": chain.chain_id, "release": release,
                "topology_sha256": topology, "issued_at": 100, "valid_until": 160,
                "founding_package": financial_gate.package_commitments(root),
                "review_evidence": {label: digest("test-evidence", label)
                                    for label in ("security", "operators", "hardware", "recovery", "economics", "legal")},
            }
            approval = {
                "statement": statement, "approvals": quorum(financial_gate.message(statement)),
                "constitution_adoption": wallet.sign_message(
                    self.backend, founder_keys, financial_gate.constitution_message(statement)),
                "founder_activation": wallet.sign_message(
                    self.backend, founder_keys, financial_gate.founder_activation_message(statement)),
            }
            scope = {"release_sha": release, "topology_sha256": topology, "founding_package": root}
            founding = financial_gate.verify(chain, policy, approval, at_unix=110, **scope)
            commissioned = financial_continuity.prepare(chain, fixture.seals[0], policy, approval, at_unix=120, **scope)
            self.assertEqual((commissioned["first_block"], commissioned["approval_id"]), (first_tip, founding.approval_id))
            with self.assertRaisesRegex(ValueError, "unavailable or expired"):
                financial_continuity.prepare(chain, fixture.seals[0], policy, approval, at_unix=200, **scope)
            receipt = {"statement": commissioned, "signatures": quorum(financial_continuity.message(commissioned))}
            sources = {
                "--genesis": (root / "genesis.json", genesis),
                "--policy": (root / "policy.json", policy),
                "--approval": (root / "approval.json", approval),
                "--first-seal": (root / "first.json", fixture.seals[0]),
            }
            inputs = ["--chain-id", chain.chain_id, "--release-sha", release, "--topology-sha256", topology,
                      "--founding-package", str(root)]
            for name, (path, data) in sources.items():
                wallet.write_json(path, data)
                inputs.extend((name, str(path)))
            output = root / "commissioning-request.json"
            with patch("qualification.commissioning_handoff.time", return_value=120):
                commissioning_handoff.main(["prepare", *inputs, "--output", str(output)])
            request = wallet.read_json(output)
            self.assertEqual(request["statement"], commissioned)
            self.assertEqual(request["transcript_base64"],
                             b64encode(financial_continuity.message(commissioned)).decode("ascii"))
            fragments = []
            for name, bundle in receipt["signatures"].items():
                path = root / f"{name}.json"
                wallet.write_json(path, {"authority": name, "signatures": bundle})
                fragments.extend(("--fragment", str(path)))
            receipt_path = root / "commissioning-receipt.json"
            command = ["assemble", *inputs, "--request", str(output), "--output", str(receipt_path)]
            with patch("qualification.commissioning_handoff.time", return_value=200):
                with patch("sys.stderr") as stderr, self.assertRaises(SystemExit):
                    commissioning_handoff.main(["prepare", *inputs, "--output", str(root / "expired.json")])
                self.assertIn("unavailable or expired", "".join(call.args[0] for call in stderr.write.call_args_list))
                self.assertFalse((root / "expired.json").exists())
                for unsafe, message in (
                    (fragments[:2], "enrolled authority quorum"),
                    ([*fragments[:4], *fragments[:2]], "duplicate commissioning authority"),
                ):
                    with patch("sys.stderr") as stderr, self.assertRaises(SystemExit):
                        commissioning_handoff.main([*command, *unsafe])
                    self.assertIn(message, "".join(call.args[0] for call in stderr.write.call_args_list))
                    self.assertFalse(receipt_path.exists())
                wallet.write_json(output, {**request, "transcript_base64": "AA=="}, replace=True)
                with patch("sys.stderr") as stderr, self.assertRaises(SystemExit):
                    commissioning_handoff.main([*command, *fragments])
                self.assertIn("exact verified founding transcript",
                              "".join(call.args[0] for call in stderr.write.call_args_list))
                self.assertFalse(receipt_path.exists())
                wallet.write_json(output, request, replace=True)
                commissioning_handoff.main([*command, *fragments])
            receipt = wallet.read_json(receipt_path)
            witness, witness_keys = self.witnesses(chain)
            snapshot = root / "snapshot"
            manifest = publish(fixture.ledger, snapshot)
            bundle = self.witness_bundle(fixture.ledger, witness, witness_keys, 195)

            def restore(at_unix):
                return restore_ledger(chain.genesis, chain.chain_id, witness, history.policy_digest(witness), bundle,
                                      manifest, lambda key: wallet.read_json(snapshot / "pages" / page_name(key)),
                                      at_unix=at_unix, minimum_height=2, backend=self.backend)

            current, checkpoint_keys = restore(200)
            self.assertEqual(current.tip, fixture.ledger.tip)
            with self.assertRaisesRegex(ValueError, "valid|expired|time"):
                restore(285)
            read_seal = lambda h: fixture.seals[h - 1]
            with self.assertRaisesRegex(ValueError, "unavailable or expired"):
                financial_gate.verify(chain, policy, approval, at_unix=200, other_keys=checkpoint_keys, **scope)
            scope.update(checkpoint_bundle=bundle, witness_policy=witness, witness_pin=history.policy_digest(witness))
            continued = financial_continuity.verify(chain, self.validators[0], read_seal, receipt, policy,
                                                   approval, at_unix=200, **scope)
            self.assertEqual(continued.authorization, founding)
            self.assertEqual((continued.height, continued.block_id), (current.height, current.tip))
            with self.assertRaisesRegex(ValueError, "current validator roster"):
                financial_continuity.verify(chain, old_seat, read_seal, receipt, policy,
                                            approval, at_unix=200, **scope)
            genesis_witness = self.witness_bundle(chain, witness, witness_keys, 195)
            with self.assertRaisesRegex(ValueError, "height|checkpoint"):
                financial_continuity.verify(chain, self.validators[0], read_seal, receipt, policy,
                                            approval, at_unix=200, **{**scope, "checkpoint_bundle": genesis_witness})
            with self.assertRaisesRegex(ValueError, "enrolled authority quorum"):
                financial_continuity.verify(chain, self.validators[0], read_seal, {**receipt, "signatures": {}},
                                            policy, approval, at_unix=200, **scope)
            for changes, reason in (({"first_block": current.tip}, "retained witness checkpoint"),
                                    ({"observed_at": 160}, "unavailable or expired"),
                                    ({"approval_id": digest("other-approval", {})}, "exact authenticated SOV")):
                evidence = {**commissioned, **changes}
                signed = {"statement": evidence, "signatures": quorum(financial_continuity.message(evidence))}
                with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, reason):
                    financial_continuity.verify(chain, self.validators[0], read_seal, signed, policy,
                                                approval, at_unix=200, **scope)

            operator = _OperatorPeer.__new__(_OperatorPeer)
            operator.identity = self.validators[0]
            operator.authorized_deployment = None
            operator.store = SimpleNamespace(validator=operator.identity)
            operator.ledger, operator.base_height, operator.certified_base = current, 0, None
            operator._read_retained = lambda height: {"seal": read_seal(height)}
            operator._check_commissioned_store(continued)
            self.assertIsNone(operator.certified_base)
            with self.assertRaisesRegex(ValueError, "current identity or founding approval"):
                _OperatorPeer(old_seat, root, genesis, self.backend, None, {}, approval_keys=None, restart=None,
                              external_signing=True, activation=continued.authorization, continuity=continued)
            with self.assertRaisesRegex(ValueError, "requires verified commissioning evidence"):
                _OperatorPeer(self.validators[0], root, genesis, self.backend, None, {},
                              approval_keys=None, restart=None, certified_base=current,
                              external_signing=True, activation=continued.authorization)
            with (patch.object(LiveNode, "__init__", return_value=None),
                  patch.object(_OperatorPeer, "_check_commissioned_store") as check):
                peer = _OperatorPeer(self.validators[0], root, genesis, self.backend, None, {},
                                     approval_keys=None, restart=None, external_signing=True,
                                     activation=continued.authorization, continuity=continued)
                self.assertIsNone(peer.founding_deadline)
                check.assert_called_once_with(continued)
            operator.ledger = verify_certified(chain, fixture.seals[0])
            with self.assertRaisesRegex(ValueError, "does not cover"):
                operator._check_commissioned_store(continued)

    @unittest.skipUnless(os.name == "posix", "The native operator path requires POSIX custody and service APIs")
    def test_initial_sov_operator_serves_first_certificate_while_waiting_for_commissioning(self):
        from qualification.live_peer import _OperatorPeer

        peer = _OperatorPeer.__new__(_OperatorPeer)
        peer.founding_deadline = 160
        peer.authorized_deployment = None
        peer.ledger = SimpleNamespace(height=0, _state={})
        with patch("qualification.live_peer.time", return_value=160), patch.object(LiveNode, "poll") as poll:
            with self.assertRaisesRegex(ValueError, "expired before certified commencement"):
                peer.poll()
            poll.assert_not_called()
            peer.ledger.height = 1
            peer.poll()
            poll.assert_not_called()
            self.assertFalse(peer.active)
            with self.assertRaisesRegex(ValueError, "verified commissioning evidence"):
                peer._install({}, "peer-sync")
            peer.founding_deadline = None
            peer.poll()
            poll.assert_called_once_with()

    @unittest.skipUnless(os.name == "posix", "The native operator path requires POSIX custody and service APIs")
    def test_canonical_sov_restart_requires_independent_opening_witness_inputs(self):
        from qualification.live_peer import _commissioning_inputs

        genesis = {"financial_authority": "pinned", "native_asset": {"symbol": "SOV"}}
        current = {"commissioning_receipt": "receipt", "commissioning_checkpoint": "head",
                   "commissioning_witness_policy": "policy", "commissioning_witness_pin": "pin"}
        self.assertFalse(any(_commissioning_inputs(SimpleNamespace(), genesis)[0]))
        with self.assertRaisesRegex(ValueError, "independent opening checkpoint"):
            _commissioning_inputs(SimpleNamespace(**current), genesis)
        args = SimpleNamespace(**current, opening_witness_policy="opening-policy", opening_witness_pin="opening-pin",
                               opening_checkpoint="opening")
        self.assertEqual(_commissioning_inputs(args, genesis)[1], ("opening-policy", "opening-pin", "opening"))
        with self.assertRaisesRegex(ValueError, "valueless genesis"):
            _commissioning_inputs(args, {})

    @unittest.skipUnless(os.name == "posix", "The native operator path requires POSIX custody and service APIs")
    def test_canonical_sov_startup_refuses_a_version_one_approval(self):
        from qualification.live_peer import _OperatorPeer

        base = self.chain(compensation=True)
        keys = {f"authority-{i}": wallet.new_keys(self.backend, ledger.PQ_ONLY_ALGORITHMS) for i in range(4)}
        policy = {"schema": financial_gate.POLICY,
                  "authorities": {name: ledger.make_policy(bundle.values()) for name, bundle in keys.items()}}
        genesis = {**base.genesis, "native_asset": {"symbol": "SOV", "decimals": 9},
                   "financial_authority": financial_gate.policy_pin(policy)}
        sov = StandardNativeLedger(genesis, self.backend)
        release, topology = "a" * 40, "b" * 64
        statement = {"schema": financial_gate.APPROVAL, "chain_id": sov.chain_id, "release": release,
                     "topology_sha256": topology, "issued_at": 100, "valid_until": 160,
                     "review_evidence": {label: digest("test-evidence", label)
                                         for label in ("security", "operators", "hardware", "recovery", "economics")}}
        approval = {"statement": statement, "approvals": {
            name: wallet.sign_message(self.backend, keys[name], financial_gate.message(statement))
            for name in tuple(keys)[:3]}}
        recorded = financial_gate.verify(sov, policy, approval, release_sha=release, topology_sha256=topology, at_unix=110)
        with TemporaryDirectory() as directory, self.assertRaisesRegex(ValueError, "version-two founder"):
            _OperatorPeer(self.validators[0], Path(directory), genesis, self.backend, None, {},
                          approval_keys=None, restart=None, external_signing=True, activation=recorded)

    def test_public_intake_bridge_cannot_route_governance_to_the_peer(self):
        chain = self.chain()
        item = self.transfer(chain)
        with patch("qualification.intake_bridge.submit", return_value={"accepted": True}) as resolved:
            self.assertTrue(process(Path("/fixture"), {"schema": INTAKE, "envelope": item})["accepted"])
            resolved.assert_called_once()
        body = chain.transaction("retire_family", "governance", {"family": "lattice"})
        with patch("qualification.intake_bridge.submit") as sealed:
            with self.assertRaisesRegex(ValueError, "signed account operations"):
                process(Path("/fixture"), {"schema": INTAKE, "envelope": ledger.envelope(body)})
            sealed.assert_not_called()
