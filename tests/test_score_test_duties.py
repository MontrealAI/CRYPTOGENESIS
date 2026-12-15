"""Scoring and refusal regressions. The CLI requires a separate NODE r2 replay."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import portable_test, score_test_duties as duties


class DutyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = portable_test.export((duties.DOCS / portable_test.ARCHIVE).read_bytes())
        cls.proof = data[portable_test.PROOF]
        cls.first = (duties.DOCS / portable_test.CHECKPOINT).read_bytes()
        with ZipFile(BytesIO(cls.proof)) as archive:
            cls.report = duties._tally(archive, cls.first)

    def test_pinned_history_matches_installed_observer_result(self):
        self.assertEqual(sha256(self.proof).hexdigest(), duties.PROOF)
        self.assertEqual(sha256(self.first).hexdigest(), duties.ANCHOR)
        raw = duties._render(self.report, None)
        self.assertEqual(sha256(raw).hexdigest(),
                         "f63082680a6895b832d24fe042ad6b200e1aaffc304b9738f2c6f06047437e02")
        self.assertEqual(self.report["total"], 21)
        self.assertEqual(self.report["heights"]["seat-d"], [1, 2, 3, 4, 5])
        self.assertEqual(self.report["heights"]["seat-e"], [6, 7])
        self.assertEqual(self.report["after_gap"], [dict(seat="seat-b", previous=1, next=7)])
        self.assertEqual(self.report["payout_test"], 0)
        self.assertEqual(self.report["issuance_test"], 0)

    def test_require_both_signatures_and_eligible_seats(self):
        # Exercise tally rules independently. Real seal edits also fail the input pin.
        with ZipFile(BytesIO(self.proof)) as archive:
            read = archive.read
            seal = json.loads(read("seal-7.json"))

            def changed(name):
                return json.dumps(seal).encode() if name == "seal-7.json" else read(name)

            with patch.object(archive, "read", changed):
                del seal["precommits"]["signatures"]["seat-b"]
                del seal["native_block"]["certificate"]["seat-e"]
                reduced = duties._tally(archive, self.first)
                self.assertEqual(reduced["total"], 19)
                self.assertEqual(reduced["after_gap"], [])
                seal["precommits"]["signatures"]["seat-d"] = {}
                with self.assertRaisesRegex(ValueError, "ineligible"):
                    duties._tally(archive, self.first)

    def test_missing_or_altered_evidence_never_reaches_tally(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(duties, "_tally") as tally:
            root = Path(tmp)
            proof, first = root / "proof", root / "anchor"
            proof.write_bytes(self.proof)
            with self.assertRaises(FileNotFoundError):
                duties.audit(root, proof, first)
            first.write_bytes(self.first + b" ")
            with self.assertRaises(ValueError):
                duties.audit(root, proof, first)
            first.write_bytes(self.first)
            proof.write_bytes(self.proof[:-1])
            with self.assertRaises(ValueError):
                duties.audit(root, proof, first)
            proof.write_bytes(self.proof)
            with patch.object(subprocess, "run", side_effect=subprocess.CalledProcessError(1, "replay")):
                with self.assertRaises(subprocess.CalledProcessError):
                    duties.audit(root, proof, first)
            with patch.object(subprocess, "run", return_value=subprocess.CompletedProcess("replay", 0, b"")):
                with self.assertRaisesRegex(ValueError, "incomplete replay"):
                    duties.audit(root, proof, first)
            tally.assert_not_called()

    def test_counterfeit_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "duties.json"
            valid = duties._render(self.report, None)
            path.write_bytes(valid)
            self.assertEqual(duties._render(self.report, path), valid)
            for seat in ("seat-a", "seat-d", "invented"):
                with self.subTest(extra_at_h7=seat):
                    altered = deepcopy(self.report)
                    altered["blocks"][-1]["seats"].append(seat)
                    altered["heights"].setdefault(seat, []).append(7)
                    altered["total"] += 1
                    path.write_bytes(duties._render(altered, None))
                    with self.assertRaises(ValueError):
                        duties._render(self.report, path)
            for raw in (valid + valid, valid[:-1], valid.replace(b'"payout_test":0', b'"payout_test":9')):
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    duties._render(self.report, path)
