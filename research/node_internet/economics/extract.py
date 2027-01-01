"""Reproduce the minimal aggregate inputs from pinned public files. No code execution."""
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parent


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked(path, pin):
    b = path.read_bytes()
    require(sha256(b).hexdigest() == pin["sha256"], path)
    blob = b"blob %d\0" % len(b) + b
    require(sha1(blob, usedforsecurity=False).hexdigest() == pin["sha"], path)
    return b


def pick(d, columns):
    return {k: d[k] for k in columns.split()}


def extract(raw):
    pins = json.loads((BASE / "sources.json").read_bytes())
    data = {}
    for k, p in pins.items():
        b = checked(raw / k, p)
        data[k] = json.loads(b) if k.endswith(".json") else b.decode()
    c = data["contracts.json"]
    require(c["columns"][:2] == ["t", "quantity"], "order columns")
    orders = {}
    for name in ("flat", "bond"):
        case = c["cases"][name + "/2/0/iid/0/0"]
        rows = case["records"]
        for k in ("attempts", "paid", "loss", "deposit", "held"):
            require(sum(s[k] for s in rows) == case["totals"][k], k)
        for r in rows:
            require([x[0] for x in r["log"]] == list(range(8)), "term")
            require(sum(x[1] for x in r["log"]) == r["attempts"], "volume")
        orders[name] = pick(case["totals"], "attempts paid loss held deposit")
        if name == "bond":
            orders["demand"] = [[x[1] for x in r["log"]] for r in rows]

    fast = {}
    require("4,096 instructions per block" in data["frames.md"], "H5 edition")
    for name, item in data["five.json"]["results"].items():
        tail = data["tail.json"]["scenarios"][name]
        require(tail["csvSHA256"] == item["fullSHA256"], "path mismatch")
        require(tail["lastAcceptance"]["month"] == item["millennium"]["lastAcceptance"], name)
        require(tail["simulatedUSD"]["collections"] == 0, "after-sales income")
        fast[name] = {h: pick(item[h], "instructions blocks verified securityUSD stored traffic")
                      for h in ("century", "millennium")}
        fast[name]["tail"] = dict(months=tail["remainingMonths"],
                                  verified=tail["counts"]["verified"],
                                  cash=tail["lastAcceptance"]["retainedCashUSD"],
                                  debit=tail["debitThroughEndUSD"],
                                  quote=tail["fullQuoteSensitivityUSD"])
    peers, rejoin = data["peers.json"], data["rejoin.json"]
    require(all(o["receipt_sets_match"] and o["unique_state"] == o["unique_tip"] == 1
                and o["distinct_pids"] == o["finality_reopen"] == peers["quorum"]
                for o in peers["observations"]), "peer observations")
    require(rejoin["all_exact_receipts_match"] and rejoin["all_recovered"]
            and peers["heights"][-1]["receipt_count"] == rejoin["receipt_count"], "receipt")
    native = dict(direct=data["batch.json"], quorum=peers["quorum"], roster=peers["roster"],
                  frames=[h["frames"] for h in peers["heights"]],
                  recovery=pick(rejoin, "total_http_attempts total_refusals total_http_bytes "
                                        "total_replicas receipt_count"))
    delta, reclaim = {}, {}
    for name, r in data["delta.json"]["scenarios"].items():
        delta[name] = {a: r[a + "_body_bytes"] + r[a + "_request_target_bytes"]
                       for a in ("baseline", "delta")}
        require(delta[name]["baseline"] - delta[name]["delta"] ==
                r["body_plus_request_target_reduction_numerator"], name)
    for name, a in data["churn.json"]["scenarios"].items():
        require(a["retain"]["transcript"] == a["reclaim"]["transcript"], "readback")
        reclaim[name] = {k: v["body_bytes"] + v["request_target_bytes"] for k, v in a.items()}
    reg = data["committee.py"]
    metric = 'reclamation_churn_transfer_increase_percent_hundredths'
    n = int(re.search('"' + metric + '":([0-9]+)', reg).group(1))
    churn = reclaim["relay_churn_return"]
    require(round(10000 * (churn["reclaim"] - churn["retain"]) / churn["retain"]) == n,
            "committee milestone")
    return dict(orders=orders, fast=fast, native=native, delta=delta, reclaim=reclaim)


if __name__ == "__main__":
    print(json.dumps(extract(Path(sys.argv[1])), sort_keys=True, indent=2))
