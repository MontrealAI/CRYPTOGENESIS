import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from qualification import native_trust_watch as watch


def commitment(character):
    return character * 96 + ":" + character * 96


def checkpoint(height):
    return {"height": height, "chain_id": commitment("a"), "block_id": commitment("b" if height == 1 else "c"),
            "state_root": commitment("d" if height == 1 else "e")}


def observation(genesis, seals, pin, previous):
    return {"runtime_profiles": {"evm": f"profile-{pin['height']}"}}, {"kind": "test"}


class NativeTrustWatchTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(tempfile.TemporaryDirectory())
        self.state = Path(scratch) / "state"
        self.first = checkpoint(1)
        self.next = checkpoint(2)

    def observe(self, pin, **options):
        return watch.observe(self.state, "genesis", "seals", pin, **options)

    def test_exact_cursor_and_repeated_pin(self):
        with patch.object(watch, "verify_inventory", side_effect=observation) as replay:
            initial = self.observe(self.first)
            repeated = self.observe(self.first)
            successor = self.observe(self.next, expected_latest=initial["receipt"])
            self.assertEqual(replay.call_count, 2)
        self.assertEqual(repeated["status"], "already-observed")
        self.assertEqual(repeated["receipt"], initial["receipt"])
        self.assertEqual(successor["sections_for_review"], ["runtime_profiles"])
        _, record = watch.current(self.state)
        self.assertEqual(record["previous_receipt"], initial["receipt"])
        self.assertFalse(record["approval_authority"])

    def test_durable_receipt_before_canceled_cursor_publication(self):
        with patch.object(watch, "verify_inventory", side_effect=observation):
            previous = self.observe(self.first)["receipt"]
            with patch.object(watch, "save_cursor", side_effect=OSError("ordinary interrupted publication")):
                with self.assertRaisesRegex(OSError, "interrupted publication"):
                    self.observe(self.next, expected_latest=previous)
            self.assertEqual(watch.current(self.state)[0], previous)
            retained_before = set((self.state / "receipts").iterdir())
            result = self.observe(self.next, expected_latest=previous)
        self.assertEqual(len(retained_before), 2)
        self.assertEqual(set((self.state / "receipts").iterdir()), retained_before)
        self.assertEqual(watch.current(self.state)[0], result["receipt"])

    def test_bad_external_reference_and_budget_leave_cursor_unchanged(self):
        with patch.object(watch, "verify_inventory", side_effect=observation):
            original = self.observe(self.first)["receipt"]
        with patch.object(watch, "verify_inventory", side_effect=AssertionError("unexpected replay")):
            with self.assertRaisesRegex(ValueError, "independently retained receipt"):
                self.observe(self.next, expected_latest="0" * 64)
            with self.assertRaisesRegex(ValueError, "per-run replay budget"):
                self.observe(self.next, replay_budget=1)
            with self.assertRaisesRegex(ValueError, "later checkpoint"):
                self.observe(dict(self.first, state_root=commitment("f")))
        self.assertEqual(watch.current(self.state)[0], original)

    def test_cannot_rewrite_a_verified_receipt(self):
        with patch.object(watch, "verify_inventory", side_effect=observation):
            identity = self.observe(self.first)["receipt"]
        (self.state / "receipts" / f"{identity}.json").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "content verification"):
            watch.read_receipt(self.state, identity)
