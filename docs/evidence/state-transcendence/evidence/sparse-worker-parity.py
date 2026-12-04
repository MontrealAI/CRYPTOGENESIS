"""Replay exact public latest Manager boundary fixtures through the isolated v5 worker."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys


def check(condition, message):
    if not condition:
        raise ValueError(message)


def project(allocation):
    initial = {}
    for raw_address, raw in allocation.items():
        account = {"balance": int(raw["balance"], 16), "nonce": int(raw["nonce"], 16)}
        if raw.get("code"):
            account.update({"code": raw["code"][2:], "storage": {
                f"{int(key,16):064x}":f"{int(value,16):064x}"
                 for key,value in raw.get("storage",{}).items() if int(value,16)}})
        initial[raw_address[2:]] = account
    return initial


def state_hash(world, canonical):
    contracts = {"0x" + address: {"code": account["code"], "nonce": account["nonce"],
                                  "balance": str(account["balance"]), "storage": account["storage"]}
                 for address, account in world.items() if account.get("code")}
    return sha256(canonical(contracts)).hexdigest()


def read_prestate(file):
    import gzip
    with gzip.open(file, "rb") as stream:
        raw = stream.read(2_000_001)
    check(len(raw) <= 2_000_000, "oversized retained fixture")
    return json.loads(raw)


def worker_session(program, request, world, canonical):
    counts = {"account_reads": 0, "slot_reads": 0, "wire_bytes": 0}
    with subprocess.Popen([sys.executable, "-I", "-B", str(program)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as worker:
        try:
            message = request
            accounts, slots = set(), set()
            for _ in range(128 + 512 + 1):
                outgoing = canonical(message) + b"\n"
                counts["wire_bytes"] += len(outgoing)
                worker.stdin.write(outgoing)
                worker.stdin.flush()
                incoming = worker.stdout.readline(2 * 1024**2 + 2)
                counts["wire_bytes"] += len(incoming)
                check(incoming.endswith(b"\n"), "unterminated worker response")
                packet = json.loads(incoming)
                if set(packet) == {"result"}:
                    check(worker.wait(timeout=8) == 0, "isolated worker failed")
                    return packet["result"], counts
                if set(packet) == {"read"}:
                    address = packet["read"]
                    check(address not in accounts, "duplicate account request")
                    accounts.add(address)
                    counts["account_reads"] += 1
                    observed = world.get(address)
                    header = observed
                    if observed is not None and "storage" in observed and program.name=="prague_state_worker.py":
                        header = {name: observed[name] for name in ("balance", "nonce", "code")}
                        header["storage_count"] = len(observed["storage"])
                    message = {"row": header}
                else:
                    check(set(packet) == {"slot"}, "unexpected worker frame")
                    address, key = packet["slot"]
                    check(address in accounts and (address, key) not in slots, "unexpected or duplicate slot read")
                    counts["slot_reads"] += 1
                    slots.add((address, key))
                    message = {"word": world.get(address, {}).get("storage", {}).get(key)}
            raise ValueError("bounded worker frame count exhausted")
        finally:
            if worker.poll() is None:
                worker.kill()


def install(world, records, sparse):
    next_world = deepcopy(world)
    for address, record in records.items():
        if record is None:
            next_world.pop(address, None)
        elif not sparse:
            next_world[address] = record
        else:
            words = next_world.get(address, {}).get("storage", {})
            for key,value in record["slots"].items():
                if value is None:
                    words.pop(key, None)
                else:
                    words[key] = value
            next_world[address] = {field:record[field] for field in ("balance", "nonce", "code")}
            next_world[address]["storage"] = words
    return next_world


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "geth-witness", "geth-verdict", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    sys.path.insert(0, str(args.source))
    from cryptogenesis.codec import canonical
    from sovereign_compute.evm import code_commitment

    witness = read_prestate(args.geth_witness)
    geth = json.loads(args.geth_verdict.read_bytes())["boundaries"]
    historical = args.source/"sovereign_compute"/"prague_temporal_worker.py"
    sparse = args.source/"sovereign_compute"/"prague_state_worker.py"
    versions = [historical, sparse]
    reports = []
    for case, reference in zip(witness, geth, strict=True):
        world = project(case["allocation"])
        manager = case["manager"][2:]
        for boundary in reference["cases"]:
            check(state_hash(world, canonical)==boundary["state_before"], "retained predecessor differs")
            request = {"actor": int(case["employer"][-16:],16),
                       "chain": f"{int(case['chain_id']):016x}"+"0"*80+":"+"0"*96,
                       "tip": "0"*96+":"+"0"*96,"height":27,"timestamp":boundary["timestamp"],"static":False,
                       "message":{"to":manager,"code":code_commitment(world[manager]["code"]),
                                  "data":boundary["calldata"][2:],"gas":2_000_000,"value":0}}
            results = {}
            for candidate, worker in zip((False, True), versions, strict=True):
                result, counts = worker_session(worker, request, world, canonical)
                outcome = result["receipt"]
                updated = install(world, result["records"], candidate)
                check(not result["balances"] and
                      state_hash(updated,canonical)==boundary["state_after"] and
                      outcome["outcome"]==("reverted" if boundary["error"] else "success") and
                      outcome["output"]==boundary["output"], "isolated worker effects differ from Geth")
                results["v5" if candidate else "v4"] = {"gas":outcome["gas_used"], **counts,
                    "delta_records":len(result["records"]),
                    "net_slot_writes":sum(len(delta["slots"]) for delta in result["records"].values()
                                          if delta is not None) if candidate else None}
            check(results["v5"]["gas"]==boundary["gas"],
                  "v5 does not match actual Geth message-gas accounting")
            reports.append({"name":case["name"],"timestamp":boundary["timestamp"],"geth_gas":boundary["gas"],
                            "expected_application_state":boundary["state_after"],"gas_compatibility":True,
                            "effect_compatibility":True, **results})
    result = {"status":"PASS_DETACHED_V5_EXACT_GETH_BOUNDARY_EFFECTS_AND_GAS", "rows":reports,
              "scope":"Previously retained public v1.20.2 fixture, detached research workers, native height constant at 27.",
              "versions":{path.name:sha256(path.read_bytes()).hexdigest() for path in versions},
              "wire_totals":{name:sum(row[name]["wire_bytes"] for row in reports) for name in ("v4","v5")}}
    with args.output.open("x") as destination:
        json.dump(result, destination, indent=2, sort_keys=True)
        destination.write("\n")


if __name__=="__main__":
    main()
