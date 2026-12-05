from base64 import b64encode
from hashlib import sha512
from io import BytesIO
import json
from pathlib import Path
from tarfile import TarInfo, open as open_tar
from tempfile import TemporaryDirectory
import unittest

from qualification.openzeppelin_coverage import package_inventory, verify_archive


class OpenZeppelinCoverageTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.archive = Path(self.folder.name) / "package.tgz"

    def package(self, entries):
        with open_tar(self.archive, "w:gz") as output:
            for path, data in entries:
                member = TarInfo(path)
                member.size = len(data)
                output.addfile(member, BytesIO(data))

    def test_scope_distinguishes_published_abi_from_execution(self):
        source = b"// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n"
        artifact = {"contractName": "Example", "sourceName": "contracts/Example.sol",
                    "abi": [{"name": "value", "type": "function", "inputs": []}]}
        self.package([
            ("package/package.json", b'{"name":"@openzeppelin/contracts","version":"5.6.1"}'),
            ("package/token/Example.sol", source),
            ("package/build/contracts/Example.json", json.dumps(artifact).encode()),
        ])
        expected = "sha512-" + b64encode(sha512(self.archive.read_bytes()).digest()).decode()
        verify_archive(self.archive, expected)
        metadata, sources, artifacts = package_inventory(self.archive)
        self.assertEqual(metadata["version"], "5.6.1")
        self.assertEqual(sources, {"token/Example.sol": source})
        self.assertEqual(artifacts["build/contracts/Example.json"]["execution"], "NOT RUN")
        self.assertEqual(artifacts["build/contracts/Example.json"]["abi_entries"], {"function": 1})
        with self.assertRaisesRegex(ValueError, "pinned npm integrity"):
            verify_archive(self.archive, expected[:-4])

    def test_refuses_duplicate_package_members(self):
        self.package([("package/Example.sol", b"first"), ("package/Example.sol", b"second")])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            package_inventory(self.archive)
