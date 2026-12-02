import json
import unittest
from pathlib import Path

from qualification import monetary_policy_study as study


DATA = Path(study.__file__).parent


class PublicMonetaryStudyTests(unittest.TestCase):
    def setUp(self):
        self.inputs = json.loads((DATA / "monetary_policy_inputs.json").read_text())
        self.report = study.run(self.inputs)

    def test_complete_retained_report(self):
        self.assertEqual(self.report, json.loads((DATA / "monetary_policy_results.json").read_text()))

    def test_every_period_preserves_source_and_custody(self):
        config = self.inputs["treasury"]
        for rows in self.report["treasury_checkpoints"].values():
            for i, row in enumerate(rows):
                with self.subTest(row=row):
                    before = rows[i - 1] if i else {"escrow": {"false": 0, "genuine": 0},
                                                    "paid": {"false": 0, "genuine": 0}}
                    for kind in row["paid"]:
                        self.assertEqual(row["paid"][kind], before["paid"][kind] + before["escrow"][kind])
                    self.assertEqual(config["opening_cash"] + row["service_received"] + row["gifts_received"],
                                     row["cash"] + row["unavailable"] + row["operating_paid"]
                                     + sum(row["paid"].values()) + sum(row["escrow"].values()))
                    self.assertEqual(row["period"] * config["operating_cost_per_period"],
                                     row["operating_paid"] + row["operating_arrears"])

    def test_custody_capture_and_customer_source(self):
        rows = {k: v[-1] for k, v in self.report["treasury_checkpoints"].items()}
        self.assertGreater(rows["combined"]["paid"]["false"], 0)
        self.assertGreater(rows["custody-unavailable"]["operating_arrears"], rows["no-customers"]["operating_arrears"])
        self.assertEqual(rows["service-funded"]["escrow"], rows["donor-funded"]["escrow"])
        self.assertEqual((rows["service-funded"]["service_received"], rows["donor-funded"]["service_received"]), (36, 0))
        self.assertEqual(rows["review-capture"]["escrow"]["false"], 5)

    def test_turnover_and_holding_time_have_different_exposures(self):
        rows = self.report["working_inventory"]
        self.assertEqual({r["gross_transfers"] for r in rows}, {40, 540})
        for days, mean in ((0, "0"), (1, "4"), (3, "12")):
            self.assertEqual({r["average_prefunded_principal_units"] for r in rows if r["holding_days"] == days}, {mean})

    def test_invalid_assumptions(self):
        config = self.inputs["treasury"]
        base = config["cases"]["service-funded"]
        for overlay in ({"unavailable_opening": 30}, {"gift_per_period": -1}, {"admit_false_first": "no"}):
            with self.assertRaises(ValueError):
                study.treasury(config, base | overlay)
        with self.assertRaises(ValueError):
            study.working_inventory(self.inputs["working_inventory"] | {"holding_days": [11]})
