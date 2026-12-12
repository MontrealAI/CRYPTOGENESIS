"""Synthetic archive checks only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.scale_test import artifact_groups as groups, ladder_index, public_segments


class GroupTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "public"
        self.parts = self.root / "parts"
        self.target = self.root / "groups"
        self.reader = self.root / "incoming"
        self.source.mkdir()
        (self.source / "sample.bin").write_bytes(bytes(range(256))*125)
        self.index = ladder_index.index(self.source,None)
        self.manifest = public_segments.pack(self.source, self.parts, self.index, 1024)
        self.plan = groups.group(self.parts, self.target, self.index, self.manifest, 17000, 4)
        self.pin = groups.group_pin(self.plan)

    def test_full_grouped_roundtrip(self):
        self.assertLess(len(self.plan["groups"]), self.plan["data_parts"])
        self.assertGreater(len(self.plan["groups"]), 1)
        self.assertTrue(all(len(list(self.target.glob(x["name"]))) == 1 and x["bytes"] <= 17000
                            for x in self.plan["groups"]))
        groups.unpack(self.target,self.reader,self.plan,self.pin)
        destination = self.root / "restored"
        public_segments.restore(self.reader,destination,self.index,self.manifest)
        self.assertEqual(ladder_index.index(destination,self.index), self.index)

    def test_no_slot_or_payload_truncation(self):
        for payload, slots in ((17000,1), (512,500), (False,1), (17000,0)):
            with self.assertRaises(ValueError):
                groups.group(self.parts,self.reader,self.index,self.manifest,payload,slots)
            self.assertFalse(self.reader.exists())

    def test_wrong_expected_pin(self):
        with self.assertRaises(ValueError):
            groups.unpack(self.target,self.reader,self.plan,"0"*64)
        self.assertFalse(self.reader.exists())

    def test_missing_group(self):
        next(self.target.iterdir()).unlink()
        with self.assertRaises(ValueError):
            groups.unpack(self.target,self.reader,self.plan,self.pin)
        self.assertFalse(self.reader.exists())

    def test_changed_bytes(self):
        path = next(self.target.iterdir())
        path.write_bytes(b"?" + path.read_bytes()[1:])
        with self.assertRaises(ValueError):
            groups.unpack(self.target,self.reader,self.plan,self.pin)
        self.assertFalse(self.reader.exists())

    def test_wrong_inventory(self):
        bad = dict(self.plan,inventory="a"*64)
        with self.assertRaises(ValueError):
            groups.unpack(self.target,self.reader,bad,groups.group_pin(bad))
        self.assertFalse(self.reader.exists())

    def test_deterministic(self):
        other = groups.group(self.parts,self.reader,self.index,self.manifest,17000,4)
        self.assertEqual(self.plan, other)
