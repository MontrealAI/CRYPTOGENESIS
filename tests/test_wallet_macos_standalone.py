"""Check the standalone wallet assembly and launcher without external runtimes."""

import os
from pathlib import Path
import plistlib
from subprocess import run
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from qualification.wallet_macos import ROOT, stage_application


@unittest.skipUnless(os.name == "posix", "requires a POSIX shell")
class StandaloneWalletLauncherTests(unittest.TestCase):
    def test_relocated_application_passes_only_bundled_runtime_paths(self):
        with TemporaryDirectory(prefix="sovereign consumer ") as temp:
            directory = Path(temp)
            wheel = directory / "wallet.whl"
            with ZipFile(wheel, "w") as archive:
                archive.writestr("cryptogenesis/wallet_app.py", "")
            revision = "a" * 40
            app = stage_application(ROOT, wheel, revision, directory)
            contents = app / "Contents"
            resources = contents / "Resources"
            with (contents / "Info.plist").open("rb") as source:
                self.assertEqual(plistlib.load(source)["SovereignSourceCommit"], revision)
            self.assertTrue((resources / "runtime/cryptogenesis/wallet_app.py").is_file())
            launcher = contents / "MacOS/sovereign-wallet"
            environment = {
                "PATH": str(directory / "external"),
                "CRYPTOGENESIS_LIBCRYPTO": "external",
                "CRYPTOGENESIS_LIBSODIUM": "external",
                "OPENSSL_CONF": "external",
            }
            refusal = run([launcher, "--help"], env=environment, capture_output=True, text=True)
            self.assertEqual(refusal.returncode, 2)
            self.assertIn("installation is incomplete", refusal.stderr)

            python = resources / "python/bin/python3.14"
            python.parent.mkdir(parents=True)
            python.write_text(
                '#!/bin/sh\nprintf "%s\\n" "$PATH" "$CRYPTOGENESIS_LIBCRYPTO" '
                '"$CRYPTOGENESIS_LIBSODIUM" "$OPENSSL_CONF" "$@"\n',
                encoding="ascii",
            )
            python.chmod(0o755)
            native = resources / "native"
            (native / "bin").mkdir(parents=True)
            (native / "lib").mkdir()
            (native / "bin/openssl").touch(mode=0o755)
            (native / "lib/libcrypto.3.dylib").touch()
            (native / "lib/libsodium.dylib").touch()

            for arguments, script in (((), "launch.py"), (("--verify-update", "--help"), "update.py")):
                result = run([launcher, *arguments], env=environment, check=True, capture_output=True, text=True)
                self.assertEqual(result.stdout.splitlines(), [
                    f"{native}/bin:/usr/bin:/bin:/usr/sbin:/sbin",
                    str(native / "lib/libcrypto.3.dylib"),
                    str(native / "lib/libsodium.dylib"),
                    "/dev/null", "-I", "-B", str(resources / script),
                    "--help" if arguments else "--launch",
                ])
