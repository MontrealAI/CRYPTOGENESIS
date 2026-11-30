from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import governance
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, LedgerError, PQ_ONLY_ALGORITHMS, make_genesis, make_policy
from cryptogenesis.membership_qualification import run_case
from cryptogenesis.wallet import new_keys


class MembershipRulesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = OpenSSLCrypto()
        cls.policies = {name: make_policy(new_keys(cls.backend).values())
                        for name in ("alice", "v1", "v2", "v3", "v4", "entrant")}
        cls.accounts = {"alice": {"balance": 83, "policy": cls.policies["alice"]}}
        cls.validators = {name: cls.policies[name] for name in ("v1", "v2", "v3", "v4")}

    def setUp(self):
        self.chain = Ledger(make_genesis(self.accounts, self.validators, validator_replacement=True), self.backend)
        self.payload = {"outgoing": "v1", "incoming": "new", "policy": self.policies["entrant"]}

    def test_prior_genesis_is_unchanged_and_cannot_enable_replacement(self):
        ordinary = make_genesis(self.accounts, self.validators, survivor_only_retirement=True)
        explicit_false = make_genesis(self.accounts, self.validators, survivor_only_retirement=True,
                                      validator_replacement=False)
        self.assertEqual(ordinary, explicit_false)
        old = Ledger(ordinary, self.backend)
        self.assertNotIn("retired_validators", old.state)
        self.assertNotEqual(old.chain_id, self.chain.chain_id)
        with self.assertRaisesRegex(LedgerError, "unavailable under this genesis"):
            governance.prepare_request(old, "replace_validator", self.payload)
        with self.assertRaisesRegex(LedgerError, "membership profile"):
            Ledger({**ordinary, "validator_membership": "unknown"}, self.backend)

    def test_replacement_preserves_exact_cryptographic_profile(self):
        for replacement in (dict(self.policies["entrant"], threshold=3),
                            dict(self.policies["entrant"], version=2),
                            make_policy({alg: self.policies["entrant"]["keys"][alg] for alg in PQ_ONLY_ALGORITHMS}),
                            self.policies["v1"], self.policies["v2"], self.policies["alice"]):
            with self.subTest(replacement=list(replacement["keys"])):
                with self.assertRaises(LedgerError):
                    governance.prepare_request(self.chain, "replace_validator", {**self.payload, "policy": replacement})
        # Changing one of three suite keys is insufficient for an independent entrant.
        reused = deepcopy(self.policies["entrant"])
        reused["keys"]["ed25519"] = self.policies["v1"]["keys"]["ed25519"]
        with self.assertRaisesRegex(LedgerError, "belongs to another validator"):
            governance.prepare_request(self.chain, "replace_validator", {**self.payload, "policy": reused})

    def test_membership_identities_stay_separate_from_all_other_roles(self):
        for incoming in ("governance", "alice", "v1", "v2"):
            with self.assertRaisesRegex(LedgerError, "fresh identity"):
                governance.prepare_request(self.chain, "replace_validator", {**self.payload, "incoming": incoming})
        validators = {("alice" if key == "v1" else key): value for key, value in self.validators.items()}
        with self.assertRaisesRegex(LedgerError, "disjoint"):
            Ledger(make_genesis(self.accounts, validators, validator_replacement=True), self.backend)

    def test_four_and_seven_seat_replacement_and_durable_replay(self):
        for size in (4, 7):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as directory:
                result = run_case(Path(directory) / "public", size)
                self.assertTrue(all(result["checks"].values()))
                self.assertEqual(result["height"], 3)
                self.assertEqual(len(result["next_block_signers"]), result["quorum"])
