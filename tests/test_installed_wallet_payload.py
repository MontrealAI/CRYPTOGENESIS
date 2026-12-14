from base64 import urlsafe_b64encode
from hashlib import sha1, sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from scripts.check_installed_wallet import check, check_windows


class InstalledWalletPayload(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "wallet"
        self.wheel = self.folder.parent / "wallet.whl"
        self.values = {"cryptogenesis/__init__.py": b'version="3.3.3"\n',
                       "cryptogenesis/wallet_web/wallet.js": b"line\n",
                       "qualification/formal/signer-cases.txt": b"vectors\n"}
        self.sources = {("distribution/" if p == "cryptogenesis/__init__.py" else "") + p:
                        sha1(b"blob %d\0" % len(v) + v, usedforsecurity=False).hexdigest()
                        for p, v in self.values.items()}
        info = "cryptogenesis_omega-3.3.3.dist-info/"
        self.values.update({info + "METADATA": b"Name: cryptogenesis-omega\nVersion: 3.3.3\n",
                            info + "RECORD": b"x", info + "WHEEL": b"x", info + "entry_points.txt": b"x"})
        self.stage()

    def stage(self, *, corrupt=False):
        record = "cryptogenesis_omega-3.3.3.dist-info/RECORD"
        rows = []
        for name, data in self.values.items():
            if name != record:
                digest = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
                rows.append(f"{name},sha256={digest},{len(data)}")
        rows.append(record + ",,")
        self.values[record] = "\n".join(rows[1:] if corrupt else rows).encode()
        with ZipFile(self.wheel, "w") as archive:
            for p, data in self.values.items():
                archive.writestr(p, data)
                (self.folder / p).parent.mkdir(exist_ok=True, parents=True)
                (self.folder / p).write_bytes(data)

    def run_check(self):
        return check(self.folder, self.wheel, "3.3.3", self.sources)

    def test_source_identity(self):
        self.assertEqual(self.run_check()["source_files"], 3)

    def test_matching_but_converted_bytes(self):
        self.values["cryptogenesis/wallet_web/wallet.js"] = b"line\r\n"
        self.stage()
        with self.assertRaisesRegex(ValueError, "differs from Git"):
            self.run_check()

    def test_missing_vector(self):
        (self.folder / "qualification/formal/signer-cases.txt").unlink()
        with self.assertRaisesRegex(ValueError, "membership"):
            self.run_check()

    def test_extra_file(self):
        (self.folder / "unlisted.txt").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "membership"):
            self.run_check()

    def test_mutated_install(self):
        (self.folder / "cryptogenesis/__init__.py").write_bytes(b"other")
        with self.assertRaisesRegex(ValueError, "installed bytes"):
            self.run_check()

    def test_wrong_version(self):
        self.values["cryptogenesis_omega-3.3.3.dist-info/METADATA"] = b"Name: cryptogenesis-omega\nVersion: 1.0.0\n"
        self.stage()
        with self.assertRaisesRegex(ValueError, "metadata"):
            self.run_check()

    def test_incomplete_record_even_when_installed_matches(self):
        self.stage(corrupt=True)
        with self.assertRaisesRegex(ValueError, "incomplete RECORD"):
            self.run_check()


class InstalledWindowsBundle(TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory()))
        self.root = base / "release"
        self.root.mkdir()
        self.archive = base / "windows.zip"
        self.source = "a" * 40
        self.inputs = {"install.py": "deploy/wallet-windows-install.py",
                       "launch.py": "deploy/wallet-windows-launcher.py"}
        for guide in ("WALLET-EN.md", "WALLET-FR.md", "WALLET-BACKUP-AND-HANDOFF.md",
                      "WALLET-KEY-RC13.md", "WALLET-LICENCE.md"):
            self.inputs[guide] = "docs/" + guide
        self.sources = {path: sha1(b"blob 2\0x\n", usedforsecurity=False).hexdigest()
                        for path in self.inputs.values()}
        self.stage()

    def stage(self, converted=None):
        files = {name: b"x\r\n" if name == converted else b"x\n" for name in self.inputs}
        manifest = dict(source_commit=self.source, schema="cryptogenesis.wallet.windows-install.v1",
                        files={n: sha256(b).hexdigest() for n, b in files.items()})
        files["install.json"] = json.dumps(manifest).encode()
        with ZipFile(self.archive, "w") as archive:
            for n, b in files.items():
                archive.writestr("SOVEREIGN-WALLET/" + n, b)
                (self.root / n).write_bytes(b)

    def verify(self):
        return check_windows(self.root, self.archive, self.source, self.sources)

    def test_archive_and_tracked_inputs(self):
        self.assertEqual(self.verify()["tracked_extras"], 7)

    def test_converted_inputs_even_if_manifest_matches(self):
        for name in self.inputs:
            with self.subTest(name=name):
                self.stage(name)
                with self.assertRaisesRegex(ValueError, "differs from Git"):
                    self.verify()

    def test_substituted_source(self):
        self.source = "b" * 40
        with self.assertRaisesRegex(ValueError, "identity"):
            self.verify()

    def test_extra_installed_file(self):
        (self.root / "extra").write_bytes(b"x")
        with self.assertRaisesRegex(ValueError, "membership"):
            self.verify()

    def test_changed_launcher(self):
        (self.root / "launch.py").write_bytes(b"y")
        with self.assertRaisesRegex(ValueError, "installation differ"):
            self.verify()

    def test_mismatched_rendering_refused_even_with_consistent_archive(self):
        rendered = {"WALLET-EN.md": b"x\n", "WALLET-FR.md": b"x\n"}
        check_windows(self.root, self.archive, self.source, self.sources, rendered=rendered)
        for name in rendered:
            self.stage(name)
            with self.assertRaisesRegex(ValueError, "pinned rendering"):
                check_windows(self.root, self.archive, self.source, self.sources, rendered=rendered)
