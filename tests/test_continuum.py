"""Replay continuity and execution controls for the offline research worker."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from cryptogenesis import continuum, source_monitor
from cryptogenesis.public_observations import PUBLIC_SOURCES
from cryptogenesis.research_storage import sha256


FIXTURES = Path(__file__).parent / "fixtures" / "historical"
UNAVAILABLE = {"status": "unavailable", "error": "fixture outage"}


def response(content):
    return {"status": "observed", "sha256": sha256(content), "bytes": len(content)}


def observe(observer, changed):
    values = {PUBLIC_SOURCES[name]: value for name, value in changed.items()}
    return source_monitor.poll(observer, fetch=lambda url: response(values.get(url, b"baseline")))


class ContinuumTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.observer = Path(temp.name) / "observer"
        self.state = Path(temp.name) / "research"

    def advance(self, **options):
        return continuum.advance(self.observer, self.state, **options)

    def test_chronological_replay_after_outage_and_worker_restart(self):
        first = observe(self.observer, {})
        self.assertEqual(self.advance()["completed_observation"], first["observation"])
        unavailable = source_monitor.poll(self.observer, fetch=lambda _: UNAVAILABLE)
        first_change = observe(self.observer, {"nist_pq_signatures_round_3": b"reserve revision"})
        second_change = observe(self.observer, {"nist_pq_signatures_round_3": b"reserve revision",
                                                "ietf_scitt_mmr_receipts": b"witness revision"})
        cursor_bytes = (self.observer / "cursor.json").read_bytes()
        step = self.advance()
        self.assertEqual(step["completed_observation"], first_change["observation"])
        self.assertTrue(step["backlog"])
        review = continuum.show_cycle(self.state, step["new_cycle"])
        self.assertEqual(review["advisory_receipt"], first_change["advisory"])
        self.assertEqual(set(review["missions"]), {"portfolio-bounds"})
        self.assertEqual(len(review["missions"]["portfolio-bounds"]["objectives"]), 2)
        self.assertEqual(review["missions"]["portfolio-bounds"]["status"], "passed")
        self.assertEqual(first_change["previous_observation"], unavailable["observation"])

        command = [sys.executable, "-m", "cryptogenesis.continuum", "--state", str(self.state)]
        replay = subprocess.check_output([*command, "--observer-state", str(self.observer)], timeout=10)
        next_step = json.loads(replay)
        self.assertEqual(next_step["completed_observation"], second_change["observation"])
        next_cycle = next_step["new_cycle"]
        review = json.loads(subprocess.check_output([*command, "--show-cycle", next_cycle], timeout=10))
        self.assertEqual(review["previous_cycle"], step["new_cycle"])
        self.assertEqual(set(review["missions"]), {"witness-bounds"})
        self.assertEqual(review["missions"]["witness-bounds"]["status"], "passed")
        self.assertFalse(review["approval_authority"])
        self.assertFalse(review["missions"]["witness-bounds"]["evidence"]["operator_independence_verified"])
        self.assertEqual((self.observer / "cursor.json").read_bytes(), cursor_bytes)
        self.assertEqual(self.advance()["status"], "idle")

    def test_bounded_backlog_keeps_a_frozen_head_until_consumed(self):
        first = observe(self.observer, {})
        self.advance()
        remaining = [observe(self.observer, {}) for _ in range(6)]
        with patch.object(continuum, "SEGMENT_LIMIT", 2):
            self.assertEqual(self.advance()["status"], "scanning")
            late = observe(self.observer, {"nist_pq_signatures_round_3": b"late revision"})
            second = self.advance()
            self.assertEqual(second["status"], "scanning")
            self.assertEqual(second["completed_observation"], first["observation"])
            for index in (1, 3, 5):
                progress = self.advance()
                self.assertEqual(progress["consumed_observations"], 2)
                self.assertEqual(progress["completed_observation"], remaining[index]["observation"])
                self.assertIsNone(progress["new_cycle"])
            progress = self.advance()
            self.assertEqual(progress["completed_observation"], late["observation"])
            self.assertEqual(progress["status"], "dispatched")
            self.assertEqual(self.advance()["status"], "idle")

    def test_verifier_mission_replays_actual_pinned_signed_history(self):
        observe(self.observer, {})
        observe(self.observer, {"openssl_35_advisories": b"provider revision"})
        result = self.advance(fixtures=FIXTURES)
        reviewed = continuum.show_cycle(self.state, result["new_cycle"])
        mission = reviewed["missions"]["historical-replay"]
        self.assertEqual(mission["status"], "passed")
        self.assertEqual(mission["evidence"]["verification"]["certified_blocks"], 39)
        self.assertEqual(mission["evidence"]["verification"]["archive_count"], 5)
        self.assertTrue(mission["evidence"]["signature_provider"].startswith("OpenSSL "))

    def test_missing_fixture_blocks_its_mission_and_preserves_other_results(self):
        observe(self.observer, {})
        observe(self.observer, {"openssl_35_advisories": b"provider revision",
                                "nist_pq_signatures_round_3": b"reserve revision"})
        step = self.advance(fixtures=self.state / "missing-fixtures")
        review = continuum.show_cycle(self.state, step["new_cycle"])
        self.assertEqual(review["missions"]["historical-replay"]["status"], "blocked")
        self.assertEqual(review["missions"]["portfolio-bounds"]["status"], "passed")
        self.assertFalse(review["approval_authority"])

    def test_restart_after_retention_before_cursor_commit_is_idempotent(self):
        observe(self.observer, {})
        self.advance()
        observe(self.observer, {"nist_pq_signatures_round_3": b"reserve revision"})
        custodian = source_monitor.save_cursor

        def interrupted(state, cursor):
            if state == self.state and cursor["cycle"] is not None:
                raise OSError("fixture interruption before cursor commit")
            custodian(state, cursor)

        with patch.object(source_monitor, "save_cursor", side_effect=interrupted):
            with self.assertRaisesRegex(OSError, "fixture interruption"):
                self.advance()
        kept, = (self.state / "cycles").glob("*.json")
        after = self.advance()
        self.assertEqual(after["new_cycle"], kept.stem)
        self.assertEqual(list((self.state / "cycles").glob("*.json")), [kept])
        self.assertEqual(self.advance()["status"], "idle")

    def test_refuses_corrupt_inputs_and_overlap_with_observer(self):
        observe(self.observer, {})
        first = self.advance()
        after = observe(self.observer, {"nist_pq_signatures_round_3": b"reserve revision"})
        record = self.observer / "source-observations" / (after["observation"] + ".json")
        record.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "content verification"):
            self.advance()
        self.assertEqual(continuum._cursor(self.state)["observation"], first["completed_observation"])
        with self.assertRaisesRegex(ValueError, "separate observer"):
            continuum.advance(self.observer, self.observer / "worker")
        self.assertFalse((self.state / "cycles").exists())


if __name__ == "__main__":
    unittest.main()
