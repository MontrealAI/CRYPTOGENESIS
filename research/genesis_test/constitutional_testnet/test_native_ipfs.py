"""Input selection and fail-closed tests. The separate Kubo drill tests the transport."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import native_ipfs as transfer


class SnapshotBoundary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.package = self.root / "out"
        self.source = self.root / "fixture"
        self.retained = self.source / "retained"
        self.evidence = self.retained / "evidence"
        self.evidence.mkdir(parents=True)
        self.cursor = "1" * 96 + ":" + "2" * 96
        self.link = self.evidence / (self.cursor.replace(":", "-") + ".json")
        self.link.write_text(json.dumps({"prior_evidence": None}))
        (self.source / "seals.jsonl").write_bytes(b"data\n")
        self.pin(self.cursor)

    def pin(self, cursor):
        trust = self.retained / "trust.json"
        trust.write_text(json.dumps(dict(evidence_digest=cursor)))
        data = dict(sha256=transfer.sha(self.source / "seals.jsonl"), trust=transfer.sha(trust),
                    height=2, bytes=5, origin="fixture", receipt="a"*64, chain="one", tip="two", state="three")
        raw = json.dumps(data).encode()
        (self.source / "pins.json").write_bytes(raw)
        self.digest = sha256(raw).hexdigest()

    def snapshot(self):
        return transfer.snapshot(self.source, self.package, self.digest, 5, 2)

    def test_closed_input_list(self):
        (self.source / "private.txt").write_text("unrelated")
        (self.evidence / "extra.json").write_text("unrelated")
        _, files = self.snapshot()
        expected = {"seals.jsonl", "retained/trust.json", str(self.link.relative_to(self.source))}
        self.assertEqual(set(files), expected)
        self.assertEqual({str(f.relative_to(self.package)) for f in self.package.rglob("*") if f.is_file()},
                         expected)

    def test_external_pins(self):
        (self.source / "pins.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "out-of-band"):
            self.snapshot()

    def test_budgets(self):
        for size, height in [(4, 2), (5, 1)]:
            with self.assertRaisesRegex(ValueError, "budget"):
                transfer.snapshot(self.source, self.package, self.digest, size, height)

    def test_same_size_substitution(self):
        (self.source / "seals.jsonl").write_bytes(b"fake\n")
        with self.assertRaisesRegex(ValueError, "archive pin"):
            self.snapshot()

    def test_symlink(self):
        self.link.rename(self.root / "outside")
        self.link.symlink_to(self.root / "outside")
        with self.assertRaisesRegex(ValueError, "linked input"):
            self.snapshot()

    def test_cycle(self):
        self.link.write_text(json.dumps({"prior_evidence": self.cursor}))
        with self.assertRaisesRegex(ValueError, "cycle"):
            self.snapshot()

    def test_witness_path(self):
        self.pin("../outside")
        with self.assertRaisesRegex(ValueError, "bad witness link"):
            self.snapshot()

    def test_existing_output_refused(self):
        self.package.mkdir()
        opts = SimpleNamespace(runtime=self.root, output=self.package, timeout=5, max_bytes=5, max_blocks=2,
                               cpu_seconds=5, memory_mib=64)
        with self.assertRaises(FileExistsError):
            transfer.run(opts)


if __name__ == "__main__":
    unittest.main()
