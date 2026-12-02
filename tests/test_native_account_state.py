from copy import deepcopy
import unittest

from cryptogenesis import native_accounts, state_pages
from cryptogenesis.codec import digest
from qualification.live_admission import MAX_MIGRATION_BYTES, _wire_intent


class GovernedAccountStateTests(unittest.TestCase):
    def setUp(self):
        self.records = {
            f"owner-{i:03}": {
                "balance": i + 1, "nonce": 0,
                "policy": {"keys": {"fixture": f"public-{i}"}},
            } for i in range(128)
        }
        self.accounts = native_accounts.Accounts.from_records(self.records)

    def test_copy_on_write_matches_a_fresh_canonical_tree(self):
        prior = self.accounts.commitment
        draft = self.accounts.draft()
        sender, receiver = "owner-000", "owner-127"
        draft[sender]["balance"] -= 1
        draft[receiver]["balance"] += 1
        draft[sender]["policy"]["keys"]["fixture"] = "replacement"
        draft[receiver]["recovery"] = {"keys": {"fixture": "recovery"}}
        self.assertIsNone(draft.credential("public-0"))
        self.assertEqual(draft.credential("replacement"), (sender, False))
        self.assertEqual(draft.credential("recovery"), (receiver, True))
        after = draft.freeze()
        expected = {**self.records, sender: deepcopy(draft[sender]), receiver: deepcopy(draft[receiver])}
        clean = native_accounts.Accounts.from_records(dict(reversed(list(expected.items()))))
        self.assertEqual(after.commitment, clean.commitment)
        self.assertNotEqual(after.commitment, prior)
        self.assertEqual(after.supply, self.accounts.supply)
        self.assertEqual(self.accounts.credential("public-0"), (sender, False))
        self.assertIsNone(after.credential("public-0"))
        self.assertEqual(after.credential("recovery"), (receiver, True))
        draft[sender]["balance"] += 10
        row = after[sender]
        row["balance"] = 100
        self.assertEqual(after[sender]["balance"], 0)
        self.assertEqual(self.accounts[sender]["balance"], 1)

    def test_restore_requires_every_committed_node_and_the_exact_population(self):
        tree = self.accounts
        objects = dict(tree.objects())
        recovered = native_accounts.restore(tree.commitment, len(tree), objects.__getitem__)
        self.assertEqual(recovered.detached(), self.records)
        objects[tree.commitment]["children"].reverse()
        with self.assertRaisesRegex(ValueError, "authenticated commitment"):
            native_accounts.restore(tree.commitment, len(tree), objects.__getitem__)
        objects = dict(tree.objects())
        for count in (len(tree) - 1, len(tree) + 1):
            with self.assertRaisesRegex(ValueError, "population"):
                native_accounts.restore(tree.commitment, count, objects.__getitem__)

    def test_wallet_proof_handles_membership_and_absence_with_bounded_nodes(self):
        tree = self.accounts
        name = "owner-000"
        proof = tree.proof(name)
        self.assertEqual(native_accounts.verify_proof(tree.commitment, name, proof), self.records[name])
        self.assertIsNone(native_accounts.verify_proof(tree.commitment, "other", tree.proof("other")))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            native_accounts.verify_proof(tree.commitment, name, proof[:-1])
        with self.assertRaisesRegex(ValueError, "trailing"):
            native_accounts.verify_proof(tree.commitment, name, [*proof, proof[-1]])
        with self.assertRaises(ValueError):
            native_accounts.verify_proof(digest("unrelated", 1), name, proof)

    def test_flat_application_pages_and_governed_account_nodes_share_snapshot(self):
        state = {"accounts": self.accounts, "evolution_registry": {"active": {
            native_accounts.COMPONENT: {"implementation": native_accounts.IMPLEMENTATION,
                                        "reservation": {"accounts": 300}}}},
            "compute": {"contracts": {}, "jobs": {"job": {"escrow": 4}}, "grants": {}, "receipts": {}}}
        manifest = state_pages.index(state)
        objects = dict(state_pages.snapshot_objects(state, manifest))
        restored = state_pages.restore(manifest, objects.__getitem__)
        self.assertEqual(restored["accounts"].detached(), self.records)
        self.assertEqual(restored["compute"], state["compute"])
        self.assertEqual(state_pages.index(restored), manifest)

    def test_peer_accepts_the_signed_account_batch_budget(self):
        item = {"body": {"kind": "sponsor_accounts", "payload": {}},
                "signatures": {}, "proof": {"fixture": "a" * MAX_MIGRATION_BYTES}, "approvals": {}}
        with self.assertRaises(ValueError):
            _wire_intent(item, governed=True, standard=False)
        self.assertGreater(len(_wire_intent(item, governed=True, standard=True)), MAX_MIGRATION_BYTES)
