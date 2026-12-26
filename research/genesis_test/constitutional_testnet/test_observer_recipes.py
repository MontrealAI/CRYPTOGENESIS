"""Guard the distinct recovery image contracts without a Docker daemon."""
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent


class RecoveryRecipes(unittest.TestCase):
    def test_integration_build_needs_no_host_files(self):
        text = (HERE/"Dockerfile.recovery").read_text()
        launcher = (HERE/"recover-test.sh").read_text()
        self.assertIn('- < "$path/Dockerfile.recovery"', launcher)
        self.assertIn("ARG REVISION", text)
        self.assertIn("LABEL org.opencontainers.image.revision=$REVISION", text)
        self.assertIn("qualify_stack.py", text)
        self.assertTrue(all(not line.startswith(("ADD ", "COPY ")) or line.startswith("COPY --from=")
                            for line in text.splitlines()))

    def test_observer_reads_all_public_inputs_as_an_unprivileged_user(self):
        config = runpy.run_path(str(HERE/"qualify_observer.py"))
        text = (HERE/"Dockerfile.observer").read_text()
        self.assertIn("FROM "+config["BASE"], text)
        self.assertIn("USER 10001:10001", text)
        self.assertIn('"recover-test"', text)
        self.assertIn("COPY --chmod=0444 "+" ".join(config["INPUTS"])+" ./", text)
        for name, value in config["INPUTS"].items():
            self.assertEqual(text.count(value+"  "+name), 1)
        self.assertIn(config["INPUTS"][config["WHEEL"]], (HERE/"INSTALLED.md").read_text())


if __name__ == "__main__":
    unittest.main()
