"""Reproduce Issue #82's wide ERC-4626 TEST lifecycle on the issued RC.13."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
from time import perf_counter_ns

from qualification.unified_network import StandardCrypto

from . import qualify
from .comparison import EFFECT, wide_fixture


RC13_SOURCE = "8aa36391db8cadd0fc80e74527261f6de66e31f9"
RC13_WHEEL = "546d503338fc85fbc708fac860fb5c3200ec84e320d9cd40a20f8e56439eb5de"
HISTORICAL_SOURCE = "16e573a0e6b27df6156c424a1bf393824dde49e7"


def load_json(path):
    return json.loads(path.read_bytes())


def register(args):
    inputs = args.output / "inputs"
    inputs.mkdir(parents=True)
    plan = load_json(qualify.PLAN_PATH)
    plan.update(native_source=RC13_SOURCE, native_wheel_sha256=RC13_WHEEL)
    original = (qualify.ROOT / "QualificationVault.sol").read_text(encoding="utf-8")
    (inputs / "QualificationVault.sol").write_text(wide_fixture(plan, original), encoding="utf-8")
    qualify.record(inputs / "protocol.json", plan)
    for name in ("compile.cjs", "geth-prague-system-alloc.json"):
        (inputs / name).write_bytes((qualify.ROOT / name).read_bytes())
    subprocess.run(["node", str(inputs / "compile.cjs"), str(args.toolchain), str(args.upstream),
                    str(args.output / "compiled.json")], check=True)
    return plan


def run(args):
    args.output.mkdir(mode=0o700)
    plan = register(args)
    qualify.require(qualify.hash_file(args.geth) == plan["geth_sha256"], "The pinned Geth executable differs")
    native = args.output / "native"
    reference = args.output / "geth"
    native.mkdir()
    reference.mkdir()
    audit = qualify.Audit(load_json(args.output / "compiled.json"), args.output / "inputs")
    started = perf_counter_ns()
    issued = qualify.execute_native(audit, native, backend=StandardCrypto(memory_library=args.libcrypto))
    native_elapsed = perf_counter_ns() - started
    compared = qualify.execute_geth(audit, args.geth, reference)
    qualify.replay_geth(audit, args.geth, reference)
    cold = load_json(reference / "geth-keyless.json")
    for left, right in zip(issued["rows"], compared["rows"], strict=True):
        qualify.require(all(left[field] == right[field] for field in EFFECT),
                        f"Signed effects differ at {left['case']}")
    units = 10 ** plan["asset_decimals"]
    terminal = issued["rows"][-1]["state"]
    operations = len(issued["rows"])
    refusals = [row["case"] for row in issued["rows"] if not row["status"]]
    qualify.require(operations == cold["receipts"] == 14 and cold["terminal"] == terminal
                    and refusals == ["refuse-excess-delegation"], "Geth recovery or refusal differs")
    qualify.require(terminal["asset/totalSupply()"] == plan["initial_asset_supply"]
                    and terminal["vault/totalSupply()"] == 0 and terminal["vault/totalAssets()"] == 1,
                    "Contract asset or vault share accounting differs")
    qualify.record(args.output / "production.json", {
        "schema": "sovereign.qualification.rc13-wide-asset.v1",
        "software_source": RC13_SOURCE,
        "wheel_sha256": RC13_WHEEL,
        "historical_fixture": HISTORICAL_SOURCE,
        "contract_asset_decimals": plan["asset_decimals"],
        "funding_atomic_units": str(128 * 10**18 * units),
        "delegated_withdrawal_atomic_units": str(15 * 10**15 * units),
        "native_test_currency_atomic_units": str(issued["supply"]),
        "native_head": issued["head"],
        "native_engine": "Stock EELS Prague on installed RC.13",
        "matched_operations": operations,
        "refusals": refusals,
        "terminal": {key: str(value) for key, value in terminal.items()},
        "geth_keyless_receipts": cold["receipts"],
        "sha256": {name: qualify.hash_file(args.output / name) for name in (
            "compiled.json", "inputs/protocol.json", "native/native-recipient-pin.json",
            "native/native-public/report.json", "geth/geth-keyless.json")},
        "monotonic_nanoseconds": {"native_including_setup": native_elapsed, "native_signed_lifecycle":
                                  issued["elapsed_ns"], "geth_signed_lifecycle": compared["elapsed_ns"],
                                  "geth_keyless_recovery": cold["elapsed_ns"]},
    })
    print(qualify.hash_file(args.output / "production.json"))


def verify(args):
    production = args.output / "production.json"
    qualify.require(qualify.hash_file(production) == args.production_sha256, "The selected report pin differs")
    report = load_json(production)
    qualify.require(report["schema"] == "sovereign.qualification.rc13-wide-asset.v1"
                    and report["software_source"] == RC13_SOURCE and report["wheel_sha256"] == RC13_WHEEL,
                    "The proof selects a different runtime")
    for name in ("compiled.json", "inputs/protocol.json", "native/native-recipient-pin.json",
                 "native/native-public/report.json", "geth/geth-keyless.json"):
        qualify.require(qualify.hash_file(args.output / name) == report["sha256"][name],
                        f"The selected {name} digest differs")
    result = args.result
    result.mkdir(mode=0o700)
    audit = qualify.Audit(load_json(args.output / "compiled.json"), args.output / "inputs")
    qualify.replay_native(audit, result, args.output / "native/native-public",
                          args.output / "native/native-recipient-pin.json", libcrypto=args.libcrypto)
    receipt = load_json(result / "native-keyless.json")
    terminal = {key: str(value) for key, value in receipt["terminal"].items()}
    qualify.require(receipt["keyless"] and receipt["head"] == report["native_head"]
                    and receipt["receipts"] == report["matched_operations"]
                    and terminal == report["terminal"], "The standalone native replay differs")
    print(f"Verified {receipt['certificates']} certificates and {receipt['receipts']} application receipts without keys")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--libcrypto", required=True)
    commands = parser.add_subparsers(dest="mode", required=True)
    produce = commands.add_parser("produce")
    for name in ("output", "toolchain", "upstream", "geth"):
        produce.add_argument("--" + name, type=Path, required=True)
    replay = commands.add_parser("verify")
    replay.add_argument("--output", type=Path, required=True)
    replay.add_argument("--result", type=Path, required=True)
    replay.add_argument("--production-sha256", required=True)
    args = parser.parse_args()
    qualify.require(qualify.hash_file(args.wheel) == RC13_WHEEL, "The immutable RC.13 wheel pin differs")
    qualify.verify_installation(args.wheel)
    (run if args.mode == "produce" else verify)(args)


if __name__ == "__main__":
    main()
