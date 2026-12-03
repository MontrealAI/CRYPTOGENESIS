import unittest

from cryptogenesis.codec import MAX_INT
from qualification.stellar_domain_model import Model
from qualification.stellar_unit_refinement import units


class BoundedSettlementTests(unittest.TestCase):
    def test_exclusive_funding_and_delayed_authorization(self):
        model = Model([2, 2, 1], 2, 11)
        state = model.initial
        for action in ("fund", "grant", "deliver_grant", "use"):
            state, _ = model.step(state, action, 0)
        self.assertEqual(model.step(state, "fund", 1), (state, "insufficient"))
        self.assertEqual(model.step(state, "pay", 0), (state, "no_matching_authorization"))
        self.assertEqual(model.step(state, "timeout", 0), (state, "timeout_refused"))
        state, _ = model.step(state, "recipient_stop")
        self.assertEqual(model.step(state, "recipient_stale"), (state, "stale_refused"))
        state, _ = model.step(state, "recipient_restore")
        self.assertEqual(model.step(state, "return", 0), (state, "opposite_decision_refused"))
        state, _ = model.step(state, "deliver_use", 0)
        state, _ = model.step(state, "pay", 0)
        self.assertEqual(model.step(state, "pay", 0), (state, "duplicate"))
        model.invariant(state)
        self.assertEqual((state.origin, state.beneficiary, state.collector), (5, 2, 4))

    def test_independent_reconstruction_detects_reallocation_even_if_total_fits(self):
        model = Model([2], 2, 7)
        state, _ = model.step(model.initial, "fund", 0)
        with self.assertRaisesRegex(ValueError, "per-identity"):
            model.invariant(state._replace(origin=0, beneficiary=1))
        with self.assertRaisesRegex(ValueError, "per-operation"):
            model.invariant(state._replace(origin=2, vaults=(3,)))


class ExactRepresentationTests(unittest.TestCase):
    def test_last_exact_input_and_first_overflow(self):
        for gap in range(1, 19):
            factor = 10**gap
            cutoff = MAX_INT // factor
            self.assertEqual(units(units(cutoff, 0, gap), gap, 0), cutoff)
            with self.assertRaisesRegex(ValueError, "range"):
                units(cutoff + 1, 0, gap)
            with self.assertRaisesRegex(ValueError, "exactly"):
                units(factor - 1, gap, 0)

    def test_invalid_width_type_or_scale(self):
        for arguments in [(True, 0, 1), (-1, 1, 0), (1.0, 0, 0), (0, True, 0), (0, 19, 0)]:
            with self.subTest(arguments=arguments), self.assertRaises(ValueError):
                units(*arguments)


class IndependentTraceAccountingTests(unittest.TestCase):
    def test_reconciliation_rejects_offsetting_owner_or_category_changes(self):
        from qualification.stellar_domain_conformance import accounting, compare_snapshot

        terms = [{"id": "unit", "sponsor": "s", "beneficiary": "b", "principal": 2, "fee": 2}]
        openings = {"s": 7, "b": 0, "c": 0}
        model = Model([2], 2, 7)
        state, _ = model.step(model.initial, "fund", 0)
        accounts, vaults, exclusive = accounting(model, state, terms, openings, "c")
        snapshot = {"native": {"accounts": accounts, "vaults": vaults, "supply": {"accounts": "7", "total": "7"}},
                    "exclusive": exclusive}
        compare_snapshot(snapshot, model, state, terms, openings, "c")
        snapshots = [
            {**snapshot, "native": {**snapshot["native"], "accounts": {**accounts, "s": 0, "b": 1}}},
            {**snapshot, "exclusive": {**exclusive, "unassigned": 0, "remote_available": 2}},
        ]
        for changed in snapshots:
            with self.assertRaisesRegex(ValueError, "custody"):
                compare_snapshot(changed, model, state, terms, openings, "c")
