from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from qualification import published_rc_download as consumer


class PublishedConsumer(unittest.TestCase):
    def setUp(self):
        self.commit = "a" * 40
        self.names = {"SHA256SUMS", "SHA256SUMS.sigstore.json", "provenance.json", "operator-documentation.zip",
                      consumer.WHEEL, consumer.OPERATOR_KIT, "SOVEREIGN-WALLET-aaaaaaaaaaaa.tar.gz"}
        self.digest = "d" * 64
        self.data = {"tag_name": consumer.TAG, "prerelease": True, "immutable": True, "draft": False,
                     "target_commitish": self.commit, "published_at": "2026-01-01T00:00:00Z",
                     "assets": [{"name": n, "digest": "sha256:" + self.digest, "state": "uploaded"}
                                for n in sorted(self.names)]}

    def test_source_requires_tag_and_independent_branch_agreement(self):
        with patch.object(consumer, "output", return_value=self.commit.encode()), patch.object(consumer, "api") as api:
            api.return_value = {"object": {"sha": self.commit, "type": "commit"}}
            self.assertEqual(consumer.source_pin(Path("."), self.commit), self.commit)
            with self.assertRaisesRegex(ValueError, "selected release source"):
                consumer.source_pin(Path("."), "b" * 40)
            api.return_value["object"]["sha"] = "b" * 40
            with self.assertRaisesRegex(ValueError, "public release tag differs"):
                consumer.source_pin(Path("."), self.commit)

    def test_release_flags_inventory_and_platform(self):
        rows, names = consumer.select_rows(self.data, "Linux", self.commit)
        self.assertEqual(set(names), self.names)
        with self.assertRaisesRegex(ValueError, "missing platform"):
            consumer.select_rows(self.data, "Windows", self.commit)
        for key, value in (("immutable", False), ("draft", True), ("target_commitish", "main")):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "identity"):
                consumer.select_rows({**self.data, key: value}, "Linux", self.commit)
        signed = sorted(self.names - {"SHA256SUMS", "SHA256SUMS.sigstore.json"})
        content = "\n".join(self.digest + "  " + name for name in signed)
        self.assertEqual(set(consumer.authenticated_inventory(content, rows)), set(signed))
        for modified in (content + "\n" + content, content.split("\n", 1)[1], content.replace(self.digest, "b" * 64, 1)):
            with self.subTest(modified=modified[:70]), self.assertRaises(ValueError):
                consumer.authenticated_inventory(modified, rows)

    def test_worldwide_kit_matches_git_documentation_and_each_internal_member(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            kit, docs = root / consumer.OPERATOR_KIT, root / "documentation.zip"
            content = b"guide"
            line = (sha256(content).hexdigest() + "  guides/operator.html\n").encode()
            for manifest, passes in ((line, True), (line + line, False), (b"", False),
                                     (line.replace(b"operator", b"reader"), False)):
                with self.subTest(manifest=manifest), ZipFile(kit, "w") as archive:
                    archive.writestr("guides/operator.html", content)
                    archive.writestr("SHA256SUMS", manifest)
                with ZipFile(docs, "w") as archive:
                    archive.writestr("SOVEREIGN/explorer/" + consumer.OPERATOR_KIT, kit.read_bytes())
                if passes:
                    self.assertEqual(consumer.verify_operator_kit(kit, docs, kit.read_bytes())["verified_members"], 1)
                    with self.assertRaisesRegex(ValueError, "Git commit"):
                        consumer.verify_operator_kit(kit, docs, b"another release")
                else:
                    with self.assertRaisesRegex(ValueError, "manifest"):
                        consumer.verify_operator_kit(kit, docs, kit.read_bytes())
