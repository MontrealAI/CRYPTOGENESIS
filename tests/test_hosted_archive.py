import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from qualification.hosted_archive import REPOSITORY, package, verify


class HostedArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = self.root / "inventory.json"
        self.content = b"published ZIP bytes"
        self.objects = self.root / "objects"
        self.objects.mkdir()
        self.object = self.objects / "17.zip"
        self.object.write_bytes(self.content)
        row = {"id": 17, "bytes": len(self.content), "sha256": hashlib.sha256(self.content).hexdigest()}
        self.manifest.write_text(json.dumps({"schema": "cryptogenesis.hosted-archive.v1", "repository": REPOSITORY,
                                             "runs": [{"artifacts": [row]}]}))
        self.archive = self.root / "release.zip"

    def test_offline_reproduction_and_failed_replacement(self):
        receipt = package(self.manifest, self.objects, self.archive)
        self.assertEqual(receipt, verify(self.manifest, self.archive))
        self.assertEqual(receipt, package(self.manifest, self.objects, self.archive))
        self.object.write_bytes(self.content[::-1])
        with self.assertRaises(ValueError):
            package(self.manifest, self.objects, self.archive)
        self.assertEqual(receipt, verify(self.manifest, self.archive))

    def test_membership_and_integrity_from_external_copy(self):
        cases = [
            {"inventory.json": self.manifest.read_bytes()},
            {"inventory.json": b"{}", "objects/17.zip": self.content},
            {"inventory.json": self.manifest.read_bytes(), "objects/17.zip": self.content[::-1]},
            {"inventory.json": self.manifest.read_bytes(), "objects/17.zip": self.content, "extra": b""},
        ]
        for members in cases:
            with self.subTest(members=list(members)), zipfile.ZipFile(self.archive, "w") as archive:
                for name, data in members.items():
                    archive.writestr(name, data)
            with self.assertRaises(ValueError):
                verify(self.manifest, self.archive)
