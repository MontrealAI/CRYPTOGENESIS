"""Offline controls for signal separation, source drift and archive coverage."""
import gzip
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from research.parity.inventory import scan


class ScanTest(unittest.TestCase):
    def test_candidates_are_line_references(self):
        rows = scan.signals(b'if profile == "TEST":\n    use_fixture()\nif seats <= 7:\n'
                            b'    pass\nclass TrialLedger(L.Ledger):\nif financial_authority:\n')
        self.assertEqual(rows["test"], [1])
        self.assertEqual(rows["mode_in_condition"], [1, 6])
        self.assertEqual(rows["stand_in"], [2])
        self.assertEqual(rows["number_in_condition"], [3])
        self.assertEqual(rows["override_site"], [5])
        self.assertNotIn("use_fixture", json.dumps(rows))

    def test_nested_data_and_binary(self):
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("embedded.py.gz", gzip.compress(b'if "SOV" == unit: pass'))
            z.writestr("opaque", b"\x00TEST")
        inv = scan.Inventory([])
        inv.record("kit.zip", buf.getvalue())
        self.assertEqual(len(inv.files), 4)
        self.assertEqual(inv.excluded, {"kit.zip!opaque": "binary_or_non_utf8"})
        self.assertEqual(inv.candidates["kit.zip!embedded.py.gz!embedded.py"]["production"], [1])
        with self.assertRaises(ValueError):
            inv.record("kit.zip", b"duplicate")
        with self.assertRaises(ValueError):
            inv.packages()

    def test_stale_label_fails(self):
        row = json.loads((scan.HERE / "findings.json").read_text(encoding="utf-8"))[0]
        row["sources"] = [{"path": "review.py", "anchor": "assert", "line": 1}]
        texts = {"review.py": ["assert flag"]}
        scan.check_findings([row], texts)
        with self.assertRaises(ValueError):
            scan.check_findings([row], {"review.py": ["changed"]})
        with self.assertRaises(ValueError):
            scan.check_findings([row, row], texts)
        row["grade"] = "PASS"
        with self.assertRaises(ValueError):
            scan.check_findings([row], texts)


if __name__ == "__main__":
    unittest.main()
