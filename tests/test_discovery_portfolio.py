from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from qualification.discovery_portfolio import example, record, replay, rehearse


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

    def test_adverse_correction_replays_and_preserves_original(self):
        run = rehearse(self.path)
        self.assertEqual(run, rehearse(self.path))
        before, after = run["before"], run["after"]
        self.assertEqual(before["recommendation"], "experiment")
        self.assertEqual(before["queue"][0]["increment"], "18")
        self.assertEqual(before["queue"][1]["increment"], "-1")
        self.assertEqual(after["recommendation"], "stop")
        self.assertIsNone(after["next_question"])
        self.assertEqual(after["invalidated"], ["licence", "pilot"])
        self.assertEqual(replay(self.path), after)
        self.assertEqual([x[1] for x in replay(self.path, history=True)], [before, after])

    def test_no_silent_deletion_or_stale_change(self):
        request = example()
        previous = record(self.path, request)["head"]
        request["budget"] = 1
        with self.assertRaises(ValueError):
            record(self.path, request)
        request["previous"] = previous
        updated = record(self.path, request)
        self.assertEqual(updated["recommendation"], "defer")
        request.update(previous=updated["head"], observations=[])
        with self.assertRaises(ValueError):
            record(self.path, request)

    def test_source_grouping_and_budget(self):
        request = example()
        original = request["observations"][0]
        request["observations"].append(original | {"id": "reprint"})
        request["question_limit"] = 1
        result = record(self.path, request)
        self.assertEqual(result["source_counts"], {"licence": 1})
        self.assertEqual(result["recommendation"], "incomplete")

    def test_cycle_and_withdrawal(self):
        request = example()
        request["graph"]["pilot"].append("pilot")
        self.assertEqual(record(self.path, request)["recommendation"], "incomplete")
        request["observations"][0]["finding"] = "withdrawn"
        request["previous"] = replay(self.path)["head"]
        self.assertIn("licence", record(self.path, request)["graph"]["questions"])

    def test_corrupt_journal(self):
        rehearse(self.path)
        with closing(sqlite3.connect(self.path / "research.sqlite3")) as db:
            db.execute("UPDATE events SET head='changed' WHERE seq=1")
            db.commit()
        with self.assertRaises(ValueError):
            replay(self.path)
