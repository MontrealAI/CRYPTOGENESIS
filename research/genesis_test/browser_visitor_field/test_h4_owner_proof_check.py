"""New archive-reader refusal cases. No host access or network."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import warnings
from zipfile import ZipFile

from h4_owner_proof_check import digest, NAMES, read_archive


class ArchiveTest(unittest.TestCase):
    def test_exact_members_and_outer_pin(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "test.zip"
            for names in (sorted(NAMES), sorted(NAMES)[:-1], [*NAMES, "../extra"],
                          [*NAMES, "seal-1.json"]):
                with warnings.catch_warnings(), ZipFile(p, "w") as z:
                    warnings.simplefilter("ignore", UserWarning)
                    for name in names:
                        z.writestr(name, b"test")
                pin = digest(p.read_bytes())
                with self.assertRaises(ValueError):
                    read_archive(p, "0" * 64)
                if names == sorted(NAMES):
                    self.assertEqual(set(read_archive(p, pin)), NAMES)
                else:
                    with self.assertRaises(ValueError):
                        read_archive(p, pin)
