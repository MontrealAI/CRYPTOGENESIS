"""Optional public TEST segment transport cannot issue scale or admission credit."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.scale_test import ladder_index, public_segments as segments


class Transport(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.source = self.base / "public"
        self.parts = self.base / "transport"
        self.dest = self.base / "reader"
        self.native = self.source / "stage-2048/native"
        self.native.mkdir(parents=True)
        (self.native / "report.json").write_bytes(bytes(range(256))*63)
        (self.native / "empty.jsonl").touch()
        for i in range(16):
            (self.native / f"{i}.json").write_text(str(i))
        self.pin = ladder_index.index(self.source, None)

    def pack(self):
        self.manifest = segments.pack(self.source, self.parts, self.pin, 1024)

    def read(self):
        return segments.restore(self.parts, self.dest, self.pin, self.manifest)

    def refused(self):
        with self.assertRaises(ValueError):
            self.read()
        self.assertFalse(self.dest.exists())

    def test_full_roundtrip_across_pages_and_files(self):
        self.pack()
        plan = self.read()
        self.assertGreater(plan["inventory_bytes"], 1024)
        self.assertGreater(plan["catalog_pages"], 1)
        self.assertTrue(all(p.stat().st_size <= 1024 for p in self.parts.iterdir()))
        self.assertEqual(ladder_index.index(self.dest, self.pin), self.pin)
        self.assertEqual(ladder_index.inventory(self.dest), ladder_index.inventory(self.source))

    def test_pin_mismatch(self):
        self.pack()
        self.pin = "a"*64
        self.refused()

    def test_manifest_mismatch(self):
        self.pack()
        self.manifest = "b"*64
        self.refused()

    def test_missing_part(self):
        self.pack()
        (self.parts / "data-00000003.bin").unlink()
        self.refused()

    def test_added_part(self):
        self.pack()
        (self.parts / "unexpected.bin").touch()
        self.refused()

    def test_reordered_parts(self):
        self.pack()
        a, b = (self.parts / f"data-{i:08d}.bin" for i in range(2))
        first, second = a.read_bytes(), b.read_bytes()
        a.write_bytes(second)
        b.write_bytes(first)
        self.refused()

    def test_truncated_part(self):
        self.pack()
        p = self.parts / "data-00000000.bin"
        p.write_bytes(p.read_bytes()[:-1])
        self.refused()

    def test_catalog_mismatch(self):
        self.pack()
        p = self.parts / "catalog-00000000.txt"
        p.write_bytes(b"?" + p.read_bytes()[1:])
        self.refused()

    def test_linked_part(self):
        self.pack()
        p = self.parts / "data-00000000.bin"
        p.rename(self.base / "other")
        p.symlink_to(self.base / "other")
        self.refused()

    def test_file_hash_even_when_transport_was_repacked(self):
        self.pack()
        part = self.parts / "data-00000005.bin"
        part.write_bytes(b"x" * 1024)
        catalog = self.parts / "catalog-00000000.txt"
        lines = catalog.read_bytes().splitlines(keepends=True)
        lines[5] = ladder_index.digest(part).encode() + b"\n"
        catalog.write_bytes(b"".join(lines))
        path = self.parts / segments.ROOT
        plan = json.loads(path.read_bytes())
        plan["catalog_sha256"] = sha256(b"".join(
            p.read_bytes() for p in sorted(self.parts.glob("catalog-*")))).hexdigest()
        path.write_bytes(segments.encoded(plan))
        self.manifest = ladder_index.digest(path)
        self.refused()

    def test_unexpected_name(self):
        for name in ("../x", "/x", ".cache", "operators/seat-0", "secret.pem", "votes.sqlite3", "inventory.json"):
            raw = json.dumps({name: [0, "a"*64]}).encode()
            with self.assertRaises(ValueError):
                segments.entries(raw, sha256(raw).hexdigest())

    def test_occupied_destination(self):
        self.pack()
        self.dest.mkdir()
        (self.dest / "saved").write_text("keep")
        with self.assertRaises(ValueError):
            self.read()
        self.assertEqual((self.dest / "saved").read_text(), "keep")

    def test_bad_source(self):
        (self.native / "report.json").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            self.pack()
        self.assertFalse(self.parts.exists())

    def test_small_transport_is_not_truncation(self):
        with self.assertRaises(ValueError):
            segments.pack(self.source, self.parts, self.pin, 128)
        self.assertFalse(self.parts.exists())

    def test_no_overlapping_output(self):
        with self.assertRaises(ValueError):
            segments.pack(self.source, self.source / "nested", self.pin, 1024)
