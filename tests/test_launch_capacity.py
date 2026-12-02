import unittest

from qualification.launch_capacity import assess


class LaunchCapacityTests(unittest.TestCase):
    def test_population_and_exact_rates_must_cover_frozen_workload(self):
        workload = {"funded_accounts": 8, "concurrent_senders": 2, "peak_transfers_per_minute": 2,
                    "peak_sponsorships_per_minute": 1, "p95_finality_ms": 5000, "validator_count": 4}
        measured = {"validators": 4, "concurrent_senders": 2, "measured_duration_ns": 60_000_000_000,
                    "minimum_funded_accounts_at_wave_start": 8, "certified_transfers": 2,
                    "certified_sponsorships": 1, "p95_observed_finality_ms": 100,
                    "observed_transfers_per_minute": "2.00", "observed_sponsorships_per_minute": "1.00"}
        self.assertTrue(assess(workload, measured)["local_screen_met"])
        for changes, check in [
            ({"minimum_funded_accounts_at_wave_start": 7}, "measured_at_requested_funded_population"),
            ({"measured_duration_ns": 60_000_000_001}, "observed_transfer_rate_met"),
            ({"certified_sponsorships": 0}, "sponsorship_mix_covered"),
        ]:
            with self.subTest(check=check):
                result = assess(workload, {**measured, **changes})
                self.assertFalse(result["checks"][check])
                self.assertFalse(result["local_screen_met"])
        legacy = {key: val for key, val in measured.items()
                  if key not in {"minimum_funded_accounts_at_wave_start", "measured_duration_ns"}}
        self.assertFalse(assess(workload, legacy)["local_screen_met"])
