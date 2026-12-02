from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from cryptogenesis import multihost
from cryptogenesis.codec import digest
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, LedgerError, PQ_ONLY_ALGORITHMS, PQ_ONLY_LAUNCH_PROFILE, make_genesis, make_policy
from cryptogenesis.wallet import new_keys, read_json
from qualification.pq_only_gate import run


class PQOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        cls.policies = {
            role: make_policy(new_keys(cls.crypto, PQ_ONLY_ALGORITHMS).values())
            for role in ("alice", "validator-1", "validator-2", "validator-3", "validator-4")
        }
        cls.accounts = {"alice": {"balance": 17, "policy": cls.policies["alice"]}}
        cls.validators = {role: policy for role, policy in cls.policies.items() if role != "alice"}

    def test_genesis_flags_and_wire_defaults_remain_distinct(self):
        legacy = make_genesis(self.accounts, self.validators)
        self.assertEqual(set(legacy), {"protocol", "name", "accounts", "validators"})
        old = Ledger(legacy, crypto=self.crypto)
        self.assertEqual(old.chain_id, digest("genesis", legacy))
        self.assertEqual(old.state["retired_families"], [])
        pq = make_genesis(self.accounts, self.validators, pq_only=True)
        self.assertEqual(pq["launch_profile"], PQ_ONLY_LAUNCH_PROFILE)
        active = Ledger(pq, crypto=self.crypto)
        self.assertNotEqual(old.chain_id, active.chain_id)
        self.assertEqual(active.state["retired_families"], ["elliptic-curve"])
        self.assertEqual(active.active_algorithms, PQ_ONLY_ALGORITHMS)
        for unsupported in (None, "unbound-pq", {}):
            invalid = {**pq, "launch_profile": unsupported}
            with self.assertRaisesRegex(LedgerError, "invalid PQ-only"):
                Ledger(invalid, crypto=self.crypto)
        with self.assertRaisesRegex(LedgerError, "classical research reserve"):
            make_genesis(self.accounts, self.validators, pq_only=True, research_reserve=True)

    def test_native_asset_metadata_is_strict_and_genesis_only(self):
        legacy = Ledger(make_genesis(self.accounts, self.validators), crypto=self.crypto)
        genesis = make_genesis(self.accounts, self.validators, native_asset={"symbol": "CGTEST7", "decimals": 18})
        ledger = Ledger(genesis, crypto=self.crypto)
        self.assertNotEqual(legacy.chain_id, ledger.chain_id)
        self.assertEqual(legacy.state, ledger.state)
        self.assertEqual(ledger.genesis["native_asset"], {"symbol": "CGTEST7", "decimals": 18})
        for asset in (
            {}, {"symbol": "cg", "decimals": 2}, {"symbol": "7CG", "decimals": 2},
            {"symbol": "ABCDEFGHIJKLM", "decimals": 2}, {"symbol": "CG", "decimals": True},
            {"symbol": "CG", "decimals": 19}, {"symbol": "CG", "decimals": -1},
            {"symbol": "CG", "decimals": 2, "supply": 123}, None,
        ):
            with self.subTest(asset=asset):
                with self.assertRaisesRegex(LedgerError, "native asset"):
                    Ledger({**genesis, "native_asset": asset}, crypto=self.crypto)

    def test_classical_key_cannot_be_inserted_at_pq_genesis(self):
        hybrid = deepcopy(self.accounts)
        ed_public = self.crypto.generate("ed25519").public_key
        hybrid["alice"]["policy"]["keys"][PQ_ONLY_ALGORITHMS[1]] = ed_public
        with self.assertRaisesRegex(LedgerError, "invalid or mislabeled"):
            Ledger(make_genesis(hybrid, self.validators, pq_only=True), crypto=self.crypto)
        hybrid["alice"]["policy"]["keys"].pop(PQ_ONLY_ALGORITHMS[1])
        hybrid["alice"]["policy"]["keys"]["ed25519"] = ed_public
        with self.assertRaisesRegex(LedgerError, "not admitted"):
            Ledger(make_genesis(hybrid, self.validators, pq_only=True), crypto=self.crypto)

    def test_multihost_prepare_assemble_and_pinned_install(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registrations = []
            for offset, role in enumerate(self.validators):
                registration = multihost.prepare_validator(root / role, role, 8900 + offset, pq_only=True)
                self.assertEqual(set(registration["signatures"]), set(PQ_ONLY_ALGORITHMS))
                registrations.append(root / role / "registration.json")
            ceremony = multihost.assemble(root / "coordinator", registrations, pq_only=True)
            genesis = root / "coordinator" / "genesis.json"
            chain = Ledger(read_json(genesis), crypto=self.crypto)
            self.assertEqual(chain.active_algorithms, PQ_ONLY_ALGORITHMS)
            for role in self.validators:
                initialized = multihost.install(root / role, genesis, ceremony["chain_id"])
                self.assertEqual(initialized["validator"], role)
                self.assertFalse((root / "coordinator" / "wallets" / (role + ".wallet.json")).exists())

    def test_four_live_validators_enforce_immutable_floor_and_replay(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = run(Path(temporary) / "net")
            self.assertEqual(report["processes"], 4)
            self.assertEqual(report["quorum"], 3)
            self.assertEqual(report["height"], 7)
            self.assertTrue(all(check["passed"] for check in report["checks"]))
            self.assertFalse(report["production_qualified"])
