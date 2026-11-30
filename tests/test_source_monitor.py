"""Durable source cursor and least-authority observer tests."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cryptogenesis import public_observations, source_monitor

FIRST = {"status": "observed", "sha256": "a" * 64, "bytes": 15}
CHANGED = {"status": "observed", "sha256": "b" * 64, "bytes": 19}
UNAVAILABLE = {"status": "unavailable", "error": "test connectivity fault"}


class SourceMonitorTests(unittest.TestCase):
    def test_source_version_changes_survive_an_outage_and_restart(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            first = source_monitor.poll(root, fetch=lambda _: FIRST)
            failed = source_monitor.poll(root, fetch=lambda _: UNAVAILABLE)
            self.assertEqual(failed["status"], "all-sources-unavailable")
            self.assertEqual(failed["previous_observation"], first["observation"])
            target = public_observations.PUBLIC_SOURCES["nist_fips_204"]
            resumed = source_monitor.poll(root, fetch=lambda url: CHANGED if url == target else FIRST)
            self.assertEqual(resumed["source_outcomes"]["nist_fips_204"], "review_source_change")
            advisory = source_monitor.retained(root / "advisories", resumed["advisory"])
            changed = advisory["changed_sources"]["nist_fips_204"]
            self.assertEqual(changed["prior_successful_receipt"], first["observation"])
            self.assertEqual(changed["previous_sha256"], "a" * 64)
            self.assertFalse(advisory["approval_authority"])
            self.assertIn(resumed["observation"], advisory["reproduce"])
            cursor = source_monitor.load_cursor(root)
            self.assertEqual(cursor["observation"], resumed["observation"])
            self.assertEqual(cursor["latest_advisory"], resumed["advisory"])
            with self.assertRaisesRegex(ValueError, "cannot be reset"):
                source_monitor.poll(root, initial_receipt=first["observation"], fetch=lambda _: FIRST)

    def test_inconsistent_cursor_fails_before_polling(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            first = source_monitor.poll(root, fetch=lambda _: FIRST)
            file = root / "source-observations" / (first["observation"] + ".json")
            file.write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "content verification"):
                source_monitor.poll(root, fetch=lambda _: self.fail("poll ran with a bad cursor"))

    def test_an_overlapping_process_cannot_advance_cursor(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            with source_monitor.lock(root):
                second = subprocess.run([sys.executable, "-m", "cryptogenesis.source_monitor", "--state", work],
                                        check=True, capture_output=True, text=True, timeout=5)
                self.assertEqual(json.loads(second.stdout), {"status": "already-running"})
                self.assertFalse((root / "cursor.json").exists())


if __name__ == "__main__":
    unittest.main()
