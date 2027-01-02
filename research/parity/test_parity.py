"""Evidence consistency tests. No signing, private review package or Internet required."""
import unittest

from research.parity import qualify as q


class RetainedEvidence(unittest.TestCase):
    def setUp(self):
        self.ordinary = q.read(q.HERE / "evidence/matched.json")
        self.native = q.read(q.HERE / "native/result.json")
        self.public = q.read(q.HERE / "evidence/checkpoint.json")

    def verify(self):
        q.verify(self.ordinary, self.native, self.public)

    def test_original_scope(self):
        self.verify()
        for p in ("admission", "journey"):
            self.assertEqual(self.native[p + "_source_sha256"], q.sha(q.HERE / "native" / (p+".py")))

    def test_no_go_for_missing_or_forged_status(self):
        self.public["permissions"] = ["submit"]
        with self.assertRaises(ValueError):
            self.verify()
        self.public["permissions"] = []
        self.ordinary["financial_release"] = "PASS"
        with self.assertRaises(ValueError):
            self.verify()

    def test_preserve_counterexample_and_unequal_admission(self):
        self.native["Y"]["h14_proposals"]["contract_write"] = "ADMITTED"
        with self.assertRaises(ValueError):
            self.verify()
        self.native["Y"]["h14_proposals"]["contract_write"] = "REFUSED"
        self.ordinary["steps"] = [r for r in self.ordinary["steps"] if r["result"] != "PREVIEW_ACCEPTED_R311_HOLD"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_no_stale_or_substituted_execution(self):
        self.ordinary["steps"][3]["normalized_state"] = "0"*64
        with self.assertRaises(ValueError):
            self.verify()

    def test_conserved_supply_alone_is_insufficient(self):
        step = self.ordinary["steps"][-1]
        step["balances"]["founder"] += 1
        step["balances"]["treasury"] -= 1
        with self.assertRaises(ValueError):
            self.verify()

    def test_independent_scopes(self):
        rec = q.read(q.HERE / "evidence/recovery431.json")
        agent = q.read(q.HERE / "participant/receipt.json")
        self.assertEqual({rec["production_parity"], agent["production_parity"]}, {"HOLD"})
        self.assertEqual(rec["archive_sha256"], q.REVIEW)
        self.assertEqual(rec["results"]["initial_governors"], 4)
        self.assertEqual(rec["results"]["certificates"], 52)
        self.assertEqual(agent["direct_replay"]["certified"], 21)
        self.assertEqual(agent["direct_replay"]["reverted"], [9, 10, 17, 19])
        self.assertNotEqual(rec["source"], q.BASE)

    def test_every_area_has_a_finding(self):
        areas = q.rows(q.HERE / "areas.tsv", "\t")
        self.assertEqual(len({r["id"] for r in areas}), 16)
        findings = q.read(q.HERE / "inventory/findings.json")
        self.assertEqual({f["id"] for f in findings}, {v for r in areas for v in r["findings"].split()})
        for a in areas:
            self.assertTrue(all(a.values()))
