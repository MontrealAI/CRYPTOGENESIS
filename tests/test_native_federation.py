"""Scope the native domain profile to one fixed TEST allocation."""

from copy import deepcopy
from unittest import TestCase

from cryptogenesis import ledger, native_federation as federation
from sovereign_compute import batch_campaign as jobs


class NativeFederationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = []
        for index in range(3):
            cls.crypto, _, _, genesis = jobs.material()
            genesis.update(validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                           native_asset={"symbol": "TEST", "decimals": 0})
            for name, record in genesis["accounts"].items():
                record["balance"] = 500 if index == 0 and name == "sponsor-0" else 0
            cls.raw.append(genesis)
        cls.registry, cls.bound = federation.partition(cls.raw)

    def test_only_registered_local_allocation_and_roster_can_boot(self):
        chains = [ledger.Ledger(genesis, self.crypto) for genesis in self.bound]
        self.assertEqual(federation.reconcile(chains, self.registry)["spendable"], 500)
        self.assertEqual(len({chain.chain_id for chain in chains}), 3)
        changed = deepcopy(self.bound[1])
        changed["accounts"]["sponsor-0"]["balance"] += 1
        with self.assertRaisesRegex(ledger.LedgerError, "differs from its registry leaf"):
            ledger.Ledger(changed, self.crypto)
        changed = deepcopy(self.bound[1])
        changed["test_federation"]["member"] = self.bound[2]["test_federation"]["member"]
        with self.assertRaisesRegex(ledger.LedgerError, "differs from its registry leaf"):
            ledger.Ledger(changed, self.crypto)
        with self.assertRaisesRegex(ledger.LedgerError, "lacks a pinned domain"):
            federation.reconcile(chains[:-1], self.registry)

    def test_legacy_ledger_and_fixed_roster_ignore_unadmitted_authority(self):
        from cryptogenesis.codec import digest

        old = ledger.Ledger(self.raw[0], self.crypto)
        self.assertEqual(old.chain_id, digest("genesis", self.raw[0]))
        with self.assertRaisesRegex(ledger.LedgerError, "require a TEST federation"):
            old.transaction("domain_reserve", "sponsor-0", {})
        live = ledger.Ledger(self.bound[0], self.crypto)
        with self.assertRaisesRegex(ledger.LedgerError, "fixed TEST federation"):
            live.transaction("rotate_validator", "governance", {})
        with self.assertRaisesRegex(ledger.LedgerError, "reused a validator key"):
            federation.partition([self.raw[0], self.raw[0]])
