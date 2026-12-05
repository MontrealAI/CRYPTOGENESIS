from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from qualification.agijobmanager_transcendence import resource_guard as guard


class LoadResourceGuardTests(unittest.TestCase):
    def assess(self, *, available_blocks=128, available_inodes=10, remaining_ns=100, expected_boot="boot"):
        filesystem = SimpleNamespace(f_bavail=available_blocks, f_frsize=4096,
                                     f_favail=available_inodes, f_files=200)
        with TemporaryDirectory() as root, patch.object(guard, "boot_commitment", return_value="boot"), \
                patch.object(guard.os, "statvfs", return_value=filesystem), \
                patch.object(guard.time, "monotonic_ns", return_value=1000):
            return guard.assess(Path(root), deadline_ns=1000 + remaining_ns, expected_boot=expected_boot,
                                floor=guard.Space(128 * 1024, 3), next_batch=guard.Space(32 * 1024, 4),
                                next_batch_ns=100, checkpoint="certified-h7")

    def test_refuses_only_next_batch_and_identifies_saturated_reserve(self):
        for limits, reason in (({"available_blocks": 39}, "free_bytes_reserve"),
                               ({"available_inodes": 6}, "free_inodes_reserve"),
                               ({"available_inodes": -1}, "free_inodes_reserve"),
                               ({"remaining_ns": 99}, "wall_time_reserve"),
                               ({"remaining_ns": 0}, "wall_time_reserve"),
                               ({"expected_boot": "earlier-boot"}, "monotonic_boot_changed")):
            with self.subTest(reason=reason, limits=limits):
                report = self.assess(**limits)
                self.assertEqual(report["decision"], "REFUSE_NEXT_BATCH")
                self.assertEqual(report["checkpoint"], "certified-h7")
                self.assertEqual(report["reasons"], [reason])
        self.assertIsNone(self.assess(expected_boot="earlier-boot")["remaining_ns"])
        self.assertEqual(self.assess(available_blocks=40, available_inodes=7)["decision"], "RESOURCE_CHECK_PASS")

    @unittest.skipUnless(hasattr(os, "statvfs") and Path("/proc/sys/kernel/random/boot_id").is_file(),
                         "Linux monotonic boot and real filesystem evidence")
    def test_refusal_receipt_does_not_replace_earlier_checkpoint_evidence(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            receipt = root / "refusal.json"
            space = os.statvfs(root)
            free_bytes = space.f_bavail * space.f_frsize
            argv = [str(root), "--deadline-ns", str(time.monotonic_ns() + 10**11),
                    "--boot-sha256", guard.boot_commitment(), "--minimum-free-bytes", str(free_bytes + 10**7),
                    "--minimum-free-inodes", "0", "--next-batch-bytes", "32768", "--next-batch-inodes", "2",
                    "--next-batch-ns", "1000000", "--checkpoint", "verified-h7", "--receipt", str(receipt)]
            with redirect_stdout(StringIO()) as printed:
                self.assertEqual(guard.main(argv), 2)
            recorded = receipt.read_bytes()
            report = json.loads(recorded)
            self.assertEqual(report, json.loads(printed.getvalue()))
            self.assertEqual(report["reasons"], ["free_bytes_reserve"])
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as duplicate:
                guard.main(argv)
            self.assertEqual(duplicate.exception.code, 1)
            self.assertEqual(receipt.read_bytes(), recorded)


if __name__ == "__main__":
    unittest.main()
