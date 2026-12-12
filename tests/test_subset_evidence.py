"""Round-trip public multi-subset inventory, including split pairs and corrupt inputs."""
from pathlib import Path
import json
import sys
from unittest import TestCase

from tests import test_public_retention_profile as fixtures
from qualification import public_retention_profile as profile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/scale_test"))
import subset_evidence as store
import subset_replay as readback


class TransportTests(TestCase):
    setUp = fixtures.RetentionProfileTests.setUp
    measure = fixtures.RetentionProfileTests.measure

    def capture(self, width=16384):
        (self.root / "genesis.json").write_text("{}")
        (self.pool / "unrelated").write_text("exclude this")
        with store.capture_adapter(width), profile.capture(self.peers):
            pass
        self.folder = self.root / store.FOLDER
        self.index = self.folder / "manifest.json"
        self.pin = store.digest(self.index)
        self.target = self.root / "fresh"

    def test_complete_restore(self):
        self.capture()
        parsed = json.loads(self.index.read_bytes())
        self.assertGreater(len(parsed["segments"]), 2)
        self.assertEqual(parsed["bytes"], self.reserved)
        self.assertEqual(sum(x[0] for x in parsed["segments"]), self.reserved)
        before = self.measure()
        self.assertEqual(before["checkpoints"][1][1], 2)
        readback.restore(self.root, self.pin, self.target)
        self.assertFalse((self.target/"unrelated").exists())
        self.assertEqual(before, profile.measure(self.target, "TEST", self.cuts, self.limit))
        for source in self.pool.rglob("*"):
            if source.suffix in (".pairs", ".bin"):
                self.assertEqual(source.read_bytes(), (self.target/source.relative_to(self.pool)).read_bytes())
        with self.assertRaises(FileExistsError):
            readback.restore(self.root, self.pin, self.target)

    def test_bad_transport(self):
        self.capture()
        first, second = sorted(self.folder.glob("*.bin"))[:2]
        original = first.read_bytes()
        for replacement in (original[:-1], second.read_bytes(), bytes(len(original))):
            first.write_bytes(replacement)
            with self.assertRaises(ValueError):
                readback.restore(self.root, self.pin, self.target)
        first.unlink()
        with self.assertRaises(ValueError):
            readback.restore(self.root, self.pin, self.target)
        first.symlink_to(second)
        with self.assertRaises(ValueError):
            readback.restore(self.root, self.pin, self.target)

    def test_pins(self):
        self.capture(self.reserved)
        self.assertEqual(len(json.loads(self.index.read_bytes())["segments"]), 1)
        with self.assertRaises(ValueError):
            readback.restore(self.root, "0"*64, self.target)
        audit = self.root/"public-retention.json"
        audit.write_bytes(audit.read_bytes()+b" ")
        with self.assertRaises(ValueError):
            readback.restore(self.root, self.pin, self.target)

    def test_interrupted_kept_separate(self):
        (self.root / "genesis.json").write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "original"), store.capture_adapter(), profile.capture(self.peers):
            raise RuntimeError("original")
        path = self.root/store.FOLDER/"manifest.json"
        self.assertFalse(json.loads(path.read_bytes())["complete"])
        with self.assertRaises(ValueError):
            readback.restore(self.root, store.digest(path), self.root/"fresh")

    def test_rehashed_duplicate_and_omission(self):
        self.capture()
        raw = self.index.read_bytes()
        for op in ("duplicate", "omission", "reorder", "unknown"):
            doc = json.loads(raw)
            rows = doc["objects"]
            if op == "duplicate":
                rows[-1] = rows[-2]
            elif op == "omission":
                rows.pop()
            elif op == "reorder":
                rows.reverse()
            else:
                rows[0][0] = "other/" + "0"*64
            self.index.write_bytes(store.canonical(doc))
            with self.assertRaises(ValueError):
                readback.restore(self.root, store.digest(self.index), self.root/op)
