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

    def test_observer_only_copies_normalized_root_into_pinned_final_stage(self):
        config = runpy.run_path(str(HERE/"qualify_observer.py"))
        text = (HERE/"Dockerfile.observer").read_text()
        base = "FROM "+config["BASE"]
        self.assertEqual([s for s in text.splitlines() if s.startswith("FROM ")],
                         [base+" AS install", base])
        initial, final = text.split(base+"\n")
        self.assertIn("pip install --root=/stage --no-index --no-deps --no-compile", initial)
        self.assertTrue(initial.split("RUN ", 1)[1].split("\n\n", 1)[0].endswith(
            "find /stage -depth -exec touch -h -d '@1704067200' {} +"))
        self.assertTrue(final.startswith("COPY --from=install /stage/ /\nWORKDIR /opt/observer\n"))
        self.assertFalse(any(s.startswith(("RUN ", "ADD ")) for s in final.splitlines()))
        self.assertEqual(final.count("COPY "), 1)

    def test_matching_probe_is_insufficient_for_rebuild(self):
        check = runpy.run_path(str(HERE/"qualify_observer.py"))["check_rebuild"]
        first = dict(runtime={"verified_members": 1029}, image="A", config="A", layers=["base", "payload"])
        check(first, dict(first))
        for field, change in (("image", "B"), ("config", "B"), ("layers", ["base", "other"]),
                              ("runtime", {"verified_members": 956})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                check(first, dict(first, **{field: change}))


if __name__ == "__main__":
    unittest.main()
