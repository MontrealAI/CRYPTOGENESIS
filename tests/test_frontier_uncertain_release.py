"""Independent offline export, pricing and historical-window checks."""
from copy import deepcopy
from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from cryptogenesis.codec import loads
from cryptogenesis.research_storage import sha256
from qualification.frontier_uncertain import app, diagnostics, experiment, release, replay, windows
from tests.test_frontier_uncertain_policy import example


class AuditTests(TestCase):
    def test_window_equality_and_one_hidden_minute(self):
        raw = ('date,time,watts\n' + ''.join(
            f'2026-01-01,{i//60:02}:{i%60:02},{2500 if i==0 else 0}\n' for i in range(1440))).encode()
        result = windows.inspect(raw)
        self.assertEqual(result['summary']['2026-01-01']['queries'], 3312)
        self.assertEqual(len(result['scenarios']), 24)
        for row in result['scenarios']:
            self.assertEqual(row['max']['false_clear'], 0)
            self.assertEqual(row['max']['false_refuse'], 0)
            self.assertEqual(row['mean']['false_clear'], int(row['cap_w']-row['added_w'] < 2500))
        with self.assertRaises(ValueError):
            windows.inspect(raw.replace(b'00:01,', b'00:00,'))

    def test_real_window_archive(self):
        report = windows.verify()
        self.assertTrue(report['passed'])
        self.assertEqual([v['mean']['false_clear'] for v in report['summary'].values()], [238, 345])
        self.assertEqual([sum(v['max'].values()) for v in report['summary'].values()], [0, 0])

    def test_recorded_scores_cannot_be_confused_with_engineering_pass(self):
        summary = experiment.read(experiment.FOLDER/'summary.json')
        self.assertIs(summary['gate'], False)
        for c in summary['cohorts'].values():
            self.assertEqual(c['best'], 'neighbor')
            self.assertFalse(c['checks']['higher_net'])
            self.assertFalse(c['checks']['clean'])
            self.assertTrue(all(p['delta'] < 0 for p in c['prices']))
            self.assertTrue(c['checks']['active_seconds'])
        audit = diagnostics.build()
        self.assertEqual(audit['reproduced_calls'], 840)
        for cohort in audit['cohorts'].values():
            self.assertTrue(all(t['delta'] < 0 for t in cohort['timing'].values()))

    def test_decision_replay_preserves_non_timing_fields(self):
        source = experiment.read(experiment.FOLDER/'week-01.json')
        second = deepcopy(source)
        second[0]['results'][0]['wall_ns'] += 55
        self.assertEqual(diagnostics.compare(source, second)['calls'], 70)
        second[0]['results'][0]['stop'] += 1
        with self.assertRaises(ValueError):
            diagnostics.compare(source, second)

    def test_comparison_only_and_no_financial_activation(self):
        old = {'registered':False, 'description':{}, 'commitment':'prior'}
        with patch.object(release, 'prior', return_value={
                'README.md':b'', 'INVENTORY.json':b'{}', 'OMEGA-ASSET.json':release.canonical(old)}), \
                patch.object(release.omega_assets, 'metadata_commitment', side_effect=['prior','held']), \
                patch.object(release, 'sources', return_value={}), patch.object(app, 'render', return_value=b'test'), \
                patch.object(release, 'receipts', return_value=False):
            files = release.assemble()
        receipt = loads(files.pop('OMEGA-ASSET.json'))
        self.assertFalse(receipt['registered'])
        self.assertEqual(receipt['gates']['productivity.superiority'], 'HOLD')
        self.assertFalse(receipt['gates']['operational_authority'])
        self.assertFalse(receipt['gates']['economic_capture'])
        self.assertFalse(receipt['description']['extensions']['frontier.simulation-passed'])
        self.assertEqual(loads(files.pop('INVENTORY.json')), {k:sha256(v) for k,v in files.items()})

    def test_untrusted_cache_rejected_before_open(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'changed.zip'
            p.write_bytes(b'unknown')
            with self.assertRaises(ValueError):
                release.prior(p)


@skipUnless(which('node'), 'local Node required to replay decisions')
class ExportTests(TestCase):
    def test_three_views_and_tamper_with_fresh_checksum(self):
        for method in ('guard','direct','neighbor'):
            raw = replay.export(example(count=3), method)
            self.assertEqual(replay.verify(raw)['decision'], method)
            doc = loads(raw)
            doc.pop('sha256')
            doc['plan']['jobs'][0]['start'] += 1
            doc['sha256'] = sha256(experiment.encode(doc))
            with self.assertRaises(ValueError):
                replay.verify(experiment.encode(doc) + b'\n')

    def test_conservative_fallback_and_empty_queue(self):
        q = example(count=0)
        self.assertEqual(replay.verify(replay.export(q, 'guard'))['accepted'], 0)
        with self.assertRaises(ValueError):
            replay.compute(q, 'unsupported')
