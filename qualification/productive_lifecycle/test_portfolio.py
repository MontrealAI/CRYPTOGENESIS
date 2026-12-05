"""Verify cost selection respects eligibility and uncertainty."""

from decimal import Decimal
import json
from pathlib import Path
import unittest

from lifecycle import Rates, Workload, select_portfolio


DATA = json.loads(Path(__file__).with_name("measurements.json").read_bytes())


class PortfolioTests(unittest.TestCase):
    def test_conditional_portfolio_uses_exact_for_warm_and_portable_for_cold(self):
        workload = Workload(fresh_per_revision=6, warm_readers=3, warm_batches=4)
        allowances = dict(ordinary_exact=[0, 0], calibrated_portable=[0, 0],
                          cold_portable_warm_exact=[0, 0])
        rates = Rates(reader_wire_per_gib=Decimal(1))
        report = select_portfolio(DATA, workload, rates, allowances)
        self.assertEqual(report["decision"], "cold_portable_warm_exact")
        self.assertFalse(report["execution_authority"])
        allowances["cold_portable_warm_exact"] = None
        report = select_portfolio(DATA, workload, rates, allowances)
        self.assertEqual(report["decision"], "calibrated_portable")
        allowances["calibrated_portable"] = None
        report = select_portfolio(DATA, workload, rates, allowances)
        self.assertEqual(report["decision"], "ordinary_exact")

    def test_conditional_portfolio_abstains_when_cost_bounds_overlap(self):
        allowances = dict(ordinary_exact=[0, 10], calibrated_portable=[0, 10],
                          cold_portable_warm_exact=[0, 10])
        rates = Rates(reader_wire_per_gib=Decimal(1))
        self.assertEqual(select_portfolio(DATA, Workload(), rates, allowances)["decision"], "ABSTAIN")


if __name__ == "__main__":
    unittest.main()
