"""Hand-calculated TEST shifts independent of the planner and held-out rows."""

import unittest

from qualification.frontier_trace import audit


def plan(*starts):
    return dict(stop=600, jobs=[dict(id=str(i), start=s, end=s + 1)
                               for i, s in enumerate(starts)])


class TraceAuditTests(unittest.TestCase):
    def test_empty_shift_and_excluded_hours(self):
        meter = [9999] * 48 + [100] * 48 + [9999] * 48
        totals = audit.score(plan(), {}, meter, 100)
        self.assertEqual(totals, dict(
            accepted=0, finished=0, failed=0, interrupted=0, late=0, delayed_s=0,
            core_s=0, job_ws=0, base_ws=2_880_000, base_peak=100, peak=100,
            active_peak=0, excess_s=0, base_over_s=0, added_over_s=0, clean=0))
        self.assertTrue(all(type(n) is int for n in totals.values()))
        self.assertEqual(audit.money(totals, 15, 50, 100, 20), 0)

    def test_slip_and_one_dirty_completion(self):
        meter = [60] * 144
        meter[49] = 70
        jobs = {'0': [120, 40, 1, 2], '1': [45, 30, 1, 4]}
        totals = audit.score(plan(489, 490), jobs, meter, 100)
        self.assertEqual(totals, dict(
            accepted=2, finished=2, failed=0, interrupted=0, late=0, delayed_s=60,
            core_s=420, job_ws=6150, base_ws=1_734_000, base_peak=70, peak=110,
            active_peak=110, excess_s=60, base_over_s=0, added_over_s=60, clean=1))
        # One credit, one penalty, 6,150 watt-seconds and a 40-watt increment.
        self.assertEqual(audit.money(totals, 15, 20, 9, 2), 22_227_750)
        with self.assertRaises(ValueError):
            audit.money(totals, 15.5, 20, 9, 2)

    def test_baseline_breach_and_one_added_second(self):
        meter = [0] * 144
        meter[48], meter[49], meter[95] = 120, 70, 500
        totals = audit.score(plan(489), {'0': [61, 40, 1, 1]}, meter, 100)
        self.assertEqual(totals['excess_s'], 61)
        self.assertEqual(totals['added_over_s'], 1)
        self.assertEqual(totals['base_over_s'], 1200)
        self.assertEqual(totals['active_peak'], 160)
        self.assertEqual(totals['peak'], 500)
        self.assertEqual(audit.money(totals, 0, 100, 100, 0), 0)

    def test_failure_and_truncation_can_overlap(self):
        jobs = {'0': [500, 11, 1, 8], '1': [60, 12, 0, 8], '2': [60, 13, 1, 8],
                '3': [200, 14, 0, 8], '4': [60, 15, 1, 8]}
        totals = audit.score(plan(598, 599, 660, 958, 959), jobs, [0] * 144, 100)
        self.assertEqual(totals, dict(
            accepted=5, finished=1, failed=2, interrupted=2, late=2, delayed_s=120,
            core_s=480, job_ws=3780, base_ws=0, base_peak=0, peak=14, active_peak=14,
            excess_s=0, base_over_s=0, added_over_s=0, clean=1))
        self.assertEqual(audit.money(totals, 0, 0, 10, 3), -2 * 3_600_000)

    def test_nonpositive_runtime_failure_and_exact_cutoffs(self):
        jobs = {'0': [0, 500, 1, 3], '1': [-8, 300, 1, 3], '2': [25, 10, 0, 8],
                '3': [60, 20, 1, 1], '4': [60, 20, 1, 2]}
        totals = audit.score(plan(480, 481, 482, 599, 959), jobs, [0] * 144, 20)
        self.assertEqual(totals['failed'], 3)
        self.assertEqual(totals['finished'], 2)
        self.assertEqual(totals['clean'], 2)
        self.assertEqual(totals['interrupted'] + totals['late'], 0)
        self.assertEqual(totals['core_s'], 180)
        self.assertEqual(totals['job_ws'], 2650)
        self.assertEqual(totals['peak'], 20)

    def test_zero_power_occupies_lane_without_earning_credit(self):
        jobs = {'0': [90, 0, 1, 1], '1': [60, 10, 1, 1]}
        totals = audit.score(plan(480, 481), jobs, [0] * 144, 100)
        self.assertEqual(totals['failed'], 1)
        self.assertEqual(totals['clean'], 1)
        self.assertEqual(totals['delayed_s'], 30)
        self.assertEqual(totals['core_s'], 60)

    def test_reject_invalid_appointments_and_measurements(self):
        jobs = {'0': [60, 50, 1, 1], '1': [60, 50, 1, 1]}
        duplicate = plan(480, 481)
        duplicate['jobs'][1]['id'] = '0'
        for invalid in (plan(479), plan(960), plan(600), plan(659), plan(480, 480),
                        plan(480.5), duplicate, plan(480, 481, 482)):
            with self.assertRaises(ValueError):
                audit.score(invalid, jobs, [10] * 144, 100)
        with self.assertRaises(ValueError):
            audit.score(plan(), {}, [10] * 143, 100)
        with self.assertRaises(ValueError):
            audit.score(plan(480), {'0': [60, -1, 1, 1]}, [10] * 144, 100)
