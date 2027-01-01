"""Public checks requiring no private review or signing keys. Run directly with -IBS."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(HERE.parents[2]))
import payment_recovery as reader

PROFILE = 'constitutional-test'
ROOT = '1' * 96 + ':' + '2' * 96
TIP = '3' * 96 + ':' + '4' * 96
ID = 'e' * 64
PIN = dict(edition=reader.EDITION, profile=PROFILE, height=4, origin=ROOT, tip=TIP)


class Admission(unittest.TestCase):
    def load(self, source, sha=None):
        body = source if type(source) is bytes else json.dumps(source).encode()
        with TemporaryDirectory() as d:
            path = Path(d) / 'checkpoint.json'
            path.write_bytes(body)
            return reader.checkpoint(path, sha or reader.digest(body), PROFILE)

    def test_explicit_and_paired_pins(self):
        self.assertEqual(self.load(PIN), PIN)
        origins = {p: dict(PIN, wheel=reader.DERIVATIVE) for p in reader.PROFILES}
        raw = dict(edition=reader.EDITION, archive=reader.ARCHIVE, origins=origins)
        self.assertEqual(self.load(raw), PIN)
        origins[PROFILE]['wheel'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'WRONG_BUILD'):
            self.load(raw)

    def test_invalid_metadata(self):
        for obj in (dict(PIN, height=True), dict(PIN, height=0), dict(PIN, height=-1),
                    dict(PIN, tip=''), dict(PIN, origin='ab'), dict(PIN, edition='different'),
                    dict(PIN, profile='inert-comparison-test'), dict(PIN, permission=True),
                    b'{"height":4,"height":5}'):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                self.load(obj)
        with self.assertRaises(ValueError):
            self.load(PIN, 'f' * 64)

    def test_only_distinct_complete_identifiers(self):
        for ids in ([], [ID, ID], [ID[:63]], ['F' * 64], ['0' * 63 + 'x']):
            with self.subTest(ids=ids), self.assertRaisesRegex(ValueError, 'INVALID_TRANSACTION_ID'):
                reader.validate_request(PIN, ids, [])

    def test_conflicting_observations(self):
        prior = dict(PIN, height=2)
        self.assertEqual(reader.validate_request(PIN, [ID], [prior, prior]), {2: TIP, 4: TIP})
        for other in (dict(PIN, height=7), dict(PIN, tip=ROOT), dict(prior, origin=TIP),
                      dict(prior, profile='inert-comparison-test'), dict(prior, tip=ROOT)):
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, 'CHECKPOINT_CONFLICT'):
                reader.validate_request(PIN, [ID], [prior, other])

    def test_unrecognised_register(self):
        with TemporaryDirectory() as d:
            site = Path(d)
            (site / 'omega318').mkdir()
            (site / 'omega318' / 'review-binding.json').write_text('{"clauses":158}')
            with self.assertRaises(ValueError):
                reader.check_register(site)

    def test_wrong_wheel_confers_no_permission(self):
        with TemporaryDirectory() as d:
            path = Path(d) / 'private-marker'
            path.write_text('not a wheel')
            command = [sys.executable, '-IBS', str(HERE / 'payment_recovery.py'),
                       '--history', d, '--wheel', str(path), '--profile', PROFILE,
                       '--checkpoint', str(path), '--pin', 'a' * 64, '--id', ID]
            result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 3)
        data = json.loads(result.stdout)
        self.assertEqual(data['status'], 'HOLD')
        self.assertIs(data['permission'], False)
        self.assertNotIn('private-marker', result.stdout + result.stderr)
        self.assertNotIn('items', data)


if __name__ == '__main__':
    unittest.main()
