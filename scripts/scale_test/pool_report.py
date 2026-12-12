"""Audit redacted joint-screen measurements. No live ranking or admission API."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from io import StringIO
import json
import math
from pathlib import Path
import re
from statistics import median
import sys
from zipfile import ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pool_bench as b
from qualification.validation_transcendence import require

DISCOVERY = "f84ab176892fd42238c11540d47557a5791375218b648aaa2e41551944d24c77"
STANDALONE = "c7e0403725ad0169a99258ac38ed06478424d786189e9b6293d5ce7a53e1dd2a"
REPEATS = [(2, 49), (2, 96), (3, 64), (4, 48)]
CASES = [(n, m, b.SEEDS[0]) for n, m in b.SIGNED] + [(n, m, s) for n, m in REPEATS for s in b.SEEDS[1:]]
TAG = "offline TEST only"
S = b.SECOND


def read(raw):
    obj = json.loads(raw)
    require(b.encode(obj) == raw, "receipt must be canonical")
    return obj


def count(x, low=1):
    require(type(x) is int and x >= low, "bad counter")
    return x


def digest(x):
    require(type(x) is str and re.fullmatch("[0-9a-f]{64}", x), "missing digest")
    return x


def percentile(values, q):
    return sorted(values)[math.ceil(len(values)*q/100)-1]/1e6


def metrics(spec, plan, result):
    jobs, step = plan["jobs"], plan["period_ns"]
    n, period = len(jobs), len(jobs)*step
    require(result["name"] == plan["name"] and len(result["samples"]) == n, "wrong window")
    cpu, wall = count(result["cpu_ns"]), count(result["wall_ns"])
    require(wall >= period and cpu <= wall+10**7, "invalid wall or CPU clock")
    paid, cost = Counter(), Counter()
    lat, finality, wait = [], [], []
    wire = last = 0
    for i, ((kind, slot), rec) in enumerate(zip(jobs, result["samples"], strict=True)):
        due = i*step
        begin, last_end = count(rec["begin_ns"], 0), count(rec["end_ns"])
        require(max(last, due) <= begin < last_end <= wall, "early, overlapping or missing operation")
        last = last_end
        lat.append(last-due)
        wait.append(begin-due)
        cost[kind] += count(rec["cpu_ns"])
        blocks = [count(x) for x in rec["finality_ns"]]
        require(len(blocks) == (1 if kind == "local" else 3) and sum(blocks) <= last-begin, "wrong closure")
        finality.extend(blocks)
        wire += count(rec["relay_bytes"], int(spec.pools > 1))
        if last <= period:
            paid[kind] += 1
    require(sum(cost.values()) <= cpu and (spec.pools > 1 or wire == 0), "unreconciled process counters")
    on_time = paid.total()
    demand = cpu / period
    limit = "CPU demand exceeds one core" if demand > 1 else (
        "deadline spill, sustained limit unresolved" if on_time < n else "offered load")
    # Charge the entire measured service and drain to on-window completions, including verifier CPU.
    return dict(scope=TAG, pools=spec.pools, members=spec.members, population=spec.pools*spec.members,
                workload=result["name"], offered_s=S/step, arrivals=n, window_s=period/S, local=paid["local"],
                cross=paid["cross"], closed=on_time, closed_s=on_time*S/period, backlog=n-on_time,
                backlog_s=(n-on_time)*S/period, drain_s=max(0, last-period)/S, cpu_s=cpu/S,
                required_cores=demand, observed_limit=limit,
                local_per_cpu_h=paid["local"]*3600*S/cpu, cross_per_cpu_h=paid["cross"]*3600*S/cpu,
                total_per_cpu_h=on_time*3600*S/cpu, relay_bytes_per_drained=wire/n, wan_bytes_per_settlement=None,
                local_service_cpu_s=cost["local"]/S, cross_service_cpu_s=cost["cross"]/S,
                p95_finality_ms=percentile(finality,95), p99_finality_ms=percentile(finality,99),
                p95_settlement_ms=percentile(lat,95), p99_settlement_ms=percentile(lat,99),
                p95_queue_ms=percentile(wait,95), rankable=False)


def totals(n, settled=0, pending=False):
    if n == 1:
        return dict(supply=1000, spendable=1000)
    transit = 20*n if pending else 0
    decisions = dict(cancelled=0, claimed=0, pending=2*n if pending else 0, refunded=0 if pending else n,
                     settled=0 if pending else settled)
    return dict(domains=n, application_escrow=0, in_transit=transit, supply=1000*n, spendable=1000*n-transit,
                entitlements=decisions)


def audit(plan, receipt, case):
    n, m, seed = case
    spec = b.Screen(n, m)
    require(case in CASES and receipt["plan_sha256"] == b.pin(plan), "wrong case or plan")
    require(len(plan["cpu"]) == 1, "unexpected worker allocation")
    count(plan["cpu"][0], 0)
    want = dict(scope="single-admin offline TEST", seed=seed, shape=vars(spec), base=b.BASE, wheel=b.WHEEL,
                libcrypto=b.PROVIDER, harness=plan["harness"], cpu=plan["cpu"],
                workloads=list(b.workload(n, seed)), operator_starts=0, live_credit=0, rankable=False)
    require(b.encode(plan) == b.encode(want) and
            (plan["harness"] == STANDALONE or (n > 1 and seed == b.SEEDS[0] and plan["harness"] == DISCOVERY)),
            "unauthorized profile, scope or build")
    require(len(set(map(digest, receipt["draws"]))) == len(receipt["draws"]) == len(receipt["proofs"]) == n,
            "missing or duplicate schedule")
    digest(receipt["public_inventory_sha256"])
    heights = [2*m + (50 if n > 1 else 45)]*n
    crosses = 0
    rows = []
    for w, result in zip(plan["workloads"], receipt["windows"], strict=True):
        row = metrics(spec, w, result)
        rows.append(dict(row, seed=seed))
        for kind, source in w["jobs"]:
            heights[source] += 1
            if kind == "cross":
                heights[source] += 1
                heights[(source+1) % n] += 1
                crosses += 1
    for k, expect in (("isolated", totals(n, pending=True) if n > 1 else {}),
                      ("opening", totals(n, n)), ("terminal", totals(n, n+crosses))):
        require(b.encode(receipt[k]) == b.encode(expect), "invalid entitlement or balance record")
    chains, votes = set(), set()
    for slot, p in enumerate(receipt["proofs"]):
        checkpoint = p["checkpoint"]
        chains.add(checkpoint["chain_id"])
        votes.add(digest(p["votes_sha256"]))
        require(all(re.fullmatch("[a-f0-9]{96}:[a-f0-9]{96}", checkpoint[k])
                    for k in ("chain_id","state_root","tip")) and count(checkpoint["height"]) == heights[slot],
                "wrong terminal checkpoint")
        require(count(p["duties"]) == spec.count and count(p["voters"]) == m and count(p["included"]) <= m
                and p["exit"] in spec.roles(slot) and p["refused"] ==
                (["domain_claim", "domain_cancel", "domain_settle", "domain_refund"] if n > 1 else []),
                "incomplete fixture coverage, exit or duplicate tests")
    require(len(chains) == len(votes) == n, "reused chain or votes")
    whole = count(receipt["campaign_cpu_ns"])
    require(sum(r["cpu_s"] for r in rows) < whole/S and
            count(receipt["recovery_ns"]) < count(receipt["campaign_ns"]) and
            count(receipt["load_growth_bytes"]) < count(receipt["workspace_bytes"]), "bad campaign accounting")
    for row in rows:
        row.update(peak_rss_kib=count(receipt["peak_rss_kib"]), workspace_bytes=receipt["workspace_bytes"],
                   load_growth_bytes=receipt["load_growth_bytes"], recovery_s=receipt["recovery_ns"]/S,
                   campaign_cpu_s=whole/S, campaign_wall_s=receipt["campaign_ns"]/S,
                   campaign_local_per_cpu_h=sum(x["local"] for x in rows)*3600*S/whole,
                   campaign_cross_per_cpu_h=sum(x["cross"] for x in rows)*3600*S/whole,
                   receipt_sha256=b.pin(receipt))
    return rows


def csv_bytes(rows):
    stream = StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: round(v, 6) if type(v) is float else v for k,v in row.items()})
    return stream.getvalue().encode()


def summaries(rows):
    by = defaultdict(list)
    for row in rows:
        by[(row["pools"], row["members"], row["workload"])].append(row)
    for (n, m, name), items in sorted(by.items()):
        sample = dict(scope=TAG, pools=n, members=m, population=n*m, workload=name, runs=len(items),
                      windows_with_backlog=sum(r["backlog"] > 0 for r in items), rankable=False)
        for field in ("closed_s", "cpu_s", "local_per_cpu_h", "cross_per_cpu_h", "total_per_cpu_h",
                      "backlog_s", "p95_settlement_ms", "p99_settlement_ms", "p95_finality_ms", "p99_finality_ms",
                      "required_cores", "peak_rss_kib", "load_growth_bytes", "workspace_bytes", "recovery_s", "campaign_cpu_s",
                      "relay_bytes_per_drained"):
            values = [r[field] for r in items]
            for key, fn in (("min", min), ("median", median), ("max", max)):
                sample[field+"_"+key] = fn(values)
        yield sample


def contrasts(rows):
    by = {(r["pools"],r["members"],r["seed"],r["workload"]):r for r in rows}
    for family, series in [("count", [(1,49),(2,49),(4,49),(8,49)]),
                           ("near", [(2,100),(3,64),(4,49)]), ("exact", [(2,96),(3,64),(4,48)]),
                           ("size", [(1,m) for m in b.SIZES])]:
        for a, z in zip(series, series[1:]):
            for (n,m,seed,name), right in by.items():
                left = by.get((*a, seed, name))
                if (n,m) != z or not left or (a[0] == 1 and n > 1 and name != "local"):
                    continue
                require(left["arrivals"] == right["arrivals"] and left["offered_s"] == right["offered_s"],
                        "unmatched total offers")
                yield dict(scope=TAG, family=family, seed=seed, workload=name, start=f"{a[0]}x{a[1]}",
                           end=f"{n}x{m}", population_delta=n*m-a[0]*a[1], pools_added=n-a[0],
                           delta_closed_s=right["closed_s"]-left["closed_s"],
                           delta_load_cpu_s=right["cpu_s"]-left["cpu_s"],
                           delta_efficiency=right["total_per_cpu_h"]-left["total_per_cpu_h"],
                           delta_campaign_cpu_s=right["campaign_cpu_s"]-left["campaign_cpu_s"],
                           delta_recovery_s=right["recovery_s"]-left["recovery_s"],
                           delta_rss_kib=right["peak_rss_kib"]-left["peak_rss_kib"],
                           delta_workspace_bytes=right["workspace_bytes"]-left["workspace_bytes"],
                           delta_backlog=right["backlog"]-left["backlog"], rankable=False)


def folder(case):
    n,m,s = case
    return f"{n}x{m}" + ("" if s == b.SEEDS[0] else "-"+s[-1])


def archive(files):
    from io import BytesIO
    from zipfile import ZIP_DEFLATED
    out = BytesIO()
    with ZipFile(out,"w") as target:
        for name, data in sorted(files.items()):
            target.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def build(fetch):
    files, rows, seen = {}, [], set()
    files["schedule.jsonl"] = fetch("schedule.jsonl")
    require(sha256(files["schedule.jsonl"]).hexdigest() ==
            "8b4883b639a8b6a27a5ecc5e384a2a546c375cdd903e214bc3cc0cae09330b91", "unmatched full schedule")
    for case in CASES:
        base = folder(case) + "/"
        for name in ("plan.json","receipt.json"):
            files[base+name] = fetch(base+name)
        plan, receipt = (read(files[base+name]) for name in ("plan.json","receipt.json"))
        rows.extend(audit(plan, receipt, case))
        for p in receipt["proofs"]:
            chain_id = p["checkpoint"]["chain_id"]
            require(chain_id not in seen, "reused chain between seeds or cases")
            seen.add(chain_id)
    files["windows.csv"] = csv_bytes(rows)
    files["summary.csv"] = csv_bytes(list(summaries(rows)))
    files["contrasts.csv"] = csv_bytes(list(contrasts(rows)))
    files["SHA256SUMS"] = "".join(f"{sha256(v).hexdigest()}  {k}\n" for k,v in sorted(files.items())).encode()
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, help="write a fresh redacted archive from a run directory")
    parser.add_argument("--sha256", help="external archive pin required to check a saved ZIP")
    args = parser.parse_args()
    if args.output:
        files = build(lambda name: (args.source/name).read_bytes())
        with args.output.open("xb") as z:
            z.write(archive(files))
        print("offline archive", b.digest(args.output))
    else:
        require(args.sha256 == b.digest(args.source), "archive pin mismatch")
        with ZipFile(args.source) as z:
            files = build(z.read)
            require(sorted(z.namelist()) == sorted(files) and all(z.read(k) == v for k,v in files.items()),
                    "archive differs from recomputed metrics")
        print("offline measurements reconciled", len(CASES), "cases, zero live credit")
