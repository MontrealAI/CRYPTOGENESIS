from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from qualification.native_authority_recovery import recovery


class NativeAuthorityRecoverySourceTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name)
        self.git("init", "--quiet")
        (self.source / "source.py").write_text("value = 1\n")
        self.git("add", "source.py")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "--quiet", "-m", "Enroll the checked out source")
        self.pin = self.git("rev-parse", "HEAD")

    def git(self, *arguments):
        return subprocess.check_output(["git", *arguments], cwd=self.source, text=True).strip()

    def test_new_candidate_requires_exact_source_pin(self):
        with self.assertRaisesRegex(ValueError, "differs from registration"):
            recovery.configure(self.source)
        with self.assertRaisesRegex(ValueError, "full lowercase commit SHA"):
            recovery.configure(self.source, self.pin[:12])
        with self.assertRaisesRegex(ValueError, "differs from the explicit candidate pin"):
            recovery.configure(self.source, "0" * 40)
        with patch.object(sys, "path", sys.path.copy()):
            self.assertEqual(recovery.configure(self.source, self.pin), self.pin)
            self.assertEqual(sys.path[0], str(self.source))

    def test_candidate_refuses_tracked_and_untracked_changes(self):
        (self.source / "source.py").write_text("value = 2\n")
        with self.assertRaisesRegex(ValueError, "checkout must be clean"):
            recovery.configure(self.source, self.pin)
        self.git("restore", "source.py")
        (self.source / "extra.py").write_text("value = 3\n")
        with self.assertRaisesRegex(ValueError, "checkout must be clean"):
            recovery.configure(self.source, self.pin)
