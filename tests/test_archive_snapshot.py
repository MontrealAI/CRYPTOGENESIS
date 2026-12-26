"""Exercise v1 framing independently from the real signatures in test_history_renewal."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis import archive, codec
from cryptogenesis.archive import ArchivePin, NodeError
from cryptogenesis import test_recovery


class Framing:
    def __init__(self, genesis, crypto=None):
        self.chain_id = genesis["chain"]
        self.height = 0
        self.tip = "genesis"

    def commit(self, item):
        if item != {"next": self.height + 1}:
            raise ValueError("discontinuous")
        self.height += 1
        self.tip = str(self.height)


class TestSnapshot(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path = Path(root.name)/"v1"
        self.genesis = {"chain": "a"}
        self.blocks = [{"next": i} for i in range(1, 4)]
        archive.write_archive(self.path, self.genesis, self.blocks, ledger_type=Framing)
        raw = self.path.read_bytes()
        self.pin = ArchivePin(sha256(raw).hexdigest(), len(raw), 3)

    def read(self, pin, **kw):
        return archive.verify_archive(self.path, ledger_type=Framing, snapshot=pin, **kw)

    def test_pinned_reconstruction(self):
        target = self.path.with_name("new")
        archive.write_archive(target, self.genesis, iter(self.blocks), snapshot=self.pin, ledger_type=Framing)
        self.assertEqual(target.read_bytes(), self.path.read_bytes())
        self.assertEqual(self.read(self.pin, expected_tip="3").height, 3)
        with self.assertRaises(NodeError):
            archive.write_archive(target, self.genesis, self.blocks, snapshot=self.pin, ledger_type=Framing)

    def test_no_unapproved_input(self):
        for values in (("b"*64, True, 1), ("0"*64, 3, 1), ("F"*64, 3, 1),
                       ("a"*64, 2**63, 1), ("a"*64, 3, 2), ("a"*64, 4, False)):
            with self.subTest(values=values), self.assertRaises(NodeError):
                ArchivePin(*values)
        with self.assertRaises(NodeError):
            self.read({"size": self.pin.size})
        with self.assertRaises(NodeError):
            archive.write_archive(self.path.with_name("out"), self.genesis, iter(self.blocks), ledger_type=Framing)

    def test_exact_snapshot_and_checkpoint(self):
        for row in (dict(digest="1"*64), dict(size=self.pin.size+1), dict(height=2), dict(height=4)):
            with self.subTest(row=row), self.assertRaises(NodeError):
                self.read(replace(self.pin, **row))
        for row in (dict(expected_chain_id="x"), dict(expected_tip="4"),
                    dict(checkpoint=dict(schema=1, chain_id="a", block_id="wrong", height=1))):
            with self.subTest(row=row), self.assertRaises(NodeError):
                self.read(self.pin, **row)

    def test_unapproved_output_not_published(self):
        for row in (dict(digest="1"*64), dict(height=2), dict(size=self.pin.size-1)):
            path = self.path.with_name("out")
            with self.subTest(row=row), self.assertRaises(NodeError):
                archive.write_archive(path, self.genesis, iter(self.blocks), ledger_type=Framing,
                                      snapshot=replace(self.pin, **row))
            self.assertFalse(path.exists())

    def test_changed_records_still_replayed(self):
        raw = self.path.read_bytes()
        for change in (raw.replace(b'"next":2', b'"next":1'), raw+b"\n", raw[:-1],
                       raw.replace(b'"height":3', b'"height":2')):
            self.path.write_bytes(change)
            with self.assertRaises(ValueError):
                self.read(ArchivePin(sha256(change).hexdigest(), len(change), 3))

    def test_growth_above_default_count_requires_pin(self):
        n = 10001
        raw = self.path.read_bytes().splitlines(keepends=True)[0]
        raw += b"".join(codec.canonical({"next": i}) + b"\n" for i in range(1, n+1))
        raw += codec.canonical(dict(format="cryptogenesis.archive.end.v1", chain_id="a",
                                    height=n, tip=str(n)))+b"\n"
        self.path.write_bytes(raw)
        with self.assertRaisesRegex(NodeError, "block verification budget"):
            self.read(None)
        self.assertEqual(self.read(ArchivePin(sha256(raw).hexdigest(), len(raw), n)).height, n)

    def test_failed_cold_readback_cannot_publish(self):
        for n, reply in enumerate((b'{"height":4,"metrics":{}}', b'{"height":3,"metrics":{}}')):
            dest = self.path.with_name("restore"+str(n))
            with patch.object(test_recovery, "_replay", return_value=({"height": 3}, None)), \
                 patch.object(test_recovery.subprocess, "run") as run:
                run.return_value.stdout = reply
                run.return_value.returncode = n
                with self.assertRaises(ValueError):
                    test_recovery.recover("transfers", self.path.parent, self.path, "a"*64, restore=dest)
            self.assertFalse((dest/"verified").exists())


class TestDeferredPrefix(unittest.TestCase):
    def test_preapproved_absence_is_distinct_from_settlement(self):
        m = {"deferred": "1"*64}
        self.assertEqual(test_recovery._deferred(m, m["deferred"], 0), "absent from verified prefix")
        self.assertEqual(test_recovery._deferred(m, None, 1280), "settled")
        with self.assertRaisesRegex(ValueError, "missing deferred settlement"):
            test_recovery._deferred(m, None, 0)
        with self.assertRaisesRegex(ValueError, "already settled"):
            test_recovery._deferred(m, m["deferred"], 1280)

    def test_unknown_or_wrong_envelope_never_counted(self):
        for manifest in ({}, {"deferred": "2"*64}, {"deferred": "X"}, {"deferred": None}):
            with self.subTest(manifest=manifest), self.assertRaises(ValueError):
                test_recovery._deferred(manifest, "1"*64, 0)
        with self.assertRaisesRegex(ValueError, "requires transfers"):
            test_recovery.recover("seals", None, None, None, cold=True, expect_unsettled="1"*64)
