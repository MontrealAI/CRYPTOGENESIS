"""Adversarial coordinator, recovery, and archive tests with real signatures.

The transport is deterministic in-process test plumbing. Validator state,
transaction authorization, vote verification and certificates use the actual
OpenSSL backend. The separate integration demo exercises real HTTP processes.
"""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptogenesis import archive, operations
from cryptogenesis.codec import canonical, loads
from cryptogenesis.crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from cryptogenesis.lab import run_forgery_lab
from cryptogenesis.ledger import Ledger, LedgerError, block_id, block_message, envelope, make_genesis, make_policy, tx_message
from cryptogenesis.network import Coordinator, VALIDATORS
from cryptogenesis.node import NodeError
from cryptogenesis.wallet import load_wallet, read_json, save_wallet, sign_message, write_json


class NetworkComponentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.wallets = {identity: {algorithm: cls.crypto.generate(algorithm) for algorithm in DEFAULT_ALGORITHMS}
                       for identity in ("alice", "bob", *VALIDATORS)}
        cls.genesis = make_genesis(
            {identity: {"balance": 1000 if identity == "alice" else 0,
                        "policy": make_policy(cls.wallets[identity].values())}
             for identity in ("alice", "bob")},
            {identity: make_policy(cls.wallets[identity].values()) for identity in VALIDATORS})

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="cryptogenesis-network-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        write_json(self.root / "genesis.json", self.genesis)
        write_json(self.root / "control.json", {"schema": 1, "tokens": {name: "test-only-control-" + name + "x" * 32 for name in VALIDATORS}})
        self.urls = {name: f"http://127.0.0.1:{14001 + index}" for index, name in enumerate(VALIDATORS)}
        self.identities = {url: name for name, url in self.urls.items()}
        write_json(self.root / "endpoints.json", self.urls)
        for identity, keys in self.wallets.items():
            save_wallet(self.root / "wallets" / f"{identity}.wallet.json", keys)
        self.nodes = {name: Ledger(self.genesis, self.crypto) for name in VALIDATORS}
        self.histories = {name: [] for name in VALIDATORS}
        self.votes = {}
        self.bad_status = {}
        self.bad_vote = {}
        self.unavailable_votes = set()
        self.drop_acknowledgement = set()
        self.ignore_commit = set()
        self.before_commit = None
        self.before_vote = None
        self.vote_requests = []
        backend_patch = patch("cryptogenesis.network.OpenSSLCrypto", return_value=self.crypto)
        backend_patch.start()
        self.addCleanup(backend_patch.stop)
        transport_patch = patch("cryptogenesis.network.request", side_effect=self.request)
        transport_patch.start()
        self.addCleanup(transport_patch.stop)
        self.coordinator = Coordinator(self.root)

    def status(self, name):
        ledger = self.nodes[name]
        return {"version": "0.1.0", "chain_id": ledger.chain_id, "height": ledger.height,
                "tip": ledger.tip, "validator": name, "state": ledger.state,
                "mode": "experimental-coordinated-quorum"}

    def request(self, url, route, *, token=None, data=None):
        name = self.identities[url]
        ledger = self.nodes[name]
        if route == "/state":
            return deepcopy(self.bad_status[name]) if name in self.bad_status else self.status(name)
        if route.startswith("/blocks/"):
            index = int(route.rsplit("/", 1)[1]) - 1
            if not 0 <= index < len(self.histories[name]):
                raise NodeError("block unavailable")
            return deepcopy(self.histories[name][index])
        if route == "/vote":
            self.vote_requests.append((name, block_id(data)))
            if self.before_vote:
                self.before_vote(name, data)
            if name in self.unavailable_votes:
                raise NodeError("test node unavailable")
            if name in self.bad_vote:
                value = self.bad_vote[name]
                return value(name, data) if callable(value) else deepcopy(value)
            ledger.validate_proposal(data)
            key = name, data["height"]
            if key in self.votes:
                if self.votes[key]["block_id"] != block_id(data):
                    raise NodeError("test validator remains locked to its prior vote")
                return deepcopy(self.votes[key])
            state = ledger.state
            vote = {"validator": name, "block_id": block_id(data),
                    "signatures": sign_message(self.crypto, self.wallets[name], block_message(data),
                        retired=state["retired_families"], policy=state["validators"][name])}
            self.votes[key] = deepcopy(vote)
            return vote
        if route == "/commit":
            if self.before_commit:
                self.before_commit(name, data)
            if name in self.ignore_commit:
                return {"height": data["body"]["height"], "block_id": block_id(data["body"])}
            if ledger.height < data["body"]["height"]:
                receipt = ledger.commit(data)
                self.histories[name].append(deepcopy(data))
            else:
                receipt = {"height": data["body"]["height"], "block_id": block_id(data["body"])}
            if name in self.drop_acknowledgement:
                raise NodeError("test delivery acknowledgement lost")
            return receipt
        raise AssertionError(f"unexpected route {route}")

    def transaction(self, amount=10, ledger=None):
        ledger = ledger or self.nodes[VALIDATORS[0]]
        body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        return envelope(body, sign_message(self.crypto, self.wallets["alice"], tx_message(body)))

    def certified(self, transaction=None):
        ledger = Ledger(self.genesis, self.crypto)
        body = ledger.prepare_block([transaction or self.transaction(25, ledger)])
        return {"body": body, "certificate": {name: sign_message(self.crypto, self.wallets[name], block_message(body))
                for name in VALIDATORS[:3]}}

    def test_snapshot_skips_malformed_status_and_foreign_chain(self):
        self.bad_status[VALIDATORS[-1]] = []
        foreign = self.status(VALIDATORS[-2])
        foreign["chain_id"] = "a different genesis"
        self.bad_status[VALIDATORS[-2]] = foreign
        ledger, blocks = self.coordinator.snapshot()
        self.assertEqual(ledger.chain_id, self.nodes[VALIDATORS[0]].chain_id)
        self.assertEqual(ledger.height, 0)
        self.assertEqual(blocks, [])

    def test_snapshot_reconstructs_state_and_skips_fabricated_balances(self):
        block = self.certified()
        for name in VALIDATORS:
            self.nodes[name].commit(block)
            self.histories[name].append(deepcopy(block))
        false = self.status(VALIDATORS[-1])
        false["state"]["accounts"]["bob"]["balance"] = 999999
        self.bad_status[VALIDATORS[-1]] = false
        ledger, _ = self.coordinator.snapshot()
        self.assertEqual(ledger.height, 1)
        self.assertEqual(ledger.state["accounts"]["bob"]["balance"], 25)

    def test_snapshot_rejects_invalid_higher_certificate(self):
        block = self.certified()
        name = VALIDATORS[-1]
        self.nodes[name].commit(block)
        block["certificate"][VALIDATORS[0]]["ml-dsa-65"] = "forged"
        self.histories[name].append(block)
        ledger, _ = self.coordinator.snapshot()
        self.assertEqual(ledger.height, 0)

    def test_invalid_fourth_vote_does_not_poison_honest_quorum(self):
        self.bad_vote[VALIDATORS[-1]] = lambda name, body: {
            "validator": name, "block_id": block_id(body), "signatures": {"ed25519": "forged"}}
        result = self.coordinator.submit(self.transaction())
        self.assertEqual(result["certificate_validators"], list(VALIDATORS[:3]))
        self.assertEqual(result["committed_nodes"], list(VALIDATORS))
        self.assertTrue(all(ledger.height == 1 for ledger in self.nodes.values()))

    def test_malformed_fourth_vote_is_ignored(self):
        self.bad_vote[VALIDATORS[-1]] = None
        result = self.coordinator.submit(self.transaction())
        self.assertEqual(len(result["certificate_validators"]), 3)

    def test_missing_quorum_retains_exact_proposal_and_resume_reuses_votes(self):
        self.unavailable_votes = set(VALIDATORS[2:])
        transaction = self.transaction()
        with self.assertRaisesRegex(NodeError, "resume the exact saved proposal"):
            self.coordinator.submit(transaction)
        pending = list((self.root / "pending").glob("*.json"))
        self.assertEqual(len(pending), 1)
        proposal = read_json(pending[0])
        self.assertTrue(all(ledger.height == 0 for ledger in self.nodes.values()))
        old_votes = deepcopy(self.votes)
        self.unavailable_votes.clear()
        result = self.coordinator.resume(pending[0])
        self.assertEqual(result["block_id"], block_id(proposal))
        for key, value in old_votes.items():
            self.assertEqual(self.votes[key], value)
        self.assertTrue(result["delivery_complete"])

    def test_certificate_is_durable_before_distribution(self):
        checks = []

        def before_commit(name, block):
            files = list((self.root / "pending").glob("*-certified.json"))
            self.assertEqual(len(files), 1)
            self.assertEqual(read_json(files[0]), block)
            checks.append(name)

        self.before_commit = before_commit
        self.coordinator.submit(self.transaction())
        self.assertEqual(set(checks), set(VALIDATORS))

    def test_false_commit_acknowledgement_is_not_counted(self):
        self.ignore_commit.add(VALIDATORS[-1])
        result = self.coordinator.submit(self.transaction())
        self.assertEqual(result["committed_nodes"], list(VALIDATORS[:3]))
        self.assertFalse(result["delivery_complete"])

    def test_lost_acknowledgements_resume_without_new_votes(self):
        self.drop_acknowledgement = set(VALIDATORS)
        result = self.coordinator.submit(self.transaction())
        self.assertEqual(result["committed_nodes"], [])
        self.assertTrue(Path(result["pending_certificate"]).exists())
        requests = len(self.vote_requests)
        self.drop_acknowledgement.clear()
        recovered = self.coordinator.resume(result["pending_certificate"])
        self.assertEqual(len(self.vote_requests), requests)
        self.assertTrue(recovered["delivery_complete"])
        self.assertEqual(recovered["block_id"], result["block_id"])

    def test_resume_rejects_conflict_with_verified_history(self):
        result = self.coordinator.submit(self.transaction())
        different = deepcopy(result["block"]["body"])
        different["state_root"] = "different"
        path = self.root / "conflicting-proposal.json"
        write_json(path, different)
        with self.assertRaisesRegex(NodeError, "conflicts"):
            self.coordinator.resume(path)

    def test_resume_checks_saved_certificate_even_if_body_already_known(self):
        result = self.coordinator.submit(self.transaction())
        corrupted = deepcopy(result["block"])
        corrupted["certificate"][VALIDATORS[0]]["ed25519"] = "invalid"
        path = self.root / "corrupted-certificate.json"
        write_json(path, corrupted)
        with self.assertRaises(LedgerError):
            self.coordinator.resume(path)

    def test_rotation_saves_replacement_keys_and_envelope_before_votes(self):
        checks = []

        def before_vote(name, proposal):
            tx = proposal["transactions"][0]
            policy = tx["body"]["payload"]["policy"]
            candidate = read_json(self.root / "wallets" / "alice.v2.wallet.json")
            self.assertEqual({algorithm: item["public_key"] for algorithm, item in candidate["keys"].items()}, policy["keys"])
            self.assertEqual(read_json(self.root / "pending" / "alice-rotation-v2.json"), tx)
            checks.append(name)

        self.before_vote = before_vote
        result = operations.rotate(self.root, "alice")
        self.assertEqual(set(checks), set(VALIDATORS))
        self.assertEqual(result["activated_wallets"], ["alice"])
        current = load_wallet(self.root / "wallets" / "alice.wallet.json", self.crypto)
        self.assertEqual({name: key.public_key for name, key in current.items()},
                         self.nodes[VALIDATORS[0]].state["accounts"]["alice"]["policy"]["keys"])

    def test_rotation_retry_reuses_saved_keys_and_signed_envelope(self):
        self.unavailable_votes = set(VALIDATORS[2:])
        with self.assertRaises(NodeError):
            operations.rotate(self.root, "alice")
        pending = self.root / "pending" / "alice-rotation-v2.json"
        exact = pending.read_bytes()
        self.unavailable_votes.clear()
        with patch("cryptogenesis.operations.new_keys", side_effect=AssertionError("must reuse durable keys")):
            result = operations.rotate(self.root, "alice")
        self.assertEqual(pending.read_bytes(), exact)
        self.assertEqual(result["activated_wallets"], ["alice"])

    def test_lost_rotation_acknowledgement_recovers_matching_wallet(self):
        self.drop_acknowledgement = set(VALIDATORS)
        result = operations.rotate(self.root, "alice")
        self.assertEqual(result["activated_wallets"], [])
        before = load_wallet(self.root / "wallets" / "alice.wallet.json", self.crypto)
        self.assertEqual(before["ed25519"].public_key, self.wallets["alice"]["ed25519"].public_key)
        self.drop_acknowledgement.clear()
        with patch("cryptogenesis.operations.new_keys", side_effect=AssertionError("recovery must not invent keys")):
            recovered = operations.resume(self.root, self.root / "pending" / "alice-rotation-v2.json")
        self.assertEqual(recovered["activated_wallets"], ["alice"])
        active = load_wallet(self.root / "wallets" / "alice.wallet.json", self.crypto)
        self.assertEqual({name: key.public_key for name, key in active.items()},
                         self.nodes[VALIDATORS[0]].state["accounts"]["alice"]["policy"]["keys"])

    def test_actor_path_traversal_is_rejected_before_wallet_access(self):
        with patch("cryptogenesis.operations.load_wallet", side_effect=AssertionError("no wallet should be opened")):
            with self.assertRaises(ValueError):
                operations.transfer(self.root, "../alice", "bob", 1)
            with self.assertRaises(ValueError):
                operations.rotate(self.root, "../../alice")
        for identity in ("../alice", "/etc/passwd", "..\\alice", ".", ".."):
            with self.subTest(identity=identity), self.assertRaises(NodeError):
                operations._wallet_path(self.root, identity)

    def test_retirement_can_use_three_available_governance_wallets(self):
        (self.root / "wallets" / f"{VALIDATORS[-1]}.wallet.json").unlink()
        result = operations.retire(self.root, "elliptic-curve")
        self.assertTrue(result["delivery_complete"])
        self.assertEqual(self.nodes[VALIDATORS[0]].state["retired_families"], ["elliptic-curve"])

    def test_archive_roundtrip_footer_and_external_checkpoint(self):
        block = self.certified()
        path = self.root / "public.jsonl"
        archive.write_archive(path, self.genesis, [block])
        footer = loads(path.read_bytes().splitlines()[-1])
        self.assertEqual(footer["format"], "cryptogenesis.archive.end.v1")
        checkpoint = {"schema": 1, "chain_id": block["body"]["chain_id"], "height": 1, "block_id": block_id(block["body"])}
        replayed = archive.verify_archive(path, expected_chain_id=checkpoint["chain_id"], expected_tip=checkpoint["block_id"],
                                          checkpoint=checkpoint, crypto=self.crypto)
        self.assertEqual(replayed.height, 1)
        self.assertNotIn(b"PRIVATE KEY", path.read_bytes())

    def test_archive_detects_boundary_and_midline_truncation(self):
        block = self.certified()
        path = self.root / "complete.jsonl"
        archive.write_archive(path, self.genesis, [block])
        lines = path.read_bytes().splitlines(keepends=True)
        for name, content in (("boundary", b"".join(lines[:-1])), ("midline", lines[0] + lines[1][:100])):
            target = self.root / f"{name}.jsonl"
            target.write_bytes(content)
            with self.subTest(name=name), self.assertRaises(ValueError):
                archive.verify_archive(target, crypto=self.crypto)

    def test_archive_rejects_footer_tampering_and_trailing_data(self):
        block = self.certified()
        path = self.root / "complete.jsonl"
        archive.write_archive(path, self.genesis, [block])
        lines = path.read_bytes().splitlines(keepends=True)
        footer = loads(lines[-1])
        footer["height"] = 0
        tampered = self.root / "tampered.jsonl"
        tampered.write_bytes(b"".join(lines[:-1]) + canonical(footer) + b"\n")
        trailing = self.root / "trailing.jsonl"
        trailing.write_bytes(path.read_bytes() + b"\n")
        for target in (tampered, trailing):
            with self.subTest(target=target.name), self.assertRaises(ValueError):
                archive.verify_archive(target, crypto=self.crypto)

    def test_forged_prefix_footer_is_not_an_independent_trust_anchor(self):
        block = self.certified()
        path = self.root / "prefix.jsonl"
        archive.write_archive(path, self.genesis, [])
        # A well-formed prefix is a valid historical archive, not proof that it
        # is the complete history intended by an independently trusted party.
        self.assertEqual(archive.verify_archive(path, crypto=self.crypto).height, 0)
        with self.assertRaises(NodeError):
            archive.verify_archive(path, expected_tip=block_id(block["body"]), crypto=self.crypto)
        checkpoint = {"schema": 1, "chain_id": block["body"]["chain_id"], "height": 1, "block_id": block_id(block["body"])}
        with self.assertRaises(NodeError):
            archive.verify_archive(path, checkpoint=checkpoint, crypto=self.crypto)

    def test_archive_rejects_bad_signature_and_never_overwrites(self):
        block = self.certified()
        path = self.root / "public.jsonl"
        archive.write_archive(path, self.genesis, [block])
        original = path.read_bytes()
        with self.assertRaises(NodeError):
            archive.write_archive(path, self.genesis, [])
        self.assertEqual(path.read_bytes(), original)
        lines = original.splitlines(keepends=True)
        block["certificate"][VALIDATORS[0]]["ed25519"] = "bad"
        path.write_bytes(lines[0] + canonical(block) + b"\n" + lines[-1])
        with self.assertRaises(LedgerError):
            archive.verify_archive(path, crypto=self.crypto)

    def test_archive_checkpoint_schema_and_chain_are_checked(self):
        path = self.root / "genesis-only.jsonl"
        archive.write_archive(path, self.genesis, [])
        base = Ledger(self.genesis, self.crypto)
        valid = {"schema": 1, "chain_id": base.chain_id, "height": 0, "block_id": base.tip}
        for field, value in (("height", True), ("schema", True), ("chain_id", "wrong"), ("block_id", "wrong")):
            checkpoint = {**valid, field: value}
            with self.subTest(field=field), self.assertRaises(NodeError):
                archive.verify_archive(path, checkpoint=checkpoint, crypto=self.crypto)

    def test_forgery_lab_preserves_negative_controls(self):
        report = run_forgery_lab(self.genesis, self.wallets, crypto=self.crypto)
        self.assertTrue(report["all_passed"])
        self.assertEqual(report["passed"], report["total"])
        controls = [case for case in report["cases"] if "negative_control" in case["name"]]
        self.assertEqual(len(controls), 2)
        self.assertTrue(all(case["expected"] == case["observed"] == "accept" for case in controls))


if __name__ == "__main__":
    unittest.main()
