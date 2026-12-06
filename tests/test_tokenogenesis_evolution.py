from copy import deepcopy
from unittest import TestCase

from cryptogenesis import evolution_registry as registry, ledger, validator_compensation as compensation
from qualification.tokenogenesis.evolution_native import COLLECTOR, RC12, fixture
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute.native_jobs import _commission


class CompensationEvolutionTests(TestCase):
    @classmethod
    def setUpClass(cls):
        demo, _, cls.next = fixture(RC12)
        cls.chain = demo.ledger

    def test_commitments_are_bound_to_one_prospective_edge(self):
        old = registry.active(self.chain.state, compensation.COMPONENT)
        registry._edge(compensation.COMPONENT, old, self.next)
        for before, after in ((self.next, old), (old, {**self.next, "specification": old["specification"]})):
            with self.assertRaisesRegex(ledger.LedgerError, "compiled compensation rules"):
                registry._edge(compensation.COMPONENT, before, after)

    def test_enrollment_and_fee_calculation_preserve_old_profiles(self):
        genesis = self.chain.genesis
        old = deepcopy(genesis)
        for key in ("active", "reviewers"):
            del old[registry.FIELD][key][compensation.COMPONENT]
        legacy = StandardNativeLedger(old, self.chain.crypto)
        legacy_state, research_state = legacy.state, self.chain.state
        for fee in (1, 3, 100, 10_001):
            self.assertEqual(legacy.split_fee(legacy_state, fee), self.chain.split_fee(research_state, fee))
            self.assertEqual(legacy_state["fee_fraction"], research_state["fee_fraction"])
            self.assertEqual(legacy_state["reward_cursor"], research_state["reward_cursor"])
        research_state[registry.FIELD]["active"][compensation.COMPONENT] = self.next
        self.assertEqual(self.chain.split_fee(research_state, 123), {COLLECTOR: 123})
        self.assertEqual(legacy_state["reward_cursor"], research_state["reward_cursor"])
        genesis["native_asset"]["symbol"] = "SOV"
        with self.assertRaisesRegex(ledger.LedgerError, "valueless TEST fees"):
            StandardNativeLedger(genesis, self.chain.crypto)

    def test_prefixed_commission_cannot_enter_via_a_different_native_path(self):
        state = self.chain.state
        identity = compensation.JOB_PREFIX + "alternate-native-entry"
        with self.assertRaisesRegex(ledger.LedgerError, "certified successor"):
            _commission(state, "service-payer", identity, {"job": identity}, 1, capital=True)
