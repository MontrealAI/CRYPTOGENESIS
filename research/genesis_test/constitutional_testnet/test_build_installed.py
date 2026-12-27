"""Exercise both offline builds under the documented private and ordinary masks."""
from hashlib import sha256
import json
import os
from pathlib import Path
from stat import S_IMODE
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile


@unittest.skipUnless(os.name == "posix", "POSIX file creation masks")
class BuildPermissions(unittest.TestCase):
    def test_private_and_ordinary_callers_get_the_same_bytes(self):
        builder = Path(__file__).resolve().with_name("build_installed.py")
        pins = json.loads((builder.parent/"field_review/pins.json").read_bytes())["after"]
        with TemporaryDirectory() as tmp:
            for profile, options in (("test", []), ("ordinary", ["--stock"])):
                with self.subTest(profile=profile):
                    results = []
                    for mask in (0o077, 0o022):
                        target = Path(tmp) / f"{profile}-{mask:o}"
                        info = json.loads(subprocess.check_output(
                            [sys.executable, "-B", builder, target, *options], umask=mask))
                        wheel, = target.glob("*.whl")
                        self.assertEqual(S_IMODE(target.stat().st_mode), 0o700)
                        self.assertEqual(S_IMODE(wheel.stat().st_mode), 0o600)
                        self.assertEqual(info["authority"], "NONE")
                        data = wheel.read_bytes()
                        self.assertEqual(info["sha256"], sha256(data).hexdigest())
                        self.assertEqual(info["sha256"], {
                            "test": "dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825",
                            "ordinary": "49f8c11dc5ce2145796345a30a4255fe9993ecdd5ea26374f9b1b375c4708ef0",
                        }[profile], "package inputs changed since the RC5 integration build")
                        with ZipFile(wheel) as package:
                            for name, digest in pins.items():
                                if name.endswith(".py"):
                                    path = "qualification/v888_evidence/" + name
                                    self.assertEqual(sha256(package.read(path)).hexdigest(), digest, path)
                        results.append((info, data))
                    self.assertEqual(results[0][0], results[1][0])
                    self.assertTrue(results[0][1] == results[1][1], profile)
                    print(json.dumps(results[0][0], sort_keys=True))


if __name__ == "__main__":
    unittest.main()
