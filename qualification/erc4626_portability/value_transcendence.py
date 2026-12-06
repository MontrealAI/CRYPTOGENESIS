"""Run large exact ERC-4626 asset operations against installed RC.11 and Geth."""

from argparse import ArgumentParser
import json
from pathlib import Path
from shutil import copyfile
import subprocess


ORIGINAL = Path(__file__).resolve().parent
SCALE = 128 * 10**19
DECIMAL_UNITS = 10**6
QUADRILLION_WITHDRAWAL = 15 * 10**15 * DECIMAL_UNITS
FUNDING = 128 * 10**18 * DECIMAL_UNITS


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def register(inputs, source, wheel):
    from oracle import ceiling

    plan = json.loads((ORIGINAL / "protocol.json").read_bytes())
    plan["schema"] = "sovereign.erc4626-wide-value-registration.v1"
    plan["native_source"] = source
    plan["native_wheel_sha256"] = wheel
    plan["initial_asset_supply"] *= SCALE
    for operation in plan["operations"]:
        operation[4] = [value * SCALE if isinstance(value, int) else value for value in operation[4]]
    amounts = {entry[0]: entry[4] for entry in plan["operations"]}
    assert amounts["fund-bob"][1] == FUNDING
    amounts["delegate-shares"][1] = 16 * 10**15 * DECIMAL_UNITS
    amounts["delegate-withdraw"][0] = QUADRILLION_WITHDRAWAL
    shares = amounts["seed-vault"][0]
    assets = shares + amounts["credit-earned-yield"][1]
    deposit, minted = amounts["deposit-round-down"][0], amounts["mint-round-up"][0]
    bob_shares = deposit * (shares + 1) // (assets + 1)
    assets += deposit
    shares += bob_shares
    assets += ceiling(minted * (assets + 1), shares + 1)
    shares += minted
    burned = ceiling(QUADRILLION_WITHDRAWAL * (shares + 1), assets + 1)
    amounts["redeem-bob"][0] = bob_shares + minted
    amounts["redeem-alice"][0] = amounts["seed-vault"][0] - burned
    write(inputs / "protocol.json", plan)
    fixture = (ORIGINAL / "QualificationVault.sol").read_text()
    assert fixture.count("_mint(msg.sender, 1_000_000);") == 1
    fixture = fixture.replace("_mint(msg.sender, 1_000_000);", f"_mint(msg.sender, {plan['initial_asset_supply']});")
    (inputs / "QualificationVault.sol").write_text(fixture)
    for name in ("geth-prague-system-alloc.json", "compile.cjs"):
        copyfile(ORIGINAL / name, inputs / name)
    return plan


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ("wheel", "toolchain", "upstream", "geth", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    from profile_rc11 import RC11_SOURCE, RC11_WHEEL, verify_release_wheel
    from qualification.prague_supervised_broker import supervised
    from sovereign_compute import prague_state_execution as engine
    import qualify

    verify_release_wheel(args.wheel)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    inputs = args.output / "inputs"
    inputs.mkdir(mode=0o700)
    plan = register(inputs, RC11_SOURCE, RC11_WHEEL)
    require = qualify.require
    require(qualify.hash_file(args.geth) == plan["geth_sha256"], "Geth executable differs from the pin")
    compiled = args.output / "compiled.json"
    subprocess.run(["node", inputs / "compile.cjs", args.toolchain, args.upstream, compiled], check=True)
    qualify.ROOT, qualify.PLAN_PATH = inputs, inputs / "protocol.json"
    audit = qualify.Audit(json.loads(compiled.read_bytes()))
    native, reference = args.output / "native", args.output / "geth"
    native.mkdir(mode=0o700)
    reference.mkdir(mode=0o700)
    stock = engine._exchange
    with supervised(specification=engine.specification(), dependencies=engine.dependencies()) as active:
        engine._exchange = active
        try:
            produced = qualify.execute_native(audit, native)
            qualify.replay_native(audit, native, native / "native-public", native / "native-recipient-pin.json")
        finally:
            engine._exchange = stock
    qualify.execute_geth(audit, args.geth, reference)
    qualify.replay_geth(audit, args.geth, reference)
    evm = json.loads((reference / "geth-execution.json").read_bytes())
    left = json.loads((native / "native-keyless.json").read_bytes())
    right = json.loads((reference / "geth-keyless.json").read_bytes())
    fields = ("case", "status", "logs", "quote", "state")
    for sovereign, geth in zip(produced["rows"], evm["rows"], strict=True):
        require(all(sovereign[key] == geth[key] for key in fields), f"engine results differ for {sovereign['case']}")
    require(left["terminal"] == right["terminal"] and left["receipts"] == right["receipts"] == 14,
            "keyless recovery changed the economic results")
    require(left["terminal"]["asset/totalSupply()"] == plan["initial_asset_supply"], "test asset supply changed")
    require(left["terminal"]["vault/totalSupply()"] == 0, "test vault retained unsettled shares")
    write(args.output / "wide-value-readback.json", {
        "schema": "sovereign.qualification.wide-asset-reconciliation.v1",
        "verdict": "PASS",
        "source": RC11_SOURCE, "wheel_sha256": RC11_WHEEL,
        "openzeppelin_commit": plan["openzeppelin_commit"], "geth_commit": plan["geth_commit"],
        "provenance": {path.name: qualify.hash_file(path) for path in (*inputs.iterdir(), compiled)},
        "asset_decimals": plan["asset_decimals"],
        "mock_funding_atomic_units": str(FUNDING),
        "mock_delegated_withdrawal_atomic_units": str(QUADRILLION_WITHDRAWAL),
        "terminal_atomic_units": {key: str(value) for key, value in left["terminal"].items()},
        "native_currency_atomic_units_conserved_throughout_fixture": str(produced["supply"]),
        "matched_operations": 14, "expected_refusals": sum(not row["status"] for row in produced["rows"]),
        "native_certificates": left["certificates"], "native_head": left["head"],
        "keyless_receipts": {"native": left["receipts"], "geth": right["receipts"]},
        "time_ns": {"native": produced["elapsed_ns"], "geth": evm["elapsed_ns"],
                    "native_restore": left["elapsed_ns"], "geth_restore": right["elapsed_ns"]},
        "scope": "Single-authority valueless EVM contract asset. Native SOV supply and denomination are separate.",
    })
    print("Matched all 14 wide ERC-4626 operations and two keyless restorations.")


if __name__ == "__main__":
    main()
