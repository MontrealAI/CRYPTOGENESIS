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
                            "test": "400476863de579289ec2d144306b1373fdd73160da2d3a0a7d504b277501ed38",
                            "ordinary": "c12f9d9e36958f299f84a3dac3fdf9df2c48340dfd63d8576d86cfd1de173d02",
                        }[profile], "package inputs changed since the RC6 integration build")
                        with ZipFile(wheel) as package:
                            for name, digest in pins.items():
                                if name.endswith(".py"):
                                    path = "qualification/v888_evidence/" + name
                                    self.assertEqual(sha256(package.read(path)).hexdigest(), digest, path)
                        results.append((info, data))
                    self.assertEqual(results[0][0], results[1][0])
                    self.assertTrue(results[0][1] == results[1][1], profile)
                    print(json.dumps(results[0][0], sort_keys=True))
                    if profile == "test":
                        # Import the installed application, never a checkout or a test adapter.
                        env = Path(tmp)/"isolated"
                        subprocess.run([sys.executable, "-I", "-m", "venv", "--without-pip", env], check=True)
                        python = env/"bin/python"
                        subprocess.run([sys.executable, "-I", "-m", "pip", "--python", python,
                                        "install", "--no-index", "--no-deps", "--no-compile", wheel], check=True)
                        suite = builder.parent.parent/"rc5_outbox_review/test_guard.py"
                        subprocess.run([python, "-IB", suite, "-v"], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()
