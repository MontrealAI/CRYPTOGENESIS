"""Keep the public companion tied to the reviewed workbench bytes."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from qualification import frontier_capture_workbench as workbench


class FrontierWorkbenchReleaseTests(TestCase):
    def test_verifies_all_members_against_the_retained_manifest(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            lock = root / "lock.json"
            archive = root / workbench.ASSET
            paths = ["app/frontier-capture.html", "app/frontier-capture.js", "bridge/frontier_capture.py",
                     "docs/FRONTIER-CAPTURE.md"]
            files = {name: name.encode() for name in paths}
            manifest = {"source_revision": "1" * 40, "source_product_tree": "2" * 40,
                        "source_scope": workbench.SCOPE, "source_matches_commit": True,
                        "files": [{"path": name, "bytes": len(data), "sha256": sha256(data).hexdigest()}
                                  for name, data in files.items()]}
            original = json.dumps(manifest).encode()
            lock.write_text(json.dumps({"source": "1" * 40, "tree": "2" * 40, "scope": workbench.SCOPE,
                                        "repository": workbench.REPOSITORY, "manifest_sha256": sha256(original).hexdigest()}))

            def package(manifest_bytes, member_bytes):
                with ZipFile(archive, "w") as bundle:
                    for name, content in (member_bytes | {"RELEASE-MANIFEST.json": manifest_bytes}).items():
                        info = ZipInfo(f"{workbench.BASE}/{name}")
                        info.external_attr = 0o100644 << 16
                        bundle.writestr(info, content)

            with patch.object(workbench, "LOCK", lock):
                package(original, files)
                receipt = workbench.verify(archive)
                self.assertEqual(receipt["archive_sha256"], sha256(archive.read_bytes()).hexdigest())
                package(original + b"\n", files)
                with self.assertRaisesRegex(ValueError, "reviewed source manifest"):
                    workbench.verify(archive)
                package(original, files | {paths[0]: b"substituted HTML"})
                with self.assertRaisesRegex(ValueError, "reviewed source"):
                    workbench.verify(archive)
                package(original, files | {"app/extra.py": b"unexpected package member"})
                with self.assertRaisesRegex(ValueError, "reviewed manifest"):
                    workbench.verify(archive)
