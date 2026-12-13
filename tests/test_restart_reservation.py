"""Storage sizing for the keyless TEST restart diagnostic. No campaign credit."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from scripts.scale_test import restart_probe as probe


class RestartSpace(TestCase):
    def reserve(self, count, pairs, *, free=10**11, inodes=10**7, height=None):
        def manifest(path):
            h = int(path.parent.name) if height is None else height
            return {"anchor": {"height": h}, "parts": [{"pairs": pairs}]}

        fs = SimpleNamespace(f_frsize=1, f_bavail=free, f_files=10**7, f_favail=inodes)
        with patch.object(probe.os, "statvfs", return_value=fs), \
             patch.object(probe.wallet, "read_json", side_effect=manifest):
            return probe.reservation(Path("sealed"), count, Path("temporary"))

    def test_full_charge_includes_pair_index_and_manifest(self):
        m = {"anchor": {"height": 1}, "parts": [{"pairs": 2}]}
        self.assertEqual(self.reserve(1, 2)["capacity"],
                         2 * probe.proofs.PAIR_BYTES + 64 + len(probe.canonical(m)) + 1)
        m["parts"][0]["pairs"] = 1
        self.assertEqual(self.reserve(1, 1)["capacity"],
                         probe.proofs.PAIR_BYTES + len(probe.canonical(m)) + 1)

    def test_larger_measured_history_is_allowed(self):
        count = (320 << 20) // (probe.proofs.PAIR_BYTES * probe.proofs.PAGE_PAIRS) + 1
        self.assertGreater(self.reserve(count, probe.proofs.PAGE_PAIRS)["capacity"], 320 << 20)

    def test_shortfalls_and_drift(self):
        r = self.reserve(1, 2)
        enough = (r["with_margin_bytes"] * 100 + 90) // 91
        for free in (enough, enough+1, enough+100000):
            self.assertEqual(self.reserve(1, 2, free=free)["capacity"], r["capacity"])
        with self.assertRaisesRegex(ValueError, "short by 1 bytes"):
            self.reserve(1, 2, free=enough-1)
        with self.assertRaisesRegex(ValueError, "1 inodes"):
            self.reserve(1, 2, inodes=r["objects_upper"]+1)

    def test_require_valid_geometry(self):
        for count, pairs in [(0, 1), (1, -1), (1, True), (1, probe.proofs.PAGE_PAIRS+1)]:
            with self.assertRaises(ValueError):
                self.reserve(count, pairs)
        with self.assertRaisesRegex(ValueError, "wrong TEST prefix"):
            self.reserve(2, 1, height=1)
