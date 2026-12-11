from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from qualification import productive_revision as revision


class ProductiveRevisionTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.train = revision._sample("train")
        self.shadow = revision._sample("shadow")
        self.case = revision._sample("canary", separated=True)

    def propose(self):
        return revision.propose(self.root, "adjacent-repeat", self.train, self.shadow, revision.pin(self.case))

    def accept(self, proposal, decision=True):
        return revision.decide(self.root, proposal["candidate"], proposal["shadow_receipt"],
                               reviewer="test-reviewer-A", accept=decision)

    def test_review_required_and_decline_cannot_be_replaced(self):
        p = self.propose()
        with self.assertRaises(ValueError):
            revision.canary(self.root, p["candidate"], p["shadow_receipt"], self.case)
        rejection = self.accept(p, False)
        with self.assertRaises(ValueError):
            revision.canary(self.root, p["candidate"], rejection, self.case)
        with self.assertRaises(ValueError):
            self.accept(p)

    def test_adverse_shadow_cannot_be_approved(self):
        self.shadow = revision._sample("shadow", separated=True)
        p = self.propose()
        self.assertFalse(p["eligible_for_review"])
        with self.assertRaises(ValueError):
            self.accept(p)

    def test_incompatible_holdout_and_overlapping_examples(self):
        p = self.propose()
        decision = self.accept(p)
        with self.assertRaises(ValueError):
            revision.canary(self.root, p["candidate"], decision, self.shadow)
        self.case = revision._sample("train", separated=True)
        p = self.propose()
        with self.assertRaises(ValueError):
            revision.canary(self.root, p["candidate"], self.accept(p), self.case)
        self.shadow = self.train
        with self.assertRaises(ValueError):
            self.propose()

    def test_rehearsal_rolls_back_and_keeps_failure(self):
        report = revision.rehearse(self.root)
        self.assertEqual(report, revision.rehearse(self.root))
        failed, corrected = report["trials"]
        self.assertEqual(failed["state"], "rolled-back")
        self.assertEqual(len(failed["observed"]["candidate"]["missed"]), 1)
        self.assertEqual(failed["returned_workset"], failed["observed"]["parent"]["review_ids"])
        self.assertEqual(len(failed["returned_workset"]), 8)
        self.assertEqual(corrected["state"], "canary-passed")
        self.assertEqual(len(corrected["returned_workset"]), 1)
        for trial in (failed, corrected):
            self.assertEqual(trial["active"], "review-all")
            self.assertFalse(trial["production_authorized"])
            self.assertEqual(revision.evidence(self.root, trial["comparison"]), trial["observed"])

    def test_corrupted_evidence_is_refused(self):
        p = self.propose()
        with closing(sqlite3.connect(self.root / "policy.sqlite3")) as db:
            db.execute("UPDATE evidence SET payload=? WHERE pin=?", (b"{}", p["candidate"]))
            db.commit()
        with self.assertRaises(ValueError):
            self.accept(p)
