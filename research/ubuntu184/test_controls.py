"""Offline readback regressions with no network or signing inputs."""
import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

import controls


class HistoricalControls(unittest.TestCase):
    @staticmethod
    def load(name):
        return json.loads((controls.HERE / 'historical' / (name + '.json')).read_bytes())

    def test_reproducible(self):
        result = controls.verify()
        self.assertEqual(result, json.loads((controls.HERE / 'controls.json').read_bytes()))
        self.assertEqual(result['native100']['first']['assigned'], 1578)
        self.assertEqual(result['native100']['repeat']['certificate_identities'], 98)

    def test_changed_evidence(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'first-100.json'
            path.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'changed evidence'):
                controls.pinned(path, controls.FINGERPRINTS['first'])

    def test_included_is_not_performed(self):
        row = self.load('first-100')
        row['duty_window']['performed'] = row['duty_window']['certificate_included']
        with self.assertRaisesRegex(ValueError, 'full roster'):
            controls.trial(row, self.load('github')['source_pins'][1])

    def test_omitted_epoch(self):
        row = self.load('repeat-100')
        del row['duty_audit']['verified_elections'][59]
        with self.assertRaisesRegex(ValueError, 'selection sequence'):
            controls.trial(row, self.load('github')['source_pins'][1])

    def test_reused_input(self):
        pairs = self.load('matched')
        pairs['pairs'][1] = pairs['pairs'][0]
        with self.assertRaisesRegex(ValueError, 'pair identity'):
            controls.w1(self.load('measurements'), pairs)

    def test_cpu_mismatch(self):
        measurements = self.load('measurements')
        measurements['candidate']['per_window'][2]['cpu_s'] += 1
        with self.assertRaisesRegex(ValueError, 'resource disagreement'):
            controls.w1(measurements, self.load('matched'))

    def test_refund_not_paid(self):
        measurements = self.load('measurements')
        measurements['ethereum']['resources']['paid_count'] += 4
        with self.assertRaisesRegex(ValueError, 'refund'):
            controls.w1(measurements, self.load('matched'))


if __name__ == '__main__':
    unittest.main()
