import unittest
from unittest.mock import patch

from cryptogenesis import codec, native_accounts, snapshot_account_queries, state_pages, state_proof
from cryptogenesis.ledger import LedgerError
from cryptogenesis.sdk import ACCOUNT_RECORD


class SnapshotAccountQueries(unittest.TestCase):
    def setUp(self):
        rows = {f"member-{i:03}": {"balance": i, "nonce": 0} for i in range(64)}
        self.accounts = native_accounts.Accounts.from_records(rows)
        state = {"accounts": self.accounts, "evolution_registry": {"active": {
            native_accounts.COMPONENT: {"implementation": native_accounts.IMPLEMENTATION,
                                        "reservation": {"accounts": 64}},
        }}}
        self.manifest = state_pages.index(state)
        self.root = state_pages.root(self.manifest)
        self.objects = {commitment: codec.canonical(document)
                        for commitment, document in self.accounts.objects()}
        self.calls = []

    def fetch(self, commitment, limit):
        self.calls.append((commitment, limit))
        return self.objects[commitment]

    def verify(self, keys, root=None, fetch=None):
        return snapshot_account_queries.verify_snapshot_accounts(self.manifest, root or self.root, keys,
                                                   fetch or self.fetch)

    def test_ordered_legacy_parity_and_shared_witnesses(self):
        keys = ["member-023", "member-041", "member-004", "member-023", "member-005"]
        batch = self.verify(keys)
        legacy = []
        for key in keys:
            proof = {"schema": ACCOUNT_RECORD, "manifest": self.manifest, "section": "accounts",
                     "key": key, "nodes": self.accounts.proof(key)}
            result = state_proof.verify_record_proof(proof, self.root, "accounts", key, ACCOUNT_RECORD)
            legacy.append([key, result])
        self.assertEqual(batch, codec.canonical(legacy))
        expected = {native_accounts.node_digest(node) for key in keys for node in self.accounts.proof(key)}
        self.assertEqual(set(item[0] for item in self.calls), expected)
        self.assertEqual(len(self.calls), len(expected))

    def test_verifier_uses_a_private_manifest_copy(self):
        def capture(checked):
            self.assertIsNot(checked, self.manifest)
            self.assertIsNot(checked["metadata"], self.manifest["metadata"])
            return self.root

        with patch.object(state_pages, "root", side_effect=capture):
            result = self.verify(["member-001"])
        self.assertEqual(codec.loads(result), [["member-001", self.accounts["member-001"]]])

    def test_invalid_request_and_untrusted_root_refuse_before_reads(self):
        for value in ([], ["bad/name"], ["member-001"] * 129):
            with self.assertRaises(LedgerError):
                self.verify(value)
        with self.assertRaisesRegex(LedgerError, "verified state root"):
            self.verify(["member-001"], root="a different independently retained root")
        self.assertEqual(self.calls, [])

    def test_missing_account_refuses_complete_batch(self):
        with self.assertRaisesRegex(LedgerError, "omits the requested record"):
            self.verify(["member-001", "absent-account"])

    def test_unavailable_then_unrelated_witness(self):
        def unavailable(_commitment, _limit):
            raise FileNotFoundError("public witness unavailable")

        with self.assertRaises(FileNotFoundError):
            self.verify(["member-001"], fetch=unavailable)
        unrelated = next(blob for digest, blob in self.objects.items()
                         if digest != self.manifest["account_tree"])
        with self.assertRaisesRegex(ValueError, "authenticated commitment"):
            self.verify(["member-001"], fetch=lambda _commitment, _limit: unrelated)

    def test_cumulative_witness_and_result_limits(self):
        root_node = self.objects[self.manifest["account_tree"]]
        with patch.object(snapshot_account_queries, "MAX_SNAPSHOT_ACCOUNT_WITNESS_BYTES", len(root_node)):
            with self.assertRaisesRegex(LedgerError, "witness budget exhausted"):
                self.verify(["member-001"])
            self.assertEqual(self.calls, [(self.manifest["account_tree"], len(root_node))])
        with patch.object(snapshot_account_queries, "MAX_SNAPSHOT_ACCOUNT_WITNESSES", 1):
            with self.assertRaisesRegex(LedgerError, "witness budget exhausted"):
                self.verify(["member-001"])
        with patch.object(codec, "MAX_BYTES", 256):
            with self.assertRaisesRegex(LedgerError, "response exceeds"):
                snapshot_account_queries._encode_snapshot_accounts(["member-001"] * 100,
                                                      {"member-001": self.accounts["member-001"]})
