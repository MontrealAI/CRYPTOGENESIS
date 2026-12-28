"""Small regression gates that do not require network access or keys."""
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import wallet
from qualification.tokenogenesis import service_round as service

STUDIO = Path(__file__).resolve().parents[1] / "docs" / "tokenogenesis"


class ServiceRound(unittest.TestCase):
    def test_slots(self):
        lots = list(service.lots())
        self.assertEqual(sum(row[-1] for row in lots), 207)
        for field in range(3):
            self.assertEqual(len({row[field] for row in lots}), 4)

    def test_binding(self):
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "seals").mkdir()
            for i in [1, 2]:
                wallet.write_json(root / "seals" / f"{i:08d}.json", {"same": True})
            def proof(anchor=4, slot=1, spec="first"):
                return service.evidence(root, anchor, slot, spec)
            self.assertEqual(len({proof(), proof(5), proof(slot=2), proof(spec="second")}), 4)

    @unittest.skipUnless(shutil.which("node"), "Node required for the Studio")
    def test_reproduce(self):
        subprocess.run(["node", "check.cjs"], cwd=STUDIO, capture_output=True, check=True)
        result = subprocess.check_output(["node", "challenge.cjs"], cwd=STUDIO)
        self.assertEqual(result, (STUDIO / "challenge.json").read_bytes())
        successor = subprocess.check_output(["node", "coalition.cjs"], cwd=STUDIO)
        self.assertEqual(successor, (STUDIO / "coalition.json").read_bytes())

    @unittest.skipUnless(shutil.which("node"), "Node required for R6")
    def test_fixed_slate_censorship(self):
        report = subprocess.check_output(["node", "fixed-slate.cjs"], cwd=STUDIO)
        self.assertEqual(report, (STUDIO / "fixed-slate.json").read_bytes())
