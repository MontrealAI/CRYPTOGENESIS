"""Replay adverse controls against the retained, real PQ-certified four-peer run."""

import json
from hashlib import sha256
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import LedgerError

from stress_probe import verify


HERE = Path(__file__).parent


class RetainedRunTest(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory())) / "evidence"
        public = HERE / "run02"
        terminal = json.loads((HERE / "RUN02.stdout").read_text().splitlines()[-1])
        self.plan = terminal["plan_sha256"]
        self.journal = terminal["journal_sha256"]
        self.reference = terminal["result"]
        copytree(public, self.directory)
        self.events = self.directory / "observations.jsonl"
        self.rows = [loads(line) for line in self.events.read_bytes().splitlines()]

    def write_rows(self, rows):
        data = b"".join(canonical(row) + b"\n" for row in rows)
        self.events.write_bytes(data)
        return sha256(data).hexdigest()

    def change_plan(self, **changes):
        path = self.directory / "plan.json"
        data = canonical({**loads(path.read_bytes()), **changes})
        path.write_bytes(data)
        return sha256(data).hexdigest()

    def test_replays_actual_four_peer_run_and_preserves_adverse_verdict(self):
        result = verify(self.directory, self.plan, self.journal)
        self.assertEqual(result, self.reference)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["finalized_height"], 3)
        self.assertEqual(result["samples"], 5)
        self.assertTrue(result["checks"]["finalized_blocks"])
        self.assertFalse(result["checks"]["sampling_gap"])
        self.assertFalse(result["checks"]["finality_gap"])

    def test_posthoc_looser_plan_rejected_at_original_pin(self):
        self.change_plan(max_sample_gap_ns=90 * 10**9, max_finality_gap_ns=90 * 10**9)
        with self.assertRaisesRegex(LedgerError, "plan differs"):
            verify(self.directory, self.plan, self.journal)

    def test_truncated_journal_cannot_substitute_under_original_pin(self):
        self.write_rows(self.rows[:-1])
        with self.assertRaisesRegex(LedgerError, "journal differs"):
            verify(self.directory, self.plan, self.journal)

    def test_omitted_finality_event_refused_even_under_new_journal_commitment(self):
        tampered = self.write_rows([self.rows[0], *self.rows[2:]])
        with self.assertRaisesRegex(LedgerError, "consecutive observed height"):
            verify(self.directory, self.plan, tampered)

    def test_prior_real_certificate_rejected_at_different_height(self):
        peer = next(identity for identity, proof in self.rows[1]["peers"].items() if proof is not None)
        self.rows[2]["peers"][peer] = self.rows[1]["peers"][peer]
        tampered = self.write_rows(self.rows)
        with self.assertRaises(ValueError):
            verify(self.directory, self.plan, tampered)

    def test_changed_peer_roster_refused_under_new_journal_commitment(self):
        del self.rows[2]["peers"][next(iter(self.rows[2]["peers"]))]
        tampered = self.write_rows(self.rows)
        with self.assertRaisesRegex(LedgerError, "registered peer observations"):
            verify(self.directory, self.plan, tampered)

    def test_actual_short_run_refuses_longer_window_and_stricter_gap(self):
        strict_plan = self.change_plan(min_duration_ns=72 * 3600 * 10**9, max_sample_gap_ns=1,
                                       max_finality_gap_ns=1)
        result = verify(self.directory, strict_plan, self.journal)
        self.assertEqual(result["status"], "FAIL")
        for check in ("duration", "sampling_gap", "finality_gap"):
            self.assertFalse(result["checks"][check])

    def test_clock_regression_refused_under_new_journal_commitment(self):
        self.rows[-1]["elapsed_ns"] = self.rows[-2]["elapsed_ns"]
        tampered = self.write_rows(self.rows)
        with self.assertRaisesRegex(LedgerError, "progress monotonically"):
            verify(self.directory, self.plan, tampered)

    def test_tampered_certificate_bytes_refused(self):
        ref = next(s for s in self.rows[1]["peers"].values() if s is not None)
        path = self.directory / "seals" / (ref + ".json")
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(LedgerError, "certificate SHA-256 mismatch"):
            verify(self.directory, self.plan, self.journal)
