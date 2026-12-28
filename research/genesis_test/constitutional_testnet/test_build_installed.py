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
        pins = json.loads((builder.parent/"field_review/rc8.json").read_bytes())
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
                            "test": "4e011b1d3fb3ac2762f7893d18d838850de55a5e2c8958ac8ed3c884b1d61ea5",
                            "ordinary": "29f0af12e403f02167115f085d1ebcede7c106c662861e0b5edcc3279397373e",
                        }[profile], "package inputs changed since the RC9 integration build")
                        with ZipFile(wheel) as package:
                            panel = "qualification/internet/panel.html"
                            self.assertEqual(package.read(panel), (builder.parents[3] / panel).read_bytes())
                            self.assertEqual(package.read(panel).count(b"REPORT_DATA"), 1)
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
                        desktop = suite.with_name("check_desktop.py")
                        report = json.loads(subprocess.check_output(
                            [python, "-IB", desktop, wheel], cwd=tmp))
                        self.assertEqual(report["verified_members"], 1029)
                        self.assertEqual(report["record_rows"], 1030)
                        self.assertTrue(report["cold_restart"])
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
