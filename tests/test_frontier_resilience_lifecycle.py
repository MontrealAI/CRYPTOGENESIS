"""Exercise scope, retained data, failed comparisons and the published receipts."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import retain, retained, sha256
from qualification.frontier_resilience import audit, batch, lifecycle, planner, study, transfer


class LifecycleTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.request = loads((lifecycle.HERE / 'example.json').read_bytes())

    def test_example_and_shared_batch(self):
        result = planner.plan(self.request)
        day = result['days']['20/11/2010']
        self.assertEqual((day['count_first_points'], day['priority_points'], day['maintenance_points']),
                         (13, 16, 16))
        self.assertEqual(day['declined'], ['preview', 'archive'])
        rows = planner.compare(self.request)['recommendations']
        self.assertEqual([record['minutes'] for record in rows], list(batch.LENGTHS))
        self.assertEqual(rows[-1]['schedules']['20/11/2010'], day['maintenance_plan'])
        self.assertEqual(rows[-1]['start'], result['start'])

    def test_strict_boundary_and_disagreement(self):
        for key, value in [('minutes', False), ('authority', True), ('scenarios', []),
                           ('scenarios', self.request['scenarios'] * 2)]:
            for call in (planner.plan, planner.compare):
                with self.assertRaises(ValueError):
                    call(self.request | {key: value})
        with patch.object(study.alternatives, 'assisted', return_value=(0, ())):
            with self.assertRaises(ValueError):
                planner.plan(self.request)
        with patch.object(lifecycle, 'PROTOCOL', '0' * 64):
            with self.assertRaises(ValueError):
                lifecycle.discovery()
        with self.assertRaises(ValueError):
            lifecycle.exact({'score': True}, {'score': 1})

    def test_substitution_does_not_authorize_reuse(self):
        root = self.root
        evidence = {'study': lifecycle.discovery(), 'seed': 2, 'cases': []}
        plans = {'plans': []}
        g1 = lifecycle.exercise(root, 'priority', evidence, lambda: plans)
        saved = retained(root, g1)
        for key in ['external_authority', 'native_registration', 'economic_capture']:
            self.assertIs(saved['gates'][key], False)
        forged = deepcopy(retained(root, saved['candidate']))
        forged['description']['rights'] = forged['description']['implementation']
        forged['commitment'] = lifecycle.omega_assets.metadata_commitment(forged['description'])
        with self.assertRaises(ValueError):
            lifecycle.review(root, 'priority', retain(root, forged), evidence)
        other = retain(root, saved | {'output': retain(root, {'plans': [1]})})
        with self.assertRaises(ValueError):
            lifecycle.exercise(root, 'maintenance', evidence | {'priority_receipt': other},
                               lambda: self.fail('used substituted output'), other, plans)
        (root / (saved['output'] + '.json')).write_bytes(b'{}')
        with self.assertRaises(ValueError):
            lifecycle.exercise(root, 'maintenance', evidence | {'priority_receipt': g1},
                               lambda: self.fail('used corrupted output'), g1, plans)

    def test_exact_published_integrity_and_decisions(self):
        receipt = audit.published()
        self.assertEqual(receipt['study'], {'g1': True, 'g2': False})
        self.assertEqual(receipt['transfer'], {'speed_pass': True, 'repeat_pass': False,
                                               'preferred_batch': 'parent'})
        self.assertEqual(transfer.parent(), sha256(canonical(audit.load(audit.ROOT / 'manifest.json'))))
        wrong = audit.load(audit.ROOT / 'manifest.json')
        wrong['gates']['external_authority'] = True
        (self.root / 'manifest.json').write_bytes(canonical(wrong))
        with self.assertRaises(ValueError):
            audit.match(self.root, 'study')

    def test_batch_rejects_partial_and_regressed_results(self):
        with self.assertRaises(ValueError):
            batch.check((), (), 'partial')
        case = {name: {'ns': [[100, 100]] * 8, 'peak_bytes': 1} for name in batch.METHODS}
        self.assertFalse(batch.summary([case] * 18)['speed_pass'])
        case['shared']['ns'] = [[90, 90]] * 8
        self.assertTrue(batch.summary([case] * 18)['speed_pass'])
        with self.assertRaises(ValueError):
            batch.summary([case] * 17)
