from pathlib import Path
import tempfile
import unittest

from cryptogenesis import governance, operations
from cryptogenesis.archive import write_archive
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, LedgerError, make_genesis, make_policy
from cryptogenesis.wallet import new_keys, save_wallet


class DetachedGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        crypto = OpenSSLCrypto()
        cls.roles = tuple(f"validator-{number}" for number in range(1, 5))
        cls.keys = {role: new_keys(crypto) for role in cls.roles}
        cls.replacement = new_keys(crypto)
        cls.genesis = make_genesis({"alice": {"balance": 10, "policy": make_policy(new_keys(crypto).values())}},
                                   {role: make_policy(keys.values()) for role, keys in cls.keys.items()},
                                   research_reserve=True)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        incumbent = Ledger(self.genesis)
        archive = self.root / "ledger.jsonl"
        write_archive(archive, self.genesis, [])
        self.ledger = governance.load_pinned_history(archive, incumbent.chain_id, incumbent.tip)
        self.wallets = {}
        for role, keys in self.keys.items():
            self.wallets[role] = self.root / role / "private.json"
            save_wallet(self.wallets[role], keys)

    def approve(self, request, request_id, role, algorithm):
        return governance.sign_request(self.ledger, request, request_id, self.wallets[role], role, algorithm)

    def test_detached_retirement_requires_independent_roles_and_surviving_families(self):
        request = governance.prepare_request(self.ledger, "retire_family", {"family": "elliptic-curve"})
        inspected = governance.inspect_request(self.ledger, request)
        request_id = inspected["request_id"]
        self.assertEqual(inspected["excluded_families"], ["elliptic-curve"])
        self.assertEqual(inspected["quorum"], 3)

        with self.assertRaisesRegex(ValueError, "surviving"):
            self.approve(request, request_id, self.roles[0], "ed25519")
        with self.assertRaisesRegex(ValueError, "local key"):
            governance.sign_request(self.ledger, request, request_id, self.wallets[self.roles[0]],
                                    self.roles[1], "ml-dsa-65")
        with self.assertRaisesRegex(ValueError, "pinned history"):
            changed = {**request, "anchor": {**request["anchor"], "height": 1}}
            self.approve(changed, request_id, self.roles[0], "ml-dsa-65")

        fragments = [self.approve(request, request_id, role, algorithm)
                     for role in self.roles[:3] for algorithm in ("ml-dsa-65", "slh-dsa-sha2-128f")]
        with self.assertRaisesRegex(LedgerError, "3 distinct"):
            governance.combine_fragments(self.ledger, request, request_id, fragments[:4])
        with self.assertRaisesRegex(LedgerError, "insufficient distinct"):
            governance.combine_fragments(self.ledger, request, request_id, fragments[1:])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            governance.combine_fragments(self.ledger, request, request_id, [*fragments, fragments[0]])
        transaction = governance.combine_fragments(self.ledger, request, request_id, fragments)
        self.assertEqual(set(transaction["approvals"]), set(self.roles[:3]))
        self.assertTrue(all(set(bundle) == {"ml-dsa-65", "slh-dsa-sha2-128f"}
                            for bundle in transaction["approvals"].values()))
        self.assertEqual(self.ledger.height, 0)

    def test_rotation_fragments_bind_all_replacement_keys_to_the_target_role(self):
        validator = self.roles[-1]
        request = governance.prepare_request(self.ledger, "rotate_validator", {
            "validator": validator, "policy": make_policy(self.replacement.values(), version=2),
        })
        request_id = governance.inspect_request(self.ledger, request)["request_id"]
        new_wallet = self.root / validator / "replacement.json"
        save_wallet(new_wallet, self.replacement)
        approvals = [self.approve(request, request_id, role, algorithm)
                     for role in self.roles[:3] for algorithm in ("ed25519", "ml-dsa-65")]
        proof = [governance.sign_request(self.ledger, request, request_id, new_wallet,
                                         validator, algorithm, purpose="proof") for algorithm in self.replacement]
        with self.assertRaisesRegex(LedgerError, "every new key"):
            governance.combine_fragments(self.ledger, request, request_id, [*approvals, *proof[1:]])
        with self.assertRaisesRegex(ValueError, "purpose"):
            governance.sign_request(self.ledger, request, request_id, new_wallet,
                                    self.roles[0], "ed25519", purpose="proof")
        transaction = governance.combine_fragments(self.ledger, request, request_id, [*approvals, *proof])
        self.assertEqual(set(transaction["proof"]), set(self.replacement))

    def test_local_wallet_uses_available_threshold(self):
        identity = self.roles[0]
        keys = {name: self.keys[identity][name] for name in ("ml-dsa-65", "slh-dsa-sha2-128f")}
        save_wallet(operations._wallet_path(self.root, identity), keys)
        policy = make_policy(self.keys[identity].values())
        self.assertEqual(set(operations._keys_for_policy(self.root, identity, policy, self.ledger.crypto)), set(keys))
        with self.assertRaisesRegex(ValueError, "no durable wallet"):
            operations._keys_for_policy(self.root, identity, policy, self.ledger.crypto, retired=("lattice",))
