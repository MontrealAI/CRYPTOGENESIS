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
                            "test": "cb63469915b3038662802011dc0c5d37512eef1c912ae20e9f3079875c508482",
                            "ordinary": "3a5ad338b1fd80c44de6363a71309e793461c3e11b50b47708509b4650727223",
                        }[profile], "package inputs changed since the RC7 integration build")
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
                        if sys.platform == "linux" and os.uname().machine == "x86_64":
                            self.check_funded_recovery(python, builder.parent, Path(tmp))

    def check_funded_recovery(self, python, helpers, work):
        """Exercise late refusal and successful recovery on the installed Linux TEST wheel."""
        runtime = subprocess.check_output(
            [python, "-IB", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
            cwd=work, text=True).strip()
        proof = work/"funded-proof"
        report = json.loads(subprocess.check_output(
            [python, "-IB", helpers/"liability_drill.py", "--runtime", runtime, "--output", proof],
            cwd=work))
        self.assertEqual(report["result"], "PASS")
        checks = json.loads(subprocess.check_output(
            [python, "-IB", helpers/"liability_regression.py", "--runtime", runtime,
             "--verify", proof, "--pins-sha256", report["pins_sha256"]], cwd=work))
        self.assertEqual(checks["result"], "PASS")
        self.assertIn("wrong_terminal_state", checks["refused"])


if __name__ == "__main__":
    unittest.main()
