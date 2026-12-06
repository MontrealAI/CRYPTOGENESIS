from fractions import Fraction
from unittest import TestCase

from qualification.tokenogenesis.inventor import FACTS, WORLDS, decision, report


class InventorEvaluationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = report()

    def test_checked_evidence_never_changes_the_qualified_decision(self):
        self.assertEqual(len(WORLDS), 24)
        for trial in self.result["trials"]:
            for arm in trial["arms"].values():
                self.assertEqual(arm["valid_decisions"], 24)
                rows = arm["paths"]
                self.assertEqual({row["decision"] for row in rows}, {"ABSTAIN", "DEDICATED", "PORTABLE"})
                for row in rows:
                    self.assertEqual(row["decision"], decision(tuple(row["observations"][name] for name in FACTS)))
                    self.assertEqual(row["cost"], sum(trial["observation_costs"][test] for test in row["evidence"]))

    def test_the_learned_prior_is_not_credited_with_general_superiority(self):
        verdicts = self.result["verdicts"]
        self.assertEqual(verdicts["learning_improvement"], {"better": 1, "equal": 1, "worse": 1})
        self.assertEqual(verdicts["constructor_advantage"], "NONE_OBSERVED")
        loss = self.result["trials"][1]
        self.assertEqual(Fraction(loss["calibrated_minus_untrained_cost"]), Fraction(5037, 6425))
        gain = self.result["trials"][2]
        self.assertEqual(Fraction(gain["calibrated_minus_untrained_cost"]), Fraction(-1080639, 2202500))

    def test_inheritance_retains_both_distinct_funding_obligations(self):
        inherited = self.result["retained"]
        self.assertEqual((inherited["dedicated_maximum"], inherited["portable_maximum"]), (116, 127))
