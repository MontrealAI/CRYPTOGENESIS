"""Scope the native domain profile to one fixed TEST allocation."""

from copy import deepcopy
from unittest import TestCase

from cryptogenesis import ledger, native_federation as federation, sdk, wallet
from qualification.checkpoint_sync import _validate_state
from sovereign_compute import batch_campaign as jobs


class NativeFederationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = []
        cls.wallets = []
        for index in range(3):
            cls.crypto, _, keys, genesis = jobs.material()
            genesis.update(validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                           native_asset={"symbol": "TEST", "decimals": 0})
            for name, record in genesis["accounts"].items():
                record["balance"] = 500 if index == 0 and name == "sponsor-0" else 0
            cls.raw.append(genesis)
            cls.wallets.append(keys)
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

    def test_custody_readers_follow_certified_allocation_and_native_quorum_width(self):
        origin, destination, other = [ledger.Ledger(genesis, self.crypto) for genesis in self.bound]

        def certify(chain, slot, kind, payload):
            actor = "sponsor-0"
            keys = self.wallets[slot]
            intent = chain.transaction(kind, actor, payload)
            signed = ledger.envelope(intent, wallet.sign_message(self.crypto, keys[actor], ledger.tx_message(intent)))
            body = chain.prepare_block([signed])
            approval = chain.finality_message(body)
            votes = {name: wallet.sign_message(self.crypto, keys[name], approval) for name in chain.genesis["validators"]}
            self.assertEqual(len(votes), 4)
            with self.assertRaisesRegex(ledger.LedgerError, "exactly one validator quorum"):
                chain.commit({"body": body, "certificate": votes})
            block = {"body": body, "certificate": {name: votes[name] for name in list(votes)[:chain.quorum]}}
            chain.commit(block)
            return intent, federation.receipt(chain, block)

        reserve, proof = certify(origin, 0, "domain_reserve", federation.reservation_payload((
            {"to": 1, "recipient": "sponsor-0", "amount": 100},)))
        identity = federation.entitlement(reserve, 0)
        _, claim = certify(destination, 1, "domain_claim", {"entitlement": identity, "output": 0, "receipt": proof})
        certify(origin, 0, "domain_settle", {"entitlement": identity, "receipt": claim})
        for chain, expected in [(origin, "400"), (destination, "100")]:
            self.assertEqual(sdk.native_supply(chain)["total"], expected)
            _validate_state(ledger.Ledger(chain.genesis, self.crypto), chain.state, chain.height)
        self.assertEqual(federation.reconcile((origin, destination, other), self.registry)["spendable"], 500)

        forged = destination.state
        forged["accounts"]["sponsor-0"]["balance"] = 101
        forged[federation.FIELD]["circulating"] = 101
        with self.assertRaisesRegex(ledger.LedgerError, "circulation differs"):
            _validate_state(ledger.Ledger(destination.genesis, self.crypto), forged, destination.height)
