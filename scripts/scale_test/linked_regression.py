"""Run docket 184 regression tests against an isolated TEST wheel, never source imports."""
from argparse import ArgumentParser
from hashlib import sha256
from importlib import import_module
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from qualification.deployment_runtime import PACKAGES, verify_installation
from qualification.validation_transcendence import require

CASES = """
receipt_bridge federation_standby native_committee_handoff validator_registry
federation_ladder federation_sites federation_capacity rotating_pilot
rotating_federation_history rotating_window committee_campaign_sizing rotation_preflight
component_transport component_directory proof_components shared_test_proof_layout
public_retention_profile scale_window_checks scale_stack_cost offline_rehearsal_receipt
rehearsal_ladder pool_benchmark busy_192 native_federation native_compute guardian_service
useful_cost useful_pool useful_operator useful_work
operator_recovery linked_integration linked_192 linked_cost linked_federation linked_firstuse
""".split()


def check(wheel, expected):
    require(sys.flags.isolated and sys.dont_write_bytecode, "use installed Python -IB")
    require(sha256(wheel.read_bytes()).hexdigest() == expected, "unexpected wheel")
    base = Path(import_module("cryptogenesis").__file__).resolve().parent.parent
    require(base.is_relative_to(Path(sys.prefix).resolve()), "unexpected Python environment")
    verify_installation(wheel, base)
    for name in PACKAGES:
        require([Path(p).resolve() for p in import_module(name).__path__] == [base/name], "package location differs")
    with ZipFile(wheel) as package:
        print("verified", expected, sum(p.split("/")[0] in PACKAGES for p in package.namelist()), "package files",
              flush=True)
    return base


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("wheel", type=Path)
    cli.add_argument("--sha256", required=True)
    args = cli.parse_args()
    base = check(args.wheel, args.sha256)
    root = Path(__file__).resolve().parents[2]
    with TemporaryDirectory() as tmp:
        for name in ("scripts", "tests"):
            (Path(tmp)/name).symlink_to(root/name, target_is_directory=True)
        sys.path.insert(0, tmp)
        suite = unittest.defaultTestLoader.loadTestsFromNames(["tests.test_"+key for key in CASES])
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        require(result.testsRun > 0 and result.wasSuccessful() and not result.skipped,
                "an installed test did not pass")
        for key, module in list(sys.modules.items()):
            if key.split(".")[0] in PACKAGES and getattr(module, "__file__", None):
                require(Path(module.__file__).resolve().is_relative_to(base), "source import " + key)
        check(args.wheel, args.sha256)
