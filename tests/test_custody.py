"""Real signature, certified replay, and encrypted custody tests."""

from copy import deepcopy
from pathlib import Path
import stat
import tempfile
import unittest

from cryptogenesis.archive import verify_archive, write_archive
from cryptogenesis.backup import backup_wallet, restore_wallet
from cryptogenesis.crypto import DEFAULT_ALGORITHMS, OpenSSLCrypto
from cryptogenesis.custody import (
    CustodyError, combine_fragments, inspect_request, load_pinned_history, prepare_request, sign_request,
)
from cryptogenesis.ledger import Ledger, LedgerError, block_message, make_genesis, make_policy
from cryptogenesis.node import NodeError
from cryptogenesis.wallet import WalletError, load_wallet, new_keys, read_json, save_wallet, write_json


class OfflineCustodyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.keys = {actor: new_keys(cls.crypto) for actor in ("alice", "bob", "recovery", "v1", "v2", "v3", "v4")}
        cls.genesis = make_genesis(
            {actor: {"balance": 50 if actor == "alice" else 0, "policy": make_policy(cls.keys[actor].values())}
             for actor in ("alice", "bob")},
            {actor: make_policy(cls.keys[actor].values()) for actor in ("v1", "v2", "v3", "v4")},
            survivor_only_retirement=True,
        )

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.ledger = Ledger(self.genesis, self.crypto)

    def approve(self, request, *, ledger=None):
        return inspect_request(self.ledger if ledger is None else ledger, request)["request_id"]

    def fragment(self, request, actor, algorithm, *, purpose="authorize"):
        wallet = self.root / f"{actor}.{algorithm}.wallet.json"
        if not wallet.exists():
            save_wallet(wallet, {algorithm: self.keys[actor][algorithm]})
        return sign_request(self.ledger, request, self.approve(request), wallet, algorithm, purpose=purpose)

    def transfer(self, amount=7, *, valid_for=20):
        return prepare_request(self.ledger, "transfer", "alice", {"to": "bob", "amount": amount}, valid_for=valid_for)

    def commit(self, txs):
        body = self.ledger.prepare_block(txs)
        certificate = {
            validator: {algorithm: self.crypto.sign(self.keys[validator][algorithm], block_message(body))
                        for algorithm in DEFAULT_ALGORITHMS[:2]}
            for validator in ("v1", "v2", "v3")
        }
        block = {"body": body, "certificate": certificate}
        self.ledger.commit(block)
        return block

    def test_two_offline_families_authorize_certified_transaction(self):
        genesis_archive = self.root / "genesis.jsonl"
        write_archive(genesis_archive, self.genesis, [])
        trusted = load_pinned_history(genesis_archive, self.ledger.chain_id, self.ledger.tip)
        request = prepare_request(trusted, "transfer", "alice", {"to": "bob", "amount": 7})
        request_id = self.approve(request, ledger=trusted)
        fragments = [self.fragment(request, "alice", algorithm) for algorithm in DEFAULT_ALGORITHMS[:2]]
        transaction = combine_fragments(trusted, request, request_id, fragments)
        self.assertEqual(set(transaction["signatures"]), set(DEFAULT_ALGORITHMS[:2]))
        self.assertEqual(transaction["proof"], {})
        block = self.commit([transaction])
        archive = self.root / "certified.jsonl"
        write_archive(archive, self.genesis, [block])
        replayed = verify_archive(archive, expected_chain_id=trusted.chain_id, expected_tip=self.ledger.tip)
        self.assertEqual(replayed.state["accounts"]["alice"]["balance"], 43)
        self.assertEqual(replayed.state["accounts"]["bob"]["balance"], 7)
        with self.assertRaisesRegex(CustodyError, "pinned archive head"):
            combine_fragments(replayed, request, request_id, fragments)
        with self.assertRaises(NodeError):
            load_pinned_history(archive, trusted.chain_id, trusted.tip)

    def test_threshold_wrong_wallet_and_approved_intent_are_enforced(self):
        request = self.transfer()
        approved = self.approve(request)
        fragment = self.fragment(request, "alice", "ed25519")
        wallet = self.root / "alice.ed25519.wallet.json"
        with self.assertRaisesRegex(LedgerError, "insufficient distinct"):
            combine_fragments(self.ledger, request, approved, [fragment])
        with self.assertRaisesRegex(CustodyError, "duplicate"):
            combine_fragments(self.ledger, request, approved, [fragment, fragment])
        with self.assertRaisesRegex(CustodyError, "approved commitment"):
            sign_request(self.ledger, self.transfer(8), approved, wallet, "ed25519")
        with self.assertRaisesRegex(CustodyError, "match"):
            self.fragment(request, "bob", "ed25519")
        pooled = self.root / "pooled.wallet.json"
        save_wallet(pooled, self.keys["alice"])
        with self.assertRaisesRegex(WalletError, "only the selected family key"):
            sign_request(self.ledger, request, approved, pooled, "ed25519")

    def test_request_receipt_cannot_be_moved_to_another_anchor(self):
        request = self.transfer()
        fragment = self.fragment(request, "alice", "ed25519")
        self.commit([])
        newer = self.transfer(valid_for=19)
        self.assertEqual(request["transaction"], newer["transaction"])
        wrong_context = {**fragment, "request_id": self.approve(newer)}
        with self.assertRaisesRegex(CustodyError, "receipt signature"):
            combine_fragments(self.ledger, newer, self.approve(newer), [wrong_context])

    def test_recovery_enrollment_requires_every_new_key_in_proof_domain(self):
        payload = {"policy": make_policy(self.keys["recovery"].values())}
        request = prepare_request(self.ledger, "set_recovery", "alice", payload)
        approved = self.approve(request)
        signatures = [self.fragment(request, "alice", algorithm) for algorithm in DEFAULT_ALGORITHMS[:2]]
        proofs = [self.fragment(request, "recovery", algorithm, purpose="proof") for algorithm in DEFAULT_ALGORITHMS]
        with self.assertRaisesRegex(LedgerError, "every new key"):
            combine_fragments(self.ledger, request, approved, signatures + proofs[:2])
        transaction = combine_fragments(self.ledger, request, approved, signatures + proofs)
        self.commit([transaction])
        self.assertEqual(self.ledger.state["accounts"]["alice"]["recovery"], payload["policy"])
        with self.assertRaisesRegex(CustodyError, "account operations only"):
            prepare_request(self.ledger, "retire_family", "governance", {"family": "lattice"})

    def test_encrypted_backup_recovers_original_key_without_overwrite(self):
        wallet = self.root / "single.wallet.json"
        keys = {"ed25519": self.keys["alice"]["ed25519"]}
        save_wallet(wallet, keys)
        backup, fresh, restored = (self.root / name for name in ("backup.json", "fresh.json", "restored.wallet.json"))
        passphrase = "temporary test passphrase only"
        backup_wallet(wallet, backup, passphrase)
        backup_wallet(wallet, fresh, passphrase)
        self.assertNotEqual(backup.read_bytes(), fresh.read_bytes())
        self.assertNotIn(b"PRIVATE KEY", backup.read_bytes())
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o600)
        with self.assertRaisesRegex(WalletError, "authentication failed"):
            restore_wallet(backup, restored, "different temporary test passphrase")
        self.assertFalse(restored.exists())
        changed = deepcopy(read_json(backup))
        changed["ops_limit"] = 10_000
        excessive = self.root / "excessive.json"
        write_json(excessive, changed)
        with self.assertRaisesRegex(WalletError, "unsupported encrypted wallet backup profile"):
            restore_wallet(excessive, restored, passphrase)
        restore_wallet(backup, restored, passphrase)
        self.assertEqual(load_wallet(restored, self.crypto), keys)
        self.assertEqual(stat.S_IMODE(restored.stat().st_mode), 0o600)
        original = restored.read_bytes()
        with self.assertRaises(FileExistsError):
            restore_wallet(backup, restored, passphrase)
        self.assertEqual(restored.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
