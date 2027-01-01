"""Read published numerical extracts or check them against ten pinned MLPerf files.
No connection, action on approvals, or model import. Python 3.10+.
"""
import csv
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "sources.json").read_bytes())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def from_source(folder):
    raw = {}
    for src in SOURCES["sources"]:
        name = src["file"]
        data = (folder / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == src["sha256"], name)
        raw[name] = data.decode()
    require(len(raw) == 10, "expected eight logs and both summaries")
    rows = []
    versions = {
        "6.0": json.loads(raw["summary_results.json"]),
        "6.1": csv.DictReader(raw["summary.csv"].splitlines()),
    }
    for v, table in versions.items():
        for row in table:
            # The column names differ between releases.
            vendor, platform, model, kind = [row.get(a, row.get(b)) for a, b in (
                ("Submitter","Organization"), ("Platform","Platform"),
                ("MlperfModel","Model"), ("Scenario","Scenario"))]
            if vendor not in ("Intel", "Supermicro") or model != "llama3.1-8b" or platform != "1-node-2S-GNR_128C":
                continue
            for a, b, expected in (
                ("Category","Division","closed"), ("Suite","SystemType","datacenter"),
                ("Availability","Availability","available"), ("Processor","host_processor_model_name","Intel(R) Xeon(R) 6980P"),
                ("Nodes","number_of_nodes","1"), ("host_processors_per_node","host_processors_per_node","2"),
                ("host_processor_core_count","host_processor_core_count","128"), ("Total Accelerators","total_accelerators","0"),
                ("Performance_Units","Units","Tokens/s"), ("has_power","has_power","False"),
                ("weight_data_types","weight_data_types","INT8"), ("errors","errors","0"), ("inferred","inferred","0")):
                require(str(row.get(a, row.get(b))) == expected, f"{v} {vendor} {a}")
            name = f"{v}-{vendor}-{kind}.txt"
            log = raw[name]
            require("Result is : VALID" in log and f"Scenario : {kind}" in log and "sample_concatenate_permutation was set to true" in log, name)
            def number(pattern, text=log):
                return re.search(pattern + r"\s*:\s*([0-9.]+)", text, re.I).group(1)
            rate = str(row.get("Performance_Result", row.get("Result")))
            printed = number("tokens per second")
            require(abs(Fraction(rate) - Fraction(printed)) <= Fraction(1,200), f"rounded log rate {name}")
            rows.append({
                "version":v, "submitter":vendor, "mode":kind, "tokens_per_second":rate,
                "log_tokens_per_second":printed, "rouge1":number("ROUGE1", row["Accuracy"]),
                "performance_sample_count":number("performance_sample_count"),
                "qsl_rng_seed":number("qsl_rng_seed"),
            })
    return sorted(rows, key=lambda r: (r["version"], r["submitter"], r["mode"]))


def audit(records):
    rates = {(r["version"],r["submitter"],r["mode"]):Fraction(r["tokens_per_second"]) for r in records}
    require(len(rates) == len(records) == 8, "expected eight distinct cells")
    require({r["performance_sample_count"] for r in records} == {"13368"}, "sample count")
    def remaining(a,b):
        return math.ceil(7500+2500*a/b)
    results = {}
    for vendor in ("Intel","Supermicro"):
        for kind in ("Offline","Server"):
            a, b = [rates[v,vendor,kind] for v in ("6.0","6.1")]
            results[vendor+kind] = {"pctGain":round(float(100*(b/a-1)),4),"remainingBps":remaining(a,b)}
    bps = results["IntelOffline"]["remainingBps"]
    results["relativeToCurrentPeerBps"] = remaining(rates["6.1","Supermicro","Offline"],rates["6.1","Intel","Offline"])
    stress = json.loads((HERE.parent/"engine"/"stress.json").read_bytes())
    case, = [x for x in stress if x["id"] == "xeon-offline-transfer"]
    c, = case["changes"]
    require(case["frame"]=="none" and c["value"] == bps == 9104 and c["parameter"] == "computeBps"
        and c["evidence"] == [SOURCES["id"]] and (c["effective"], c["until"]) == ("2027-01","2028-01"), "stress does not match evidence")
    live = json.loads((HERE.parent/"engine"/"live.json").read_bytes())
    require(all(SOURCES["id"] not in c["evidence"] for c in live["changes"]), "unjustified transfer")
    return results


if __name__ == "__main__":
    extract = HERE / "benchmark.csv"
    with extract.open() as f:
        records = list(csv.DictReader(f))
    if len(sys.argv) == 2:
        require(from_source(Path(sys.argv[1])) == records, "source rows differ")
        print("10 source files matched")
    elif len(sys.argv) != 1:
        raise SystemExit("usage: python3 -IB benchmark.py [directory-with-source-files]")
    print(json.dumps(audit(records), indent=2))
