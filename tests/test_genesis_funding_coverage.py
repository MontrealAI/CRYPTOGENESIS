from copy import deepcopy
from unittest import TestCase

from cryptogenesis.codec import digest
from scripts.check_genesis_ownership import check_shared_funding


class GenesisFundingCoverageTests(TestCase):
    def setUp(self):
        def reference(name):
            return digest('disposable-funding-coverage-fixture', name)

        self.source = reference('source')
        self.sources = {self.source: {'currency': 'CAD', 'capacity_minor': 10,
                                     'available_from': '2026-12-10', 'available_through': '2026-12-15',
                                     'evidence': reference('liquidity-evidence')}}
        self.positions = [
            {'payer': reference(payer), 'currency': 'CAD', 'due_on': due_on, 'due_minor': amount,
             'authorized_minor': amount, 'evidence': reference(payer + '-assessment'),
             'draws': {self.source: amount}}
            for payer, due_on, amount in [('first', '2026-12-10', 6), ('second', '2026-12-15', 4)]
        ]

    def test_shared_source_is_charged_once_across_payers_and_dates(self):
        check_shared_funding(self.positions, self.sources)
        self.positions[1].update(due_minor=5, authorized_minor=5, draws={self.source: 5})
        for positions in (self.positions, self.positions[::-1]):
            with self.assertRaisesRegex(ValueError, 'combined funding draws exceed'):
                check_shared_funding(positions, self.sources)

    def test_source_must_be_available_on_due_date_and_in_same_currency(self):
        for due in ('2026-12-09', '2026-12-16'):
            with self.subTest(due=due), self.assertRaisesRegex(ValueError, 'unavailable on'):
                check_shared_funding([self.positions[0] | {'due_on': due}], self.sources)
        with self.assertRaisesRegex(ValueError, 'valid calendar date'):
            check_shared_funding([self.positions[0] | {'due_on': '2026-02-30'}], self.sources)
        with self.assertRaisesRegex(ValueError, 'currency differs'):
            check_shared_funding([self.positions[0] | {'currency': 'USD'}], self.sources)

    def test_each_obligation_reconciles_to_authorized_draws(self):
        for mutation, reason in [({'draws': {self.source: 5}}, 'must equal'),
                                 ({'draws': {self.source: 7}}, 'must equal'),
                                 ({'draws': {'missing': 6}}, 'unknown source'),
                                 ({'draws': {self.source: True}}, 'invalid funding draw'),
                                 ({'authorized_minor': 5}, 'within authorized funding')]:
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                check_shared_funding([self.positions[0] | mutation], self.sources)
        with self.assertRaisesRegex(ValueError, 'combine obligations'):
            check_shared_funding([self.positions[0]] * 2, self.sources)

    def test_independent_sources_can_share_a_payment(self):
        sources = deepcopy(self.sources)
        second_source = digest('disposable-funding-coverage-fixture', 'independent-source')
        sources[self.source]['capacity_minor'] = 8
        sources[second_source] = sources[self.source] | {'capacity_minor': 2}
        self.positions[1]['draws'] = {self.source: 2, second_source: 2}
        with self.assertRaisesRegex(ValueError, 'distinct evidence entries'):
            check_shared_funding(self.positions, sources)
        sources[second_source]['evidence'] = digest('disposable-funding-coverage-fixture', 'second-source-evidence')
        check_shared_funding(self.positions, sources)
