"""Data-only tests. Certification and wallet behavior require the separate rehearsal."""
from types import SimpleNamespace
from unittest import TestCase

from cryptogenesis.ledger import block_id
from sovereign_compute import prague_state_intent
from .guard import _PinnedView, _spent, certified_fees


def block(height, parent, actor, fee, kind="compute", **extra):
    tx = dict(kind=kind, actor=actor, payload=dict(fee=fee, **extra))
    return {"body": dict(height=height, parent_hash=parent, chain_id="test",
                         transactions=[{"body": tx}])}


class Prefix(TestCase):
    def setUp(self):
        self.blocks = []
        self.tip = "test"
        for i, (actor, fee, kind) in enumerate([
                ("A", 13, "compute"), ("B", 7, "compute"),
                ("A", 17, "transfer"), ("A", 19, "compute")], 1):
            self.blocks.append(block(i, self.tip, actor, fee, kind))
            self.tip = block_id(self.blocks[-1]["body"])

    def test_actor_scope(self):
        self.assertEqual(_spent(self.blocks, "A", "test", 4, self.tip), 32)
        self.assertEqual(_spent(self.blocks, "B", "test", 4, self.tip), 7)

    def test_missing_block(self):
        with self.assertRaisesRegex(ValueError, "ARCHIVE_REQUIRED"):
            _spent(self.blocks[1:], "A", "test", 4, self.tip)

    def test_discontinuity(self):
        self.blocks[1] = block(2, "test", "A", 2)
        with self.assertRaisesRegex(ValueError, "DISCONTINUOUS_ARCHIVE"):
            _spent(self.blocks, "A", "test", 4, self.tip)

    def test_terminal_pin(self):
        with self.assertRaisesRegex(ValueError, "ARCHIVE_TIP_MISMATCH"):
            _spent(self.blocks, "A", "test", 4, "other")

    def test_unsupported_fee(self):
        for value, extra in [(-1, {}), (False, {}), (1, {"fee_sponsor": {}})]:
            first = block(1, "test", "A", value, **extra)
            with self.assertRaisesRegex(ValueError, "UNSUPPORTED_FEE"):
                _spent([first], "A", "test", 1, block_id(first["body"]))

    def test_metered_fee_requires_separate_review(self):
        first = block(1, "test", "A", 4, input={"runtime": prague_state_intent.PROFILE})
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_FEE"):
            _spent([first], "A", "test", 1, block_id(first["body"]))

    def test_sponsoring_someone_else_requires_separate_review(self):
        first = block(1, "test", "B", 4, fee_sponsor={"account": "A"})
        with self.assertRaisesRegex(ValueError, "UNSUPPORTED_FEE"):
            _spent([first], "A", "test", 1, block_id(first["body"]))

    def test_no_checkpoint_only_fallback(self):
        with self.assertRaisesRegex(ValueError, "ARCHIVE_REQUIRED"):
            certified_fees(None, "A", head={})

    def test_head_changed(self):
        source = SimpleNamespace(ledger=object())
        view = _PinnedView(source, source.ledger)
        self.assertIs(view.ledger(), source.ledger)
        source.ledger = object()
        with self.assertRaisesRegex(ValueError, "HEAD_CHANGED"):
            view.ledger()
