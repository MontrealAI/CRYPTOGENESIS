"""Prove release mapping, historical replay, and rejection of partial inputs."""
from pathlib import Path
import unittest

from scripts.stellar_domain_source_profile import _installed_initializer


ROOT = Path(__file__).resolve().parents[1]
GUIDE = (ROOT / "cryptogenesis/__init__.py").read_bytes().replace(b"\r\n", b"\n")
INSTALLED = (ROOT / "distribution/cryptogenesis/__init__.py").read_bytes().replace(b"\r\n", b"\n")


class InstalledReaderSource(unittest.TestCase):
    def mapping(self, original=GUIDE, installed=INSTALLED, *, paths=None):
        if paths is None:
            paths = ["setup.py", "distribution/cryptogenesis/__init__.py"]

        def git(action, *args):
            if action == "ls-tree":
                return b"".join(b"100644 blob " + b"a" * 40 + b"\t" + p.encode() + b"\0" for p in paths)
            self.assertEqual((action, *args), ("show", "head:distribution/cryptogenesis/__init__.py"))
            return installed

        return _installed_initializer(git, "head", original)

    def test_installed_and_historical_sources(self):
        self.assertNotEqual(GUIDE, INSTALLED)
        self.assertEqual(self.mapping(), INSTALLED)
        self.assertEqual(self.mapping(paths=[]), GUIDE)

    def test_drift_and_partial_sources_are_rejected(self):
        for case in (dict(original=GUIDE + b" "), dict(installed=INSTALLED + b" "),
                     dict(paths=["setup.py"]), dict(paths=["distribution/cryptogenesis/__init__.py"])):
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.mapping(**case)
