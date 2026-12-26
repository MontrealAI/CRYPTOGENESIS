"""The elapsed rehearsal cannot pass on a truncated or stalled trace."""
import unittest

from qualification_gaps import recovery_regression


class RecoveryTrace(unittest.TestCase):
    def setUp(self):
        self.trace = dict(backend="EVP", height=123, finality_gaps_ms=[2000]*123,
                          max_finality_gap_ms=2000, restarts=13, rolling_recovery=[
            dict(seat=f"seat-{i%4}", stopped_height=h, offline_final_height=h+1,
                 rejoined_height=h+2, stop_ms=10, offline_payment_ms=1100,
                 boot_ms=1300, catchup_observed_ms=1500)
            for i, h in enumerate(range(10,121,10))])

    def test_regression(self):
        recovery_regression(self.trace)
        self.trace["rolling_recovery"][-1]["catchup_observed_ms"] = 90000
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_unobserved_seat(self):
        for row in self.trace["rolling_recovery"]:
            row["seat"] = "seat-0"
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_truncated(self):
        self.trace["rolling_recovery"].pop()
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_stall(self):
        self.trace["finality_gaps_ms"][120] = self.trace["max_finality_gap_ms"] = 91000
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)

    def test_missing_payment(self):
        self.trace["rolling_recovery"][0]["offline_final_height"] = 12
        with self.assertRaises(ValueError):
            recovery_regression(self.trace)
