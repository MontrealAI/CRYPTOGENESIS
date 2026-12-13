"""Reproduce public metrics and refuse changed work, pins or accounting."""
from copy import deepcopy
import json
from pathlib import Path
import runpy
import unittest

FOLDER=Path(__file__).resolve().parents[1]/"scripts/scale_test/receipts/a3-fast"
score=runpy.run_path(str(FOLDER/"compare.py"))


class Receipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=score["load"](FOLDER)

    def test_exact_summary(self):
        verdict=score["compare"](self.rows)
        self.assertEqual(verdict,json.loads((FOLDER/"summary.json").read_bytes()))
        self.assertIs(verdict["qualification_credit"],False)
        self.assertEqual(verdict["hosted_decision"],"HOLD")
        self.assertIs(verdict["dispatch"],False)

    def test_wrong_work_or_build_refused(self):
        for path,bad in [
            ("duties-4-candidate.affinity",[0,1,2,3,4]),
            ("duties-1-candidate.native","0"*64),
            ("duties-2-reference.result.checkpoint.height",707),
            ("duties-3-reference.result.audit_sha256","1"*64),
            ("duties-4-candidate.result.counts.performed_duties",1578),
            ("duties-1-candidate.result.roles.certificate_included",250),
            ("duties-1-candidate.result.duty_verifications",13355),
            ("duties-5-audit.checked.canonical",0),
            ("gap-2-candidate.result.private_journal_checked",True),
            ("gap-1-reference.result.verification_calls",15067),
            ("gap-3-candidate.result.wallet_calls",1),
            ("gap-4-reference.result.discovery",[]),
            ("load-candidate.load.readers",[]),
            ("load-reference.mode","candidate"),
            ("load-candidate.result.opening.wall_ns",0),
            ("refusals.result.both_refused",[]),
            ("refusals.qualification_credit",True),
        ]:
            with self.subTest(path=path):
                rows=deepcopy(self.rows)
                current=rows
                *keys,last=path.split(".")
                for key in keys:
                    current=current[key]
                current[last]=bad
                self.assertRaises(ValueError,score["compare"],rows)

    def test_slow_repeat_stays_adverse(self):
        rows=deepcopy(self.rows)
        rows["duties-1-candidate"]["result"]["duty"]["wall_ns"]*=2
        self.assertIs(score["compare"](rows)["each_pair_at_least_34_7_pct"],False)

    def test_early_results_bound_and_separate(self):
        check=runpy.run_path(str(FOLDER/"early_check.py"))["verify"]
        verdict=check(FOLDER)
        self.assertEqual(verdict,json.loads((FOLDER/"early-summary.json").read_bytes()))
        self.assertIs(verdict["qualification_credit"],False)
        self.assertEqual(verdict["hosted"],"HOLD")
        self.assertIs(verdict["dispatch"],False)


if __name__=="__main__":
    unittest.main()
