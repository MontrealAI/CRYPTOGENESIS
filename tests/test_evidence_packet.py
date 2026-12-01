"""Exercise the public evidence packet entry points and their publication boundary."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification import evidence_packet, hosted_archive


class EvidencePacketTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        payloads = {1: b"retained archive bytes", 2: b"unrelated archive bytes"}
        rows = [{"id": i, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "name": str(i)}
                for i, raw in payloads.items()]
        for i, raw in payloads.items():
            (self.root / f"{i}.zip").write_bytes(raw)
        self.spec = self.root / "inventory.json"
        content = {"schema": "cryptogenesis.hosted-archive.v1", "repository": hosted_archive.REPOSITORY,
                   "runs": [{"name": "test", "source": "0" * 40, "attempt": 1, "run": 1, "artifacts": rows}]}
        self.spec.write_text(json.dumps(content))
        self.pin = hashlib.sha256(self.spec.read_bytes()).hexdigest()
        self.vault = self.root / "parent.zip"
        self.output = self.root / "selection.zip"
        hosted_archive.package(self.spec, self.root, self.vault)

    def pack(self, ids, budget=5000):
        return evidence_packet.assemble(self.spec, self.pin, self.vault, ids, budget, self.output)

    def test_scope_is_exact_and_packet_reproduces(self):
        first = self.pack([2])
        second = evidence_packet.assemble(self.spec, self.pin, self.vault, [2], 5000, self.root / "again.zip")
        self.assertEqual(first, second)
        self.assertEqual(evidence_packet.verify(self.spec, self.pin, self.output, [2])["artifacts"], 1)
        with self.assertRaisesRegex(ValueError, "archive member"):
            evidence_packet.verify(self.spec, self.pin, self.output, [1])

    def test_failed_budget_and_wrong_parent_cannot_publish(self):
        with self.assertRaisesRegex(ValueError, "budget"):
            self.pack([1], 100)
        with self.assertRaisesRegex(ValueError, "independent commitment"):
            evidence_packet.assemble(self.spec, "0" * 64, self.vault, [1], 5000, self.output)
        with self.assertRaisesRegex(ValueError, "distinct artifact IDs"):
            self.pack([1, 1])
        self.assertFalse(self.output.exists())

    def test_qualified_output_is_immutable_on_retry(self):
        self.pack([1])
        original = self.output.read_bytes()
        with self.assertRaises(FileExistsError):
            self.pack([2])
        self.assertEqual(self.output.read_bytes(), original)
