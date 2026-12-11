"""An accounting result does not replace replay or a full installed duty trial."""

from base64 import b64encode
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis.wallet import read_json
from qualification import proof_components as proofs, public_retention_profile as profile
from qualification.shared_proof_reservation import SharedProofReservation


def prepared(height, first):
    votes = [{suite: b64encode(bytes([i]) * size).decode("ascii")
              for suite, size in zip(proofs.SUITES, proofs.WIDTHS, strict=True)}
             for i in range(first, first + 3)]
    return proofs.prepare({"votes": votes}, "seal", {"chain_id": "TEST", "height": height})


class RetentionProfileTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pool = self.root / "public"
        self.pool.mkdir()
        self.limit = 1024 * 1024
        SharedProofReservation.create(self.pool, self.limit)
        self.cuts = [{"height": i, "election_epoch": epoch, "checkpoint": {"tip": f"tip-{i}"}}
                     for i, epoch in enumerate([0, 1, 1, 2], 1)]
        self.peers = SimpleNamespace(archive=self.root, public_pool=self.pool,
                                     public_proof_reservation=self.limit,
                                     chain=SimpleNamespace(chain_id="TEST"), receipts=self.cuts)
        self.records = [prepared(1, 0), prepared(2, 1), prepared(2, 2), prepared(3, 2), prepared(4, 3)]
        with closing(SharedProofReservation(self.pool, self.limit)) as db:
            for i, record in enumerate(reversed(self.records)):
                db.publish(self.root / str(i), record)
            db.publish(self.root / "another-copy", self.records[0])
            self.reserved, = db.database.execute("SELECT reserved FROM budget").fetchone()

    def measure(self):
        return profile.measure(self.pool, "TEST", self.cuts, self.limit)

    def test_accounting_matches_same_pages_across_heights_subsets_and_links(self):
        receipt = self.measure()
        manifest_bytes = sum(p.wire_bytes + 1 - sum(map(len, p.pages.values())) for p in self.records)
        self.assertEqual(receipt["legacy_layout_bytes_for_same_manifests"], manifest_bytes + 12 * proofs.PAIR_BYTES)
        self.assertEqual(receipt["reserved_bytes"], manifest_bytes + 6 * proofs.PAIR_BYTES + 4 * 3 * 32)
        self.assertEqual(receipt["reserved_bytes"], self.reserved)
        self.assertEqual(receipt["remaining_bytes"], self.limit - self.reserved)
        self.assertEqual([r[1] for r in receipt["checkpoints"]], [1, 2, 1, 1])
        self.assertEqual(receipt["rotations"], [[2, 4, self.reserved - receipt["checkpoints"][1][-1]]])
        self.assertEqual(receipt["tip"], "tip-4")

    def test_refuse_unrelated_chain_discontinuity_or_wrong_capacity(self):
        with self.assertRaises(ValueError):
            profile.measure(self.pool, "OTHER", self.cuts, self.limit)
        with self.assertRaises(ValueError):
            profile.measure(self.pool, "TEST", self.cuts, self.limit + 1)
        self.cuts[1]["height"] = 3
        with self.assertRaises(ValueError):
            self.measure()

    def test_reject_incomplete_accounting_and_corruption(self):
        with closing(SharedProofReservation(self.pool, self.limit)) as db:
            db.database.execute("UPDATE budget SET reserved=reserved-1")
            with self.assertRaisesRegex(ValueError, "reconcile"):
                self.measure()
            db.database.execute("UPDATE budget SET reserved=reserved+1")
        next(self.pool.glob("*.bin")).write_bytes(b"x" * proofs.PAIR_BYTES)
        with self.assertRaisesRegex(ValueError, "corrupt"):
            self.measure()

    def test_cleanup_precedes_capture_and_original_failure_survives(self):
        with self.assertRaisesRegex(RuntimeError, "operator stopped"):
            with ExitStack() as stack:
                stack.enter_context(profile.capture(self.peers))
                stack.callback(next(self.pool.glob("*.pairs")).unlink)
                raise RuntimeError("operator stopped")
        result = read_json(self.root / "public-retention.json")
        self.assertEqual(result, {"campaign_body_completed": False, "incomplete": "FileNotFoundError"})

    def test_record_complete_and_adverse_consistent_prefix(self):
        with profile.capture(self.peers):
            pass
        target = self.root / "public-retention.json"
        self.assertEqual(read_json(target), {**self.measure(), "campaign_body_completed": True})
        target.unlink()
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with profile.capture(self.peers):
                raise RuntimeError("interrupted")
        self.assertEqual(read_json(target), {**self.measure(), "campaign_body_completed": False})
