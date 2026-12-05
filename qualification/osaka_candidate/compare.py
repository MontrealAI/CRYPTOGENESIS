"""Qualify Osaka projections against the frozen two-client comparison."""

from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from sovereign_compute import evm


HERE = Path(__file__).resolve().parent
TARGET = "44" * 20
ORIGIN = evm.native_address(1)
ZERO = "00" * 32
P256 = "00" * 18 + "0100"
MODEXP = "00" * 19 + "05"
VECTOR_HASH = "5173ab621ca43699ee55aaaa5e835271dbce825dfffe84b7090bc9f1bf0e939e"


def fingerprint(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def word(value):
    return f"{value:064x}"


def proposal(code, *, to=TARGET, data="", gas=100_000, static=False):
    message = {"data": data, "gas": gas, "value": 0}
    accounts = {}
    if to is not None:
        message.update(to=to, code=evm.code_commitment(code))
        if code:
            accounts[to] = {"code": code, "nonce": 1, "balance": 0, "storage": {}}
    return {"sender": {"nonce": 0, "balance": 100_000}, "static": static,
            "accounts": accounts, "message": message}


def fixtures(path):
    if fingerprint(path) != VECTOR_HASH:
        raise ValueError("the original P256 vector member differs from the registered SHA-256")
    records = json.loads(path.read_bytes())
    vector, = list(records.values())
    tx = vector["transaction"]
    p256 = tx["data"][0][2:]
    if tx["to"][2:] != P256 or len(p256) != 320:
        raise ValueError("invalid P256 fixture scope")
    returning = "60005260206000f3"
    modexp = word(1) * 3 + "02050d"
    program = "602a600055602a600052600160206000a160206000f3"
    return {
        "shared-return": proposal("6001" + returning),
        "clz-zero": proposal("60001e" + returning),
        "clz-one": proposal("60011e" + returning),
        "clz-high-bit": proposal("7f" + word(1 << 255) + "1e" + returning),
        "clz-bounded-gas": proposal("60011e" + returning, gas=22),
        "p256-valid": proposal("", to=P256, data=p256),
        "p256-truncated": proposal("", to=P256, data=p256[:-2]),
        "p256-bounded-gas": proposal("", to=P256, data=p256, gas=6899),
        "modexp-minimum": proposal("", to=MODEXP, data=modexp),
        "modexp-underpriced": proposal("", to=MODEXP, data=modexp, gas=499),
        "storage-log-commit": proposal(program),
        "storage-rollback": proposal("602a60005560006000fd"),
        "create": proposal("", to=None, data="600a600c600039600a6000f3600160005260206000f3"),
    }


def geth_config(request):
    names = ("homesteadBlock daoForkBlock eip150Block eip155Block eip158Block eip170Block "
             "byzantiumBlock constantinopleBlock petersburgBlock istanbulBlock muirGlacierBlock berlinBlock "
             "londonBlock arrowGlacierBlock grayGlacierBlock mergeNetsplitBlock shanghaiTime cancunTime "
             "pragueTime osakaTime terminalTotalDifficulty")
    config = dict.fromkeys(names.split(), 0)
    config.update(chainId=1, blobSchedule={name: {"target": target, "max": max_, "baseFeeUpdateFraction": fee}
                   for name, target, max_, fee in [("cancun", 3, 6, 3338477), ("prague", 6, 9, 5007716),
                                                   ("osaka", 6, 9, 5007716)]})
    accounts = {"0x" + key: {"balance": hex(row["balance"]), "nonce": hex(row["nonce"]), "code": "0x" + row["code"],
                             "storage": {"0x" + slot: "0x" + value for slot, value in row["storage"].items()}}
                for key, row in request["accounts"].items()}
    sender = request["sender"]
    accounts["0x" + ORIGIN] = {"balance": hex(sender["balance"]), "nonce": hex(sender["nonce"])}
    return {"config": config, "gasLimit": hex(request["message"]["gas"]), "baseFeePerGas": "0x0",
            "timestamp": "0x1", "difficulty": "0x0", "alloc": accounts}


def client_run(arguments, *, data=None):
    return subprocess.run(arguments, input=json.dumps(data).encode() if data is not None else None,
                          capture_output=True, timeout=25, check=False)


def worker(request):
    return client_run([sys.executable, "-I", "-B", str(HERE / "worker.py")], data=request)


def geth(executable, request, directory):
    message = request["message"]
    path = directory / "prestate.json"
    path.write_text(json.dumps(geth_config(request)))
    command = [str(executable), "run", "--prestate", str(path), "--trace", "--trace.format", "json",
               "--sender", ORIGIN, "--gas", str(message["gas"])]
    if "to" in message:
        command += ["--receiver", message["to"], "--input", message["data"]]
    else:
        command += ["--create", message["data"]]
    result = client_run(command)
    summaries = [line for line in (result.stdout + b"\n" + result.stderr).splitlines() if line.startswith(b'{"output"')]
    if not summaries:
        return None, result
    final = json.loads(summaries[-1])
    return {"outcome": "reverted" if final.get("error") else "success", "output": final["output"],
            "gas_used": int(final["gasUsed"], 16)}, result


def projection(value):
    return {key: value[key] for key in ("outcome", "output", "gas_used")}


def matches_ethereumjs(left, right):
    if left["receipt"] != right["receipt"]:
        return False
    empty = {"balance": 0, "nonce": 0, "code": "", "storage": {}}
    for address, expected in right["accounts"].items():
        actual = left["accounts"].get(address, empty)
        expected = expected | {"storage": {slot: val for slot, val in expected["storage"].items() if val != ZERO}}
        if actual != expected:
            return False
    return set(left["accounts"]) <= set(right["accounts"])


def main():
    options = ArgumentParser(description=__doc__)
    options.add_argument("--geth", required=True, type=Path)
    options.add_argument("--out", required=True, type=Path)
    arguments = options.parse_args()
    executable = arguments.geth.resolve()
    specification = json.loads((HERE / "contract.json").read_bytes())
    if (fingerprint(executable) != specification["geth"]["sha256"]
            or fingerprint(HERE / "package-lock.json") != specification["ethereumjs"]["lock_sha256"]):
        raise ValueError("reference executable or dependency lock differs from the registered source")
    required = specification["ethereumjs"]["vm"]
    installed = json.loads((HERE / "node_modules/@ethereumjs/vm/package.json").read_bytes())["version"]
    if installed != required:
        raise ValueError("install the exact locked EthereumJS VM")
    cases = fixtures(HERE / "p256-entry-fixture.json")
    if list(cases) != specification["cases"]:
        raise ValueError("case set differs from its registration")
    arguments.out.mkdir(parents=True)
    observed = lambda request: sorted({ORIGIN, *request["accounts"], *([request["message"]["to"]] if "to" in request["message"] else [])})
    cohort = [{"name": name, "request": test, "addresses": observed(test), "slots": [ZERO]} for name, test in cases.items()]
    js = client_run(["node", str(HERE / "reference.mjs")], data=cohort)
    (arguments.out / "ethereumjs.stdout").write_bytes(js.stdout)
    (arguments.out / "ethereumjs.stderr").write_bytes(js.stderr)
    js.check_returncode()
    js_results = json.loads(js.stdout)
    rows = {}
    with TemporaryDirectory() as working:
        for name, request in cases.items():
            native = worker(request)
            (arguments.out / (name + ".candidate.stderr")).write_bytes(native.stderr)
            candidate = json.loads(native.stdout) if not native.returncode else None
            geth_receipt, geth_result = geth(executable, request, Path(working))
            (arguments.out / (name + ".geth.trace.jsonl")).write_bytes(geth_result.stdout)
            (arguments.out / (name + ".geth.stderr")).write_bytes(geth_result.stderr)
            other = js_results[name]
            rows[name] = {"candidate": candidate, "geth": geth_receipt, "ethereumjs": other,
                          "geth_match": candidate is not None and projection(candidate["receipt"]) == geth_receipt,
                          "ethereumjs_match": candidate is not None and matches_ethereumjs(candidate, other)}
    control_inputs = {
        "changed-code-commitment": cases["shared-return"] | {"message": cases["shared-return"]["message"] | {"code": evm.code_commitment("00")}},
        "oversized-projection": cases["shared-return"] | {"accounts": {f"{i:040x}": {"balance": 0, "nonce": 0, "code": "", "storage": {}} for i in range(17)}},
        "value-overdraft": cases["shared-return"] | {"message": cases["shared-return"]["message"] | {"value": 100_001}},
        "static-store-no-effect": cases["storage-log-commit"] | {"static": True},
    }
    controls = {}
    for name, request in control_inputs.items():
        result = worker(request)
        (arguments.out / (name + ".candidate.stderr")).write_bytes(result.stderr)
        value = json.loads(result.stdout) if not result.returncode else None
        if name == "static-store-no-effect":
            passed = (value is not None and value["receipt"]["outcome"] == "reverted" and not value["receipt"]["logs"]
                      and value["accounts"][TARGET] == request["accounts"][TARGET])
        else:
            messages = {"changed-code-commitment": "committed predecessor code", "oversized-projection": "projection or static flag bound",
                        "value-overdraft": "insufficient predecessor funds"}
            passed = result.returncode != 0 and messages[name] in result.stderr.decode()
        controls[name] = {"passed": passed, "worker_returncode": result.returncode}
    mismatches = [name for name, row in rows.items() if not (row["geth_match"] and row["ethereumjs_match"])]
    verdict = not mismatches and all(row["passed"] for row in controls.values()) and list(controls) == specification["controls"]
    result = {"verdict": "PASS" if verdict else "NO-GO", "scope": specification["scope"],
              "contract_sha256": fingerprint(HERE / "contract.json"), "lock_sha256": fingerprint(HERE / "linux-x86_64-cp312.lock.txt"),
              "worker_sha256": fingerprint(HERE / "worker.py"), "geth_sha256": fingerprint(executable),
              "projected_requests": cases, "mismatches": mismatches, "cases": rows, "controls": controls}
    (arguments.out / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f"{result['verdict']}: {len(rows) - len(mismatches)}/{len(rows)} cases; "
          f"{sum(row['passed'] for row in controls.values())}/{len(controls)} controls")
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
