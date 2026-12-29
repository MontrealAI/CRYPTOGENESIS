"""Run with the installed RC9 interpreter and -I -B. No chain, keys or network.

Use the same beneficiary and CLZ programs as qualification/forks/governed.py.
Each exchange starts the real isolated worker with its own dependency checks.
"""
from importlib.metadata import distribution
import json
from pathlib import Path
import sys

from sovereign_compute import evm, forks, prague
from sovereign_compute.isolated_vm import WorkerUnavailable


BENEFICIARY = "5a41315a905090036004900360005260206000f3"
CLZ_ONE = "60011e60005260206000f3"
ADDRESS = "44" * 20


def probe(profile, code, output, gas):
    world = {evm.native_address(1): {"balance": 10000, "nonce": 0},
             ADDRESS: {"balance": 0, "nonce": 1, "code": code, "storage": {}}}
    message = {"to": ADDRESS, "data": "", "gas": 100000, "value": 0}
    request = {"actor": 1, "chain": f"{1:016x}" + "00" * 24, "tip": "00" * 32,
               "height": 1, "static": True, "message": message}
    if profile == prague.PROFILE:
        result, _ = prague._exchange(request, world.get)
    else:
        result, _ = forks._exchange(profile, request, world.get)
    expected = {"address": ADDRESS, "logs": [], "gas_used": gas,
                "outcome": "reverted" if output is None else "success",
                "output": "" if output is None else f"{output:064x}"}
    if result != {"balances": {}, "records": {}, "receipt": expected}:
        raise ValueError("unexpected receipt or static side effects")
    return {"outcome": expected["outcome"], "output": output, "gas_used": gas}


def main():
    package = distribution("cryptogenesis-omega-constitutional-test")
    if package.version != "8.8.8rc9" or not sys.flags.isolated or not sys.dont_write_bytecode or sys.flags.optimize:
        raise SystemExit("Use the installed 8.8.8rc9 interpreter with -I -B")
    for module in (evm, prague, forks):
        path = Path(module.__file__).resolve()
        installed = Path(package.locate_file("sovereign_compute/" + path.name)).resolve()
        if path != installed or not path.is_relative_to(Path(sys.prefix).resolve()):
            raise SystemExit("Execution modules must come from this environment's installed wheel")

    rows = []
    for profile, code, output, gas in ((prague.PROFILE, BENEFICIARY, 2600, 2641),
                                       (forks.WARM, BENEFICIARY, 100, 141),
                                       (forks.WARM, CLZ_ONE, None, 100000),
                                       (forks.OSAKA, CLZ_ONE, 255, 23)):
        row = {"profile": profile, "case": "CLZ(1)" if code == CLZ_ONE else "BALANCE(COINBASE)"}
        try:
            row.update(probe(profile, code, output, gas), passed=True)
        except (WorkerUnavailable, ValueError) as error:
            row.update(passed=False, error=str(error))
        rows.append(row)
    passed = all(row["passed"] for row in rows)
    print(json.dumps({"version": package.version, "passed": passed, "checks": rows}, sort_keys=True))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
