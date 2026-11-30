import hashlib
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from cryptogenesis.crypto import SUPPORTED_ALGORITHMS
from cryptogenesis.sovereign_pq import LabError, extract_pinned_archive, load_lock, observations


class SovereignPQTests(unittest.TestCase):
    def test_round_three_candidates_are_pinned_and_outside_live_registry(self):
        candidates = load_lock()
        self.assertEqual([candidate["id"] for candidate in candidates], ["faest", "sdith"])
        for candidate in candidates:
            self.assertRegex(candidate["sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(candidate["kat_sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(candidate["url"].startswith("https://csrc.nist.gov/"))
            self.assertFalse(any(candidate["id"] in name for name in SUPPORTED_ALGORITHMS))

    def test_pinned_archive_and_vector_hashes_are_required(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "submission.zip"
            kat = b"count = 0\n"
            with ZipFile(source, "w") as fake_submission:
                fake_submission.writestr("reference/example.c", b"int placeholder;")
                fake_submission.writestr("optimized/example.c", b"int placeholder;")
                fake_submission.writestr("kat.rsp", kat)
            candidate = {"id": "test", "archive": "local.zip", "reference": "reference",
                         "optimized": "optimized", "kat": "kat.rsp", "sha256": "0" * 64,
                         "kat_sha256": hashlib.sha256(kat).hexdigest()}
            workspace = root / "workspace"
            workspace.mkdir()
            with self.assertRaisesRegex(LabError, "does not match the source lock"):
                extract_pinned_archive(source, candidate, workspace)
            self.assertFalse((workspace / "reference").exists())
            candidate["sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
            self.assertEqual(extract_pinned_archive(source, candidate, workspace).read_bytes(), kat)

    def test_timings_have_exact_sample_count(self):
        captured = "32 5170 384\n25 100 175\n75 300 225\n"
        record = observations(captured, 2)
        self.assertEqual(record["median_ns"], {"keygen": 50, "sign": 200, "verify": 200})
        with self.assertRaises(LabError):
            observations(captured, 3)
