import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from cryptogenesis import continuum, source_monitor
from qualification import frontier_journal as journal


class FrontierJournalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root / "state"
        for part in ("observer", "worker"):
            (self.state / part).mkdir(mode=0o700, parents=True)
        source_monitor.poll(self.state / "observer", fetch=lambda _: {"status": "unavailable", "error": "offline"})
        continuum.advance(self.state / "observer", self.state / "worker")
        self.archive = self.root / "journal.zip"
        self.receipt = journal.pack(self.state, self.archive)

    def test_detached_restore_resumes_without_reprocessing(self):
        dest = self.root / "restored"
        self.assertEqual(self.receipt, journal.restore(self.archive, dest, self.receipt["archive_sha256"]))
        self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
        result = continuum.advance(dest / "observer", dest / "worker")
        self.assertIsNone(result["new_cycle"])
        self.assertEqual(result["consumed_observations"], 0)
        with self.assertRaisesRegex(ValueError, "fresh path"):
            journal.restore(self.archive, dest, self.receipt["archive_sha256"])

    def test_rejects_wrong_pin_extra_file_and_invalid_checkpoint_without_creating_output(self):
        dest = self.root / "restored"
        with self.assertRaisesRegex(ValueError, "external archive"):
            journal.restore(self.archive, dest, "0" * 64)
        with zipfile.ZipFile(self.archive, "a") as z:
            z.writestr("observer/../foreign", "bad")
        with self.assertRaises(ValueError):
            journal.restore(self.archive, dest, journal.archive_hash(self.archive))
        self.assertFalse(dest.exists())
        (self.state / "observer" / "cursor.json").write_text(json.dumps({"foreign": True}))
        before = journal.archive_hash(self.archive)
        with self.assertRaises(ValueError):
            journal.pack(self.state, self.archive)
        self.assertEqual(journal.archive_hash(self.archive), before)

    def test_snapshot_cannot_replace_the_live_cursor(self):
        with self.assertRaisesRegex(ValueError, "outside both"):
            journal.pack(self.state, self.state / "observer" / "cursor.json")
