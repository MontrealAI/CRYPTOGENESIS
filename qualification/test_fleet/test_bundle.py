"""Sign a disposable, isolated Git fixture. No operator or chain keys are involved."""

import contextlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import bundle


class SignedSource(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("TEST_DISPOSABLE_GPG") == "1", "opt-in GPG agent fixture")
    def test_exact_signed_source_and_reproduction(self):
        here = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            root = Path(directory)
            home = root / "gnupg"
            home.mkdir(mode=0o700)
            with patch.dict(os.environ, {"GNUPGHOME": str(home), "GIT_CONFIG_GLOBAL": os.devnull,
                                        "GIT_CONFIG_NOSYSTEM": "1"}):
                try:
                    self.exercise(here, root)
                finally:
                    subprocess.run(["gpgconf", "--kill", "gpg-agent"], check=False)

    def test_clean_git_rebuild(self):
        here = Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as directory, contextlib.chdir(directory):
            with patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}):
                self.exercise(here, Path(directory), signed=False)

    def exercise(self, here, root, signed=True):
        def run(*args):
            return subprocess.run(args, check=True, capture_output=True).stdout

        run("git", "init")
        run("git", "config", "user.name", "Disposable TEST")
        run("git", "config", "user.email", "fixture@example.invalid")
        signer = "B" * 40
        if signed:
            run("gpg", "--batch", "--pinentry-mode", "loopback", "--passphrase", "",
                "--quick-generate-key", "Disposable TEST <fixture@example.invalid>", "ed25519", "sign", "1d")
            signer = next(row.split(":")[9] for row in run("gpg", "--with-colons", "--list-keys")
                          .decode().splitlines() if row.startswith("fpr:"))
        work = root / bundle.PREFIX
        work.mkdir(parents=True)
        for filename in bundle.FILES:
            shutil.copyfile(here / filename, work / filename)
        run("git", "add", bundle.PREFIX)
        run("git", "commit", *(["-S" + signer] if signed else []), "-m", "Local fixture")
        source = run("git", "rev-parse", "HEAD").strip().decode("ascii")
        if not signed:
            with self.assertRaises(subprocess.CalledProcessError):
                bundle.package(source, signer)
        first, archive = self.build(source, signer, signed)
        (work / "index.html").write_text("local edit")
        (work / "runtime").mkdir()
        marker = os.urandom(32)
        (work / "runtime/operator").write_bytes(marker)
        second, replay = self.build(source, signer, signed)
        self.assertEqual(first, second)
        self.assertEqual(archive, replay)
        self.assertFalse(marker in archive)
        self.assertEqual(first["index.html"], (here / "index.html").read_bytes())
        output = root / "install"
        bundle.materialize(output, first, archive)
        bundle.materialize(output, second, replay)
        (output / "compose.yaml").write_text("changed")
        with self.assertRaises(ValueError):
            bundle.materialize(output, first, archive)
        if not signed:
            return
        with self.assertRaises(ValueError):
            bundle.package(source, "A" * 40)
        run("git", "commit", "-am", "Unsigned local fixture")
        unsigned = run("git", "rev-parse", "HEAD").strip().decode("ascii")
        with self.assertRaises(subprocess.CalledProcessError):
            bundle.package(unsigned, signer)

    def build(self, source, signer, signed):
        if signed:
            return bundle.package(source, signer)
        # Exercise only Git extraction and tar determinism on a non-signing host.
        with patch.object(bundle, "verify") as verify:
            result = bundle.package(source, signer)
            verify.assert_called_once_with(source, signer)
            return result
