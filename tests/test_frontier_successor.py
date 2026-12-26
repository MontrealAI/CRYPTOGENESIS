"""Rejection cases for the matched priority, outage and batch comparison."""

from unittest import TestCase

from qualification.frontier_resilience import qualification as q


def case(value):
    result = {}
    for stage, routes in q.METHODS.items():
        result[stage] = {}
        for name in routes:
            pair = [value, 90] if name == 'candidate' else [100, 100]
            result[stage][name] = {'peak_bytes': 1, 'ns': [pair.copy() for _ in range(3 * len(routes))]}
    return result


class Thresholds(TestCase):
    def test_gate_requires_each_control_and_each_clock(self):
        for stage in q.METHODS:
            for control in list(q.METHODS[stage])[1:]:
                for clock in (0, 1):
                    rows = [case(90) for _ in range(18)]
                    self.assertTrue(q.summarize(rows)[stage]['pass'])
                    for pair in rows[7][stage][control]['ns']:
                        pair[clock] = 99
                    self.assertFalse(q.summarize(rows)[stage]['pass'])

    def test_no_discarded_measurements(self):
        for missing in ('task', 'control', 'clock', 'repeat', 'invalid'):
            rows = [case(85) for _ in range(18)]
            row = rows[0]['batch']
            if missing == 'task':
                rows.pop()
            elif missing == 'control':
                row.pop('original_shared')
            elif missing == 'clock':
                row['candidate']['ns'][7].pop()
            elif missing == 'repeat':
                row['dense_shared']['ns'].pop()
            else:
                row['candidate']['ns'][1][0] = True
            with self.assertRaises(ValueError):
                q.summarize(rows)
        self.assertEqual(q.twice_median([3, 4, 11, 9]), 13)
        self.assertEqual(q.twice_median([1, 2, 9]), 4)

    def test_repeated_holdout_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'repeated workload'):
            q.check_scope(q.lifecycle.FREEZE)


class Selection(TestCase):
    def test_both_passes_both_seeds_and_reproduction_required(self):
        from qualification.frontier_resilience import successor

        self.assertEqual(successor.verify()['local_test_routes'], ['batch', 'priority', 'single'])
        checks = [dict.fromkeys(q.METHODS, True) for _ in range(4)]
        with self.assertRaises(ValueError):
            successor.gate(checks[:3])
        for row in checks:
            row['batch'] = False
            self.assertEqual(successor.gate(checks), {'priority': True, 'single': True, 'batch': False})
            row['batch'] = True

    def test_damaged_measurement_refuses_local_use(self):
        from pathlib import Path
        from shutil import copytree
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from qualification.frontier_resilience import successor

        with TemporaryDirectory() as tmp:
            root = Path(tmp) / 'evidence'
            copytree(successor.EVIDENCE, root)
            name = root / 'repeat' / f'{q.seeds(successor.FREEZE)[1]}.json'
            name.write_bytes(name.read_bytes() + b' ')
            with patch.object(successor, 'EVIDENCE', root), self.assertRaises(ValueError):
                successor.verify()
