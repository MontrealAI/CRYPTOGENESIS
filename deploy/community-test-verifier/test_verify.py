import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from verify import verify_file

class VerificationTests(unittest.TestCase):
    def test_exact_bytes(self):
        with TemporaryDirectory() as root:
            p = Path(root) / "fixture"
            p.write_bytes(b"public fixture")
            digest = hashlib.sha256(b"public fixture").hexdigest()
            self.assertEqual(verify_file(p, digest, 14), (True, "SHA-256 matches"))
            self.assertFalse(verify_file(p, digest, 13)[0])
            self.assertFalse(verify_file(p, "0" * 64)[0])

    def test_missing_and_directory(self):
        with TemporaryDirectory() as root:
            self.assertFalse(verify_file(Path(root) / "absent", "0" * 64)[0])
            self.assertFalse(verify_file(Path(root), "0" * 64)[0])

    @unittest.skipUnless(hasattr(os, "O_NOFOLLOW"), "no no-follow support")
    def test_symlink_refused(self):
        with TemporaryDirectory() as root:
            target = Path(root) / "target"
            target.write_bytes(b"fixture")
            link = Path(root) / "link"
            link.symlink_to(target)
            self.assertFalse(verify_file(link, hashlib.sha256(b"fixture").hexdigest())[0])

if __name__ == "__main__":
    unittest.main()
