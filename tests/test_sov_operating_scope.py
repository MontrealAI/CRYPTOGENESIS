"""Ensure the scope inventory reports evidence without supplying an authorization."""

import json
import unittest

from scripts import check_sov_operating_scope as scope


class SOVOperatingScopeTests(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((scope.ROOT / 'docs/sov-operating-scope.json').read_bytes())
        self.state = json.loads((scope.ROOT / 'docs/public-state.json').read_bytes())

    def test_register_is_bound_to_the_published_software(self):
        scope.validate(scope.ROOT, self.record, self.state)
        self.state['founding_software']['source'] = 'f' * 40
        with self.assertRaisesRegex(ValueError, 'reviewed for the referenced founding software'):
            scope.validate(scope.ROOT, self.record, self.state)

    def test_register_cannot_assert_an_opinion_or_public_admission(self):
        self.record['independent_legal_opinion'] = 'approved'
        with self.assertRaisesRegex(ValueError, 'separately authenticated legal determination'):
            scope.validate(scope.ROOT, self.record, self.state)
        self.record['independent_legal_opinion'] = 'pending'
        self.record['capabilities'][0]['scope'] = 'public-production'
        with self.assertRaisesRegex(ValueError, 'unsupported scope'):
            scope.validate(scope.ROOT, self.record, self.state)

    def test_changes_identify_affected_capabilities_and_public_claims(self):
        rule = 'cryptogenesis/reserve_mandates.py'
        result = scope.affected(self.record, [rule, 'README.fr.md', 'untracked.txt'])
        self.assertEqual(result, {'capabilities': {'reserves': [rule], 'community-recognition': [rule]},
                                  'public_claims': ['README.fr.md']})
