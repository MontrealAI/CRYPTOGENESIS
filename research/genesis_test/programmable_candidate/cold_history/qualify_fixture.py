"""Disposable TEST fixtures only; never accepts storage directories or secrets."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify_cold_history as tool

fixture_file = Path(sys.argv[1]).resolve()
class ArchiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = json.loads(fixture_file.read_text())
        cls.archive = {k:fixture[k] for k in tool.FIELDS - {"schema"}}
        cls.archive["schema"] = "sovereign-test-cold-history/1"
        cls.expected = {k:fixture[k] for k in ("source", "chain", "pin", "payment_id")}
        statement = fixture["checkpoints"][-1]["statement"]
        cls.expected.update(head=fixture["minimum"]["head"], height=statement["height"],
                            root=statement["state_root"],tip=fixture["final_tip"])
        # Fixture-only final checkpoint derivation. Operational consumer requires
        # the exact checkpoint digest held independently before importing the archive.
        import hashlib
        from cryptogenesis.codec import canonical
        cls.expected["head"] = hashlib.sha256(canonical(fixture["checkpoints"][-1])).hexdigest()
        cls.amount = fixture["payment_amount"]

    def run_tool(self, case, expected):
        with tempfile.TemporaryDirectory() as td:
            a,p = Path(td)/"archive.json",Path(td)/"pins.json"
            a.write_text(json.dumps(case,sort_keys=True,separators=(",",":")))
            p.write_text(json.dumps(expected,sort_keys=True,separators=(",",":")))
            return tool.main([str(a),str(p)])

    def test_clean_archive_and_final_payment(self):
        import contextlib,io
        o=io.StringIO()
        with contextlib.redirect_stdout(o):
            self.run_tool(self.archive,self.expected)
        report=json.loads(o.getvalue())
        self.assertEqual((report["scope"],report["height"],report["amount"]),
                         ("historical-native-replay-not-live",self.expected["height"],self.amount))
        self.assertTrue(all(report[k]==self.expected[k] for k in ("chain","tip","root","payment_id")))

    def test_wrong_witness_pin_and_shortened_export(self):
        with self.assertRaisesRegex(ValueError,"wrong chain or witness policy"):
            self.run_tool(self.archive,dict(self.expected,pin="wrong"))
        with self.assertRaisesRegex(ValueError,"archive incomplete"):
            self.run_tool(dict(self.archive,seals=self.archive["seals"][:-1]),self.expected)

    def test_wrong_checkpoint_and_wrong_source(self):
        with self.assertRaisesRegex(ValueError,"wrong retained checkpoint"):
            self.run_tool(self.archive,dict(self.expected,head="wrong"))
        with self.assertRaisesRegex(ValueError,"wrong certified archive source"):
            self.run_tool(self.archive,dict(self.expected,source="wrong"))

    def test_wrong_root_even_when_valid_archive(self):
        with self.assertRaisesRegex(ValueError,"wrong independently retained state root"):
            self.run_tool(self.archive,dict(self.expected,root="wrong"))

    def test_missing_fresh_payment_even_when_valid_archive(self):
        with self.assertRaisesRegex(ValueError,"expected fresh payment absent"):
            self.run_tool(self.archive,dict(self.expected,payment_id="0"*64))

    def test_unexpected_material_and_financial_domain_refused(self):
        with self.assertRaisesRegex(ValueError,"unknown archive schema"):
            self.run_tool(dict(self.archive,unknown={}),self.expected)
        x=dict(self.archive,genesis=dict(self.archive["genesis"],financial_authority={}))
        with self.assertRaisesRegex(ValueError,"only valueless"):
            self.run_tool(x,self.expected)

    def test_wrong_receipt_refused(self):
        x=copy.deepcopy(self.archive)
        x["receipts"][-1].clear()
        with self.assertRaisesRegex(ValueError,"Receipt differs"):
            self.run_tool(x,self.expected)

unittest.main(argv=[sys.argv[0],"-v"])
