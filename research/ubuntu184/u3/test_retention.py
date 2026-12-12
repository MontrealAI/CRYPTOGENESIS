"""Offline controls. Full authenticated archive controls run in retention.py."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import retention as r


class TestRetention(unittest.TestCase):
    def setUp(self):
        seats = [f'seat-{i}' for i in range(9)]
        first, second = seats[:4], seats[4:]
        self.plan = dict(operators=9, epochs=4, handoff=5, start=9, end=12,
                         terminal=15, scheduled=18)
        rows = [dict(epoch=i, height=h, incoming=new, outgoing=old) for i, h, new, old in
                [(1, 2, second, first), (2, 5, first, second), (3, 10, second, first),
                 (4, 12, seats[:5], second)]]
        self.draw = dict(eligible=seats, rotations=rows, missing=[], last_epoch=4,
                         disjoint_required=True, disjoint=True)
        self.sizes = [[h, 1, 10 if h <= 2 or 6 <= h <= 10 else 13, 100] for h in range(1, 13)]

    def check(self):
        return r.schedule(self.draw, self.sizes, self.plan)

    def test_parent_committee_applies_even_at_handoff(self):
        self.assertEqual(self.check(), [2, 2])
        self.sizes[4][2] = 10
        with self.assertRaisesRegex(ValueError, 'parent quorum'):
            self.check()

    def test_missing_duty(self):
        self.plan['scheduled'] = 17
        with self.assertRaisesRegex(ValueError, 'duty count'):
            self.check()

    def test_handoff_overlap(self):
        self.draw['rotations'][1]['incoming'] = self.draw['eligible'][1:5]
        with self.assertRaisesRegex(ValueError, 'handoff overlap'):
            self.check()

    def test_unassigned_eligible_role(self):
        self.draw['rotations'][2]['incoming'] = self.draw['eligible'][:5]
        with self.assertRaisesRegex(ValueError, 'coverage rule'):
            self.check()

    def test_even_same_count_roster_swap_is_rejected(self):
        self.draw['eligible'][-1] = 'substitute'
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.check()

    def test_truncated_terminal(self):
        self.plan['terminal'] -= 1
        with self.assertRaisesRegex(ValueError, 'coverage'):
            self.check()

    def test_substituted_archive(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            r.pinned_archive(BytesIO(b'substitute'), r.FORECAST)

    def test_changed_cap(self):
        with TemporaryDirectory() as folder:
            altered = Path(folder) / 'limits'
            altered.write_text(json.dumps(dict(public_proof_reservation_bytes=r.CAP + 1)))
            with self.assertRaisesRegex(ValueError, 'limit substitution'):
                r.stage250(None, None, None, altered, None, None, None, None, None)

    def test_registered_report_does_not_promote(self):
        evidence = json.loads(Path(__file__).with_name('retention.json').read_bytes())
        report = evidence['registered_250']
        self.assertEqual((report['budget_bytes'], report['retention'], report['dispatch']),
                         (335544320, 'HOLD', False))
        self.assertEqual(report['signature_pair_bytes'],
                         (report['intent_pairs'] + report['minimum_consensus_pairs']) * r.PAIR)
        for i, breach in [(1, 808), (2, 792)]:
            projection = report['by_transaction_copies'][str(i)]
            total = report['signature_pair_bytes'] + i * report['transaction_bytes_once']
            self.assertEqual(total - r.CAP, projection['excess_bytes'])
            self.assertEqual(breach, projection['first_projected_excess_height'])
        self.assertEqual(evidence['control']['live_credit'], 0)
