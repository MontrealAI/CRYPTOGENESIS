"""Check the public measurement boundary, scheduler and retrieved evidence."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification import frontier_capture_productive as study


class FrontierCaptureProductiveTests(unittest.TestCase):
    def test_prospective_study_binds_disjoint_dates_and_all_reward_classes(self):
        plan = study.prospective()
        self.assertEqual(set(plan['criteria']), {'FC-D', 'FC-I', 'FC-C', 'FC-S'})
        self.assertEqual(len(set(plan['criteria'].values())), 4)
        self.assertFalse(set(plan['policy']['development_dates']).intersection(plan['policy']['transfer_dates']))
        self.assertFalse(set(plan['policy']['development_durations_minutes']).intersection(plan['policy']['transfer_durations_minutes']))

    def test_scheduler_keeps_exact_power_equality_and_never_crosses_unknown_minutes(self):
        samples = [1000] * 12 + [2000] * (study.MINUTES - 12)
        samples[4] = None
        samples[-1] = 1000
        self.assertEqual(study.schedule(samples, 3, 300, 1300), [0, 5, 8])
        self.assertEqual(study.schedule(samples, 1, 300, 1300), [0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 1439])
        self.assertEqual(study.schedule(samples, 3, 301, 1300), [])
        for invalid in (0, 1441, True, 1.5):
            with self.assertRaisesRegex(ValueError, 'invalid bounded duration'):
                study.schedule(samples, invalid, 300, 1300)

    @unittest.skipUnless(os.environ.get('SOV_FRONTIER_SOURCE'), 'set the separately pinned public HARNESS')
    def test_full_real_cohort_replays_both_lab_lanes_and_refuses_substitution(self):
        harness = Path(os.environ['SOV_FRONTIER_SOURCE'])
        with TemporaryDirectory() as root:
            output = Path(root) / 'evidence'
            result = study.run(output, harness)
            self.assertEqual((result['development_cases'], result['transfer_cases']), (27, 108))
            self.assertTrue(all(result['claims'][stage]['accepted'] for stage in ('FC-D', 'FC-I', 'FC-C')))
            self.assertEqual(study.verify(output, harness), result)
            with self.assertRaises(FileExistsError):
                study.run(output, harness)
            (output / 'transfer-index.json').write_bytes(b'{}\n')
            with self.assertRaisesRegex(ValueError, 'independently reconstructed study'):
                study.verify(output, harness)


if __name__ == '__main__':
    unittest.main()
