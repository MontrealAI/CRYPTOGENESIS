"""Retain all bytes of overlapping native TEST seals at the original wire identity."""
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from shutil import rmtree
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError
from qualification import proof_components as proofs
from qualification.shared_proof_reservation import SharedProofReservation


def vote(n):
    return {suite: b64encode(bytes([n]) * count).decode("ascii")
            for suite, count in zip(proofs.SUITES, proofs.WIDTHS, strict=True)}


class SharedLayoutTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pool = self.root / "public"
        self.pool.mkdir()
        self.scope = {"chain_id": "test-chain", "height": 8, "parent": "tip"}
        self.packets = [{"votes": [vote(i) for i in range(start, start + 17)]} for start in (0, 1)]
        self.proofs = [proofs.prepare(packet, "seal", self.scope) for packet in self.packets]
        self.capacity = 18 * proofs.PAIR_BYTES + 2 * 16 * 32 + sum(
            len(canonical(p.manifest)) + 1 for p in self.proofs)

    def test_concurrent_subsets_and_cold_replay_without_pool(self):
        SharedProofReservation.create(self.pool, self.capacity)

        def publish(i):
            with closing(SharedProofReservation(self.pool, self.capacity)) as budget:
                budget.publish(self.root / str(i), self.proofs[i % 2])

        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(publish, range(8)))
        with closing(SharedProofReservation(self.pool, self.capacity)) as budget:
            self.assertEqual(budget.database.execute("SELECT reserved FROM budget").fetchone(), (self.capacity,))
        # Measure real distinct retained content, counting each hard-linked file once.
        sizes = {path.stat().st_ino: path.stat().st_size for path in self.root.rglob("*")
                 if path.is_file() and ".sqlite3" not in path.name}
        self.assertEqual(sum(sizes.values()), self.capacity)
        self.assertLess(self.capacity, sum(p.wire_bytes + 1 for p in self.proofs))
        for prepared in self.proofs:
            for key, page in prepared.pages.items():
                self.assertEqual(proofs.read_page(self.pool, key, proofs.PAGE_BYTES), page)
        rmtree(self.pool)
        for i in range(8):
            path = self.root / str(i)
            self.assertEqual((path / "manifest.json").read_bytes(), canonical(self.proofs[i % 2].manifest) + b"\n")
            self.assertEqual(proofs.load(path, "seal", self.scope), self.packets[i % 2])

    def test_index_bytes_count_before_publication_and_failed_reservation_rolls_back(self):
        capacity = self.capacity - 1
        SharedProofReservation.create(self.pool, capacity)
        with closing(SharedProofReservation(self.pool, capacity)) as budget:
            budget.publish(self.root / "first", self.proofs[0])
            before = budget.database.execute("SELECT reserved FROM budget").fetchone()
            with self.assertRaisesRegex(LedgerError, "reservation exhausted"):
                budget.publish(self.root / "second", self.proofs[1])
            self.assertEqual(budget.database.execute("SELECT reserved FROM budget").fetchone(), before)
        self.assertFalse((self.root / "second").exists())

    def test_reopen_after_reserve_before_publication(self):
        SharedProofReservation.create(self.pool, self.capacity)
        with closing(SharedProofReservation(self.pool, self.capacity)) as budget:
            with patch.object(proofs, "_publish", side_effect=OSError("interruption")):
                with self.assertRaises(OSError):
                    budget.publish(self.root / "first", self.proofs[0])
        with closing(SharedProofReservation(self.pool, self.capacity)) as budget:
            budget.publish(self.root / "first", self.proofs[0])
            budget.publish(self.root / "second", self.proofs[1])
        self.assertEqual(proofs.load(self.root / "first", "seal", self.scope), self.packets[0])

    def test_corrupt_or_missing_pair_and_invalid_index_are_not_accepted(self):
        SharedProofReservation.create(self.pool, self.capacity)
        target = self.root / "local"
        with closing(SharedProofReservation(self.pool, self.capacity)) as budget:
            budget.publish(target, self.proofs[0])
        key = self.proofs[0].manifest["parts"][0]["id"]
        index = target / "parts" / (key + ".pairs")
        raw = index.read_bytes()
        for bad in [raw[:32], raw[32:] + raw[:32], raw + raw[:32], raw[:-1]]:
            index.write_bytes(bad)
            with self.assertRaises((ValueError, LedgerError)):
                proofs.load(target, "seal", self.scope)
        index.write_bytes(raw)
        pair = target / "parts" / (raw[:32].hex() + ".bin")
        pair.unlink()
        with self.assertRaises(FileNotFoundError):
            proofs.load(target, "seal", self.scope)
        pair.write_bytes(b"x" * proofs.PAIR_BYTES)
        with self.assertRaisesRegex(LedgerError, "corrupt"):
            proofs.load(target, "seal", self.scope)

    def test_legacy_full_page_is_unchanged(self):
        target = self.root / "legacy"
        proofs.publish(target, self.proofs[0], public_pool=self.pool)
        for key, raw in self.proofs[0].pages.items():
            self.assertEqual((target / "parts" / (key + ".bin")).read_bytes(), raw)
        self.assertEqual(proofs.load(target, "seal", self.scope), self.packets[0])
