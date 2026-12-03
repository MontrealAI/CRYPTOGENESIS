"""Native lifecycle and snapshot boundaries introduced by opt-in terminal storage."""
from copy import deepcopy
import unittest

from cryptogenesis import state_pages
from cryptogenesis.codec import digest
from sovereign_compute import native_jobs, ordinary_job_archive as archive


class TerminalJobStorageTests(unittest.TestCase):
    def setUp(self):
        self.slot = "ab" * 32
        self.key = native_jobs.bound_id("owner", self.slot)
        self.row = {"sponsor": "owner", "worker": "worker", "reviewer": "reviewer", "arbiter": "arbiter",
                    "amount": 5, "escrow": 0, "status": "refunded", "reason": "worker-cancelled",
                    "spec": digest("test-terminal-spec", 0), "capture_slot": self.slot, "expires": 10,
                    "evidence": None, "verdict": None, "challenge": None}
        self.compute = {"jobs": {self.key: self.row}, "contracts": {}, "grants": {}, "receipts": {},
                        "retired_jobs": {}, "retired_job_bytes": 0, "storage": {"pages": 1, "reserved_bytes": 8192}}
        self.data = {"job": self.key, "terminal_commitment": digest("ordinary-terminal-job-v1", [self.key, self.row])}

    def test_page_exhaustion_leaves_the_existing_record_and_meter_untouched(self):
        self.compute["jobs"]["another"] = {"status": "open"}
        before = deepcopy(self.compute)
        with self.assertRaisesRegex(ValueError, "storage reservation"):
            archive.retire({"compute": self.compute}, "owner", self.data)
        self.assertEqual(before, self.compute)

    def test_snapshot_requires_a_unique_typed_zero_liability_and_exact_meter(self):
        archive.retire({"compute": self.compute}, "owner", self.data)
        archive.validate(self.compute)
        self.assertEqual(archive.lookup(self.compute, self.key), self.row)
        for mutation in ("duplicate", "underreported", "status", "escrow", "boolean", "wrong-identity", "meter"):
            with self.subTest(mutation=mutation):
                compute = deepcopy(self.compute)
                row = compute["retired_jobs"][self.key]
                if mutation == "duplicate":
                    compute["jobs"][self.key] = row
                elif mutation == "underreported":
                    compute["retired_job_bytes"] -= 1
                elif mutation == "status":
                    row["status"] = "open"
                elif mutation == "escrow":
                    row["escrow"] = 1
                elif mutation == "boolean":
                    row["escrow"] = False
                elif mutation == "wrong-identity":
                    row["sponsor"] = "other"
                else:
                    row["meter"] = {}
                with self.assertRaises(ValueError):
                    archive.validate(compute)

    def test_terminal_bytes_count_the_canonical_page_array_and_comma_at_rollover(self):
        from cryptogenesis.codec import canonical
        for count in (0, 1, 15, 16, 17, 31, 32, 33):
            rows = {str(i): {"word": i} for i in range(count)}
            measured = sum(len(canonical(page)) for page in state_pages.batches(rows))
            self.assertEqual(measured, sum(archive.record_bytes(k, v) for k, v in rows.items()) + (count + 15) // 16)
