from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
import unittest

from lifecycle import Rates, Workload, comparison, crossover, evaluate, marginal, price


DATA = json.loads(Path(__file__).with_name("measurements.json").read_bytes())


class LifecycleTests(unittest.TestCase):
    def test_exact_warm_reuse_beats_two_portable_successor_batches_on_wire(self):
        group = comparison(DATA, Workload(warm_batches=2), fresh=0)
        self.assertEqual(group["ordinary_exact"]["successor"].reader_wire_bytes, 6384)
        self.assertEqual(group["calibrated_portable"]["successor"].reader_wire_bytes, 7656)

    def test_shared_catalogue_and_source_ingest_cancel(self):
        base = comparison(DATA, Workload(), fresh=2)
        enlarged = comparison(DATA, Workload(catalogue_extra_bytes=123, catalogue_auth_cpu_ns=700), fresh=2)
        self.assertEqual(base["shared"]["initial"].reader_wire_bytes, 636 * 3)
        self.assertEqual(enlarged["shared"]["successor"].reader_wire_bytes, (700 + 123) * 3)
        self.assertEqual(base["shared"]["successor"].source_ingest_bytes, 24207)
        self.assertEqual(marginal(base), marginal(enlarged))

    def test_local_warm_queries_neither_send_requests_nor_repeat_refresh(self):
        once = comparison(DATA, Workload(request_bytes=100), fresh=0)
        three = comparison(DATA, Workload(request_bytes=100, warm_batches=3), fresh=0)
        self.assertEqual(once["ordinary_exact"], three["ordinary_exact"])
        self.assertEqual(three["calibrated_portable"]["successor"].reader_wire_bytes, 3 * (3828 + 100))

    def test_observed_unfavorable_costs_are_retained(self):
        report = evaluate(DATA, Workload())
        self.assertEqual(report["measured_r18"]["restore_plus_incremental_cpu_ns"], 37098088)
        observed = report["measured_r18"]["calibration"]
        self.assertEqual(observed["ordinary_warm_receiver_authentication"]["cpu_ns"], 2329136)
        self.assertGreater(observed["retained_index_bytes"], observed["ordinary_warm_raw_bytes"])
        self.assertFalse(report["complete_cost_established"])

    def test_storage_accounting_includes_current_index_snapshot_and_end_cache(self):
        one = comparison(DATA, Workload(revisions=1, months_per_revision=Decimal("0.5")), fresh=0)
        self.assertNotIn("successor", one["calibrated_portable"])
        self.assertEqual(one["calibrated_portable"]["initial"].storage_byte_months, Decimal(337638) / 2)
        self.assertEqual(one["ordinary_exact"]["initial"].storage_byte_months, Decimal(12431) / 2)

    def test_sensitivity_reports_strict_threshold_and_excludes_ties(self):
        self.assertEqual(crossover(8, -2, 0), {"min_fresh": 5, "max_fresh": None})
        self.assertEqual(crossover(-8, 2, 0), {"min_fresh": 0, "max_fresh": 3})
        self.assertIsNone(crossover(0, 0, 0))
        intervals = evaluate(DATA, Workload())["scenarios"]["cpu_only_units_per_second"]
        self.assertEqual(intervals["portable_strictly_cheaper_fresh_per_revision_intervals"],
                         [{"min_fresh": 152, "max_fresh": None}])

    def test_crossover_matches_direct_totals_across_cache_discontinuity(self):
        workload = Workload(revisions=3, warm_readers=0, cache_same_reply=True, exact_reply_encode_cpu_ns=50_000)
        rates = Rates(reader_wire_per_gib=Decimal(7), cpu_per_second=Decimal("0.002"),
                      storage_per_gib_month=Decimal("0.001"), portable_other_minus_exact=Decimal("0.00008"))
        scenario = evaluate(DATA, workload, rates)["scenarios"]["user_supplied_rate_scenario"]
        intervals = scenario["portable_strictly_cheaper_fresh_per_revision_intervals"]
        for fresh in range(45):
            inputs = replace(workload, fresh_per_revision=fresh)
            actual = price(marginal(comparison(DATA, inputs, fresh)), rates) + rates.portable_other_minus_exact
            modeled = any(row["min_fresh"] <= fresh and (row["max_fresh"] is None or fresh <= row["max_fresh"])
                          for row in intervals)
            self.assertEqual(actual < 0, modeled)


if __name__ == "__main__":
    unittest.main()
