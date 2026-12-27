"""Run the pinned field suites against the installed RC7 TEST payload."""
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import sys
import unittest


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def main(target):
    check(sys.flags.isolated and not sys.flags.optimize, "use python3 -IB")
    check(version("cryptography") == "50.0.0", "review host needs cryptography 50.0.0")
    probe = """import importlib.metadata as m, json, sys
d = m.distribution("cryptogenesis-omega-constitutional-test")
print(json.dumps([d.version, str(d.locate_file("")), sys.prefix]))"""
    installed, site, prefix = json.loads(subprocess.check_output([target, "-IB", "-c", probe]))
    check(installed == "8.8.8rc7", "RC7 TEST installation required")
    site = Path(site).resolve()
    folder = site / "qualification/v888_evidence"
    check(site.is_relative_to(Path(prefix).resolve()), "expected an isolated installation")
    pins = json.loads(Path(__file__).with_name("pins.json").read_bytes())["after"]
    names = []
    for name, expected in pins.items():
        if not name.endswith(".py"):
            continue
        path = folder / name
        check(path.resolve().parent == folder and sha256(path.read_bytes()).hexdigest() == expected,
              "unverified field module " + name)
        if name.startswith("test_"):
            names.append(path.stem)
    check(names and len(names) == 5, "incomplete test set")
    sys.path[:0] = [str(folder), str(site)]
    tests = unittest.defaultTestLoader.loadTestsFromNames(sorted(names))
    result = unittest.TextTestRunner(verbosity=2).run(tests)
    check(result.wasSuccessful() and not result.skipped and not result.expectedFailures,
          "incomplete field verification")
    check(result.testsRun == 45, "unexpected number of reviewed tests")
    for name in [*names, "continuity", "native_window", "verify_reviews", "placement", "inventory"]:
        check(Path(sys.modules[name].__file__).resolve() == folder / (name + ".py"), name)
    print(json.dumps(dict(installed=installed, tests=result.testsRun, authorization="NONE",
                          scope="isolated TEST records only", live_qualification="HOLD")))


if __name__ == "__main__":
    main(sys.argv[1])
