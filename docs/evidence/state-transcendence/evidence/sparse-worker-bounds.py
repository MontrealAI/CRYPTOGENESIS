"""Exercise declared sparse broker budgets and the same one-word read at several densities."""

import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    sys.path.insert(0, str(args.source.resolve()))
    from cryptogenesis.codec import CodecError, canonical
    from sovereign_compute.evm import code_commitment, native_address
    from sovereign_compute.prague_state_intent import MAX_SLOT_READS, MAX_SLOT_WRITES

    support = Path(__file__).with_name("sparse-worker-parity.py")
    spec = importlib.util.spec_from_file_location("sparse_worker_fixture", support)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)

    versions = {name: args.source/"sovereign_compute"/file for name,file in (
                ("v4","prague_temporal_worker.py"),("v5","prague_state_worker.py"))}
    target = "42" * 20
    owner = {native_address(1): {"balance": 10_000, "nonce": 0}}
    request = {"actor": 1,"chain": "11"*48+":"+"22"*48,"tip": None,
               "height": 3, "timestamp": 1_780_000_456, "static": True}

    def observed(name, count, code):
        records = owner | {target:{"code":code,"balance":0,"nonce":1,
                                 "storage":{f"{idx:064x}":f"{idx+1:064x}" for idx in range(count)}}}
        intent = {"to":target,"code":code_commitment(code),"data":"","value":0,"gas":2_000_000}
        result, counts = helper.worker_session(versions[name],request|{"message":intent},records,canonical)
        return result, counts

    cohort = []
    for count in (1,16,96,1000,10000):
        trials={}
        for mode in versions:
            try:
                result, observations = observed(mode,count,"5f545f5260205ff3")
            except CodecError as refusal:
                helper.check(mode=="v4" and count>96,"unexpected codec refusal on one-word read")
                trials[mode]={"outcome":"full-row-codec-refusal","reason":str(refusal)}
                continue
            if result.get("limit"):
                helper.check(mode=="v4" and count>96,"unexpected worker limit on one-word read")
                result_state="bounded-refusal"
            else:
                receipt=result["receipt"]
                helper.check(receipt["output"]==f"{1:064x}" and not result["records"] and not result["balances"],
                             "read changed with density or applied effects")
                result_state="exact-read"
                observations["gas"]=receipt["gas_used"]
            trials[mode]={"outcome":result_state,**observations}
        cohort.append({"initial_populated_slots":count,**trials})

    limits=[]
    for count in (MAX_SLOT_READS, MAX_SLOT_READS+1):
        program = "".join(f"61{idx:04x}5450" for idx in range(count))+"00"
        result, observed_counts = observed("v5", MAX_SLOT_READS+1, program)
        limited = result.get("limit", False)
        helper.check(limited == (count>MAX_SLOT_READS) and observed_counts["slot_reads"]==MAX_SLOT_READS,
                     "external word budget did not stop at its exact declared boundary")
        limits.append({"dimension":"authenticated_word_reads","requested":count,"resource_refusal":limited,
                       **observed_counts})

    for count in (MAX_SLOT_WRITES, MAX_SLOT_WRITES+1):
        program = "".join(f"61000161{idx:04x}55" for idx in range(count))+"60015ff3"
        intent = {"data":program,"value":0,"gas":8_000_000}
        result, counts = helper.worker_session(versions["v5"],request|{"static":False,"message":intent},
                                               owner,canonical)
        limited=result.get("limit",False)
        helper.check(limited == (count>MAX_SLOT_WRITES) and counts["slot_reads"]==count,
                     "distinct net write budget did not stop at its exact boundary")
        if not limited:
            (installed,)=result["records"].values()
            helper.check(result["receipt"]["creation"]["runtime_bytes"]==1 and len(installed["slots"])==count,
                         "declared write boundary did not retain exact effects")
        limits.append({"dimension":"net_persistent_word_writes","requested":count,"resource_refusal":limited,**counts})

    report={"status":"PASS_DECLARED_SPARSE_WIRE_AND_EFFECT_BOUNDARIES",
            "scope":"Detached sandboxed worker and exact local message wire lengths. No finality, operating-cost or latency claim.",
            "shared_workload":"Read slot zero and return its exact value through the same native code.",
            "sweep":cohort,"boundaries":limits,
            "worker_sha256":{name:sha256(path.read_bytes()).hexdigest() for name,path in versions.items()}}
    with args.output.open("x") as file:
        json.dump(report,file,indent=2,sort_keys=True)
        file.write("\n")


if __name__=="__main__":
    main()
