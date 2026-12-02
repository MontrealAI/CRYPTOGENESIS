"""Compare native Prague message execution with EthereumJS and projected published state fixtures."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from subprocess import run

from cryptogenesis.codec import canonical, digest
from sovereign_compute import evm


HERE = Path(__file__).parent
GAS = 2_000_000


def request(principal, balances, nonces, records, message):
    return {"chain": digest("differential-chain", "disposable"), "height": 1,
            "tip": digest("differential-tip", "disposable"), "static": False, "actor": principal,
            "accounts": ["".join(f"{balance:016x}{nonce:016x}" for balance, nonce in zip(balances, nonces, strict=True))],
            "evm": records, "message": message}


def exercise_cases(contracts, fixtures, compare):
    for case in fixtures["cases"]:
        record = {"nonce": 1, "balance": 0, "code": case["code"], "storage": {}}
        msg = {"to": case["address"], "data": case["data"], "gas": GAS, "value": 0}
        compare(case["name"], request(1, [10000], [0], {case["address"]: record}, msg),
                expected_storage=case["expected_storage"])

    source = json.loads(contracts.read_bytes())["artifacts"]
    balances, nonces = [10000, 0, 0], [0, 0, 0]
    world, deployed = {}, {}
    def step(name, actor, message, **expected):
        result = compare(name, request(actor, balances, nonces, world, message), **expected)
        nonces[actor-1] += 1
        if result["receipt"]["outcome"] == "success":
            world.clear()
            world.update(deepcopy(result["records"]))
            for account, amount in result["balances"].items():
                balances[int(account)-1] = amount
        return result["receipt"]["address"]

    source["Variance"] = json.loads((HERE.parent / "variance-vyper.json").read_bytes())
    for name in ("NativeEscrow", "Variance"):
        deployed[name] = step("create " + name, 1, {"data": source[name]["create"], "gas": GAS, "value": 0})

    def call(name, actor, signature, args=(), *, value=0, **expected):
        words = "".join(f"{arg:064x}" for arg in args)
        msg = {"to": deployed[name], "data": source[name]["selectors"][signature] + words, "gas": GAS, "value": value}
        step(name + "." + signature, actor, msg, **expected)

    a, b = (int(evm.native_address(i),16) for i in (1,2))
    call("Variance", 1, "record(uint256,uint256,uint256)", (5, 9, 4), expected_word=16)
    call("Variance", 1, "variance()", expected_word=16)
    call("Variance", 1, "record(uint256,uint256,uint256)", (9, 5, 4), expected_status="reverted")
    call("Variance", 1, "variance()", expected_word=16)
    call("NativeEscrow", 1, "fund()", value=17)
    call("NativeEscrow", 1, "deposits(address)", (a,), expected_word=17)
    call("NativeEscrow", 1, "withdraw(address,uint256)", (b,7))
    call("NativeEscrow", 1, "withdraw(address,uint256)", (b,11), expected_status="reverted")
    call("NativeEscrow", 1, "deposits(address)", (a,), expected_word=10)


def check_lock(dependencies):
    if (dependencies / "package-lock.json").read_bytes() != (HERE / "package-lock.json").read_bytes():
        raise ValueError("npm dependencies must use the pinned qualification lock")


def reference_message(query, dependencies):
    other = run(["node", str(HERE / "reference.mjs"), str(dependencies)], input=canonical(query),
                capture_output=True, check=True, timeout=30)
    return json.loads(other.stdout)


def compare_effects(result, reference):
    matches = {name: result.get(name) == reference.get(name) for name in ("records", "balances")}
    for name in ("address", "outcome", "output", "gas_used", "logs"):
        matches[name] = result["receipt"].get(name) == reference["receipt"].get(name)
    return matches


def run_campaign(contracts, dependencies):
    check_lock(dependencies)
    fixtures = json.loads((HERE / "published-cases.json").read_bytes())
    cases = []
    def compare(label, query, *, expected_storage=None, expected_status="success", expected_word=None):
        result = evm._worker(query)
        reference = reference_message(query, dependencies)
        matches = compare_effects(result, reference)
        matches["expected_status"] = result["receipt"]["outcome"] == expected_status
        if expected_word is not None:
            matches["expected_return_word"] = result["receipt"]["output"] == f"{expected_word:064x}"
        if expected_storage is not None:
            record = result["records"].get(query["message"]["to"], {})
            matches["published_storage"] = record.get("storage") == expected_storage
        cases.append({"case": label, "checks": matches, "candidate_sha256": sha256(canonical(result)).hexdigest(),
                      "reference_sha256": sha256(canonical(reference)).hexdigest(),
                      "candidate_gas": result["receipt"]["gas_used"], "reference_gas": reference["receipt"]["gas_used"],
                      "outcome": result["receipt"]["outcome"]})
        return result

    exercise_cases(contracts, fixtures, compare)
    return {"schema": "sovereign.prague-message-differential.v1",
            "scope": "Bare Prague messages, account state, selected contract storage from published Prague state tests",
            "primary_engine": {"name": "ethereum-execution", "version": version("ethereum-execution"),
                "adapter_sha256": sha256(Path(evm.__file__).read_bytes()).hexdigest(),
                "worker_sha256": sha256(Path(evm.__file__).with_name("evm_worker.py").read_bytes()).hexdigest()},
            "solidity_artifacts_sha256": sha256(contracts.read_bytes()).hexdigest(),
            "vyper_artifacts_sha256": sha256((HERE.parent / "variance-vyper.json").read_bytes()).hexdigest(),
            "npm_lock_sha256": sha256((HERE / "package-lock.json").read_bytes()).hexdigest(),
            "upstream_fixture_sha256": fixtures["member_sha256"], "cases": cases,
            "all_matched": all(all(case["checks"].values()) for case in cases)}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("npm_installation", type=Path, help="directory with package-lock.json and node_modules")
    options = parser.parse_args()
    result = run_campaign(HERE.parent / "contracts.json", options.npm_installation)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(0 if result["all_matched"] else 1)
