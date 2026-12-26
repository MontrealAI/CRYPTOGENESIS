"""Check offline desk replay, including an altered but correctly rehashed export."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from qualification.frontier_resilience.desk import controls, replay


def export(request):
    rows = ''.join(f'2024-02-29,{i // 60:02}:{i % 60:02},{"" if i == 12 else 5}\n' for i in range(1440))
    text = 'date,time,watts\n' + rows
    return {'schema': 'sovereign.frontier.desk.v1', 'csv': text, 'request': request,
            'result': controls.solve(text.encode('ascii'), request, 'packed')}


def checksummed_record(document):
    raw = json.dumps(document, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')
    return document | {'sha256': sha256(raw).hexdigest()}


class DeskReplayTests(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'export.json'
        job = dict(id='delivery', ready=119, deadline=122, duration=3, load_watts=45)
        self.request = dict(date='2024-02-29', window=dict(ready=100, deadline=140),
                            proposed_start=119, minutes=3, reserve_watts=50, points=[100],
                            queue=dict(import_limit_watts=100, jobs=[job]))

    def save(self, record):
        self.path.write_text(json.dumps(record, indent=2), encoding='utf-8')

    def test_cli_summary_and_unchanged_input(self):
        record = checksummed_record(export(self.request))
        self.save(record)
        original = self.path.read_bytes()
        with patch.object(sys, 'argv', ['replay', str(self.path)]), redirect_stdout(StringIO()) as out:
            replay.main()
        report = json.loads(out.getvalue())
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['sha256'], record['sha256'])
        self.assertEqual((report['start'], report['end'], report['allowed_starts']), (116, 119, 38))
        self.assertEqual((report['jobs_requested'], report['jobs_admitted'], report['unknown_minutes']), (1, 1, 1))
        self.assertEqual((report['priority_points'], report['job_peak_watts']), (100, 50))
        self.assertNotIn('delivery', out.getvalue())
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_no_admitted_work_has_no_peak(self):
        self.save(checksummed_record(export(self.request | {'reserve_watts': 51})))
        report = replay.replay(self.path)
        self.assertEqual((report['jobs_admitted'], report['priority_points']), (0, 0))
        self.assertIsNone(report['job_peak_watts'])

    def test_self_checksum_is_insufficient(self):
        doc = export(self.request)
        self.save(checksummed_record(doc) | {'sha256': '0' * 64})
        with self.assertRaisesRegex(ValueError, 'checksum'):
            replay.replay(self.path)
        doc['result']['recommended']['score'] = 99
        self.save(checksummed_record(doc))
        with self.assertRaisesRegex(ValueError, 'sparse replay'):
            replay.replay(self.path)

    def test_raw_verification_is_required(self):
        self.save(checksummed_record(export(self.request)))
        with patch.object(controls, 'verify', side_effect=ValueError('raw refusal')):
            with self.assertRaisesRegex(ValueError, 'raw refusal'):
                replay.replay(self.path)

    def test_bounds_format_and_duplicates(self):
        doc = export(self.request)
        doc['csv'] = doc['csv'].replace('\n', '\r\n')
        self.save(checksummed_record(doc))
        with self.assertRaisesRegex(ValueError, 'normalized'):
            replay.replay(self.path)
        for raw in (b'{"x":1,"x":2}', b'{}', b'\xff', b' ' * (replay.LIMIT + 1)):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                replay.replay(self.path)
