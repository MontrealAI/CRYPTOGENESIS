"""Offline TEST: run the two disposable suites against the inactive overlay.

Use the installed RC5 TEST wheel. Run with python -IB, the build directory,
the service source directory containing the two tests, and the individual
browser_visitor_field/payment_seat_mount.py file. Never add the field or
service source directories to sys.path. Nothing in the build is modified.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

MANIFEST = "d9ce1f50cb61c048bb8f28f35acbd64fc2c3fa62d0915e0514c1a891ed5c1d54"
# Source blob f0517afcdca1a4cc38ba091d4dcb336794bf5179 from the field tree.
MOUNT = "19d0f6ca85b1ef64b4a61bc7ac0725e4556d0d91c37b0775348450acb1f69ff3"
TESTS = {
    "check_checkpoint_clock": "0103b9d8b68d499ad5a83611bd86683f8cfb78cc97af4d17e0675f0d5e5546a6",
    "check_checkpoint_replay": "c87ffc8e22042be62a50a4b4ef77b785c59a0ea5a2e1a5de6e88f00c97e59ecc",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verified(path, digest):
    require(path.is_file() and not path.is_symlink(), f"not a regular input: {path.name}")
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"unexpected input: {path.name}")
    return data


def check(build, tests, mount):
    require(sys.flags.isolated and sys.dont_write_bytecode, "run with python -IB")
    manifest = json.loads(verified(build / "candidate.json", MANIFEST))
    require(manifest["live"] is False and manifest["signing"] is False, "inactive TEST only")
    overlay = build / "overlay"
    inventory = manifest["files"]
    require(not overlay.is_symlink() and len(inventory) == 37, "wrong overlay")
    require(not any(p.is_symlink() for p in overlay.rglob("*")), "unexpected link")
    require({p.relative_to(overlay).as_posix() for p in overlay.rglob("*") if p.is_file()}
            == set(inventory), "unexpected overlay files")
    for name, digest in inventory.items():
        verified(overlay / name, digest)

    with TemporaryDirectory() as tmp:
        support = Path(tmp)
        filename = "payment_seat_mount.py"
        (support / filename).write_bytes(verified(mount, MOUNT))
        for name, digest in TESTS.items():
            (support / f"{name}.py").write_bytes(verified(tests / f"{name}.py", digest))
        sys.path[:0] = [str(overlay), str(support)]
        suite = unittest.defaultTestLoader.loadTestsFromNames(list(TESTS))
        require(suite.countTestCases() == 7, "expected six checkpoint tests and one replay test")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        require(result.wasSuccessful() and not result.skipped and result.testsRun == 7, "suite failed")
        used = {name[:-3] for name in inventory if name.endswith(".py") and name[:-3] in sys.modules}
        require({"community_window", "community_public_coordinator", "community_public_round",
                 "community_public_seat", "community_publication", "community_persistence",
                 "public_visitor_admission", "guarded_h2_round"} <= used, "incomplete execution path")
        for name in used | set(TESTS) | {"payment_seat_mount"}:
            expected = (overlay if name in used else support) / f"{name}.py"
            require(Path(sys.modules[name].__file__) == expected, f"unexpected import: {name}")
        print("PASS seven offline tests, separately verified field helper and overlay modules:",
              ", ".join(sorted(used)))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python -IB check_checkpoint_overlay.py BUILD TEST_DIRECTORY PAYMENT_SEAT_MOUNT")
    check(*(Path(a).absolute() for a in sys.argv[1:]))
