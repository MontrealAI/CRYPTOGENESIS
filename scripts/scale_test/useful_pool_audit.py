"""Check the pinned TEST diagnostic's recorded arithmetic, not live qualification.

The generating run separately replays the native history. This reader checks
the durable public measurements without inferring signatures from summaries.
"""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import useful_pool_192 as run
from qualification.validation_transcendence import require

KINDS = ("local", "cross", "job")
INPUTS = ("plan", "opening", *(f"window-{i}" for i in range(6)))
FILES = ("busy_192", "busy_plan", "pool_bench", "rehearsal_control", "useful_pool", "useful_pool_192")


def totals(n, paid=0, isolated=False):
    return dict(domains=n, supply=run.TOTAL, application_escrow=0, in_transit=20*n if isolated else 0,
                spendable=run.TOTAL-(20*n if isolated else 0), entitlements=dict(
                    settled=0 if isolated else n+paid, refunded=0 if isolated else n, claimed=0,
                    cancelled=0, pending=2*n if isolated else 0))


def audit(folder, receipt_sha256, wheel, smoke=False):
    def read(name):
        return (folder / f"{name}.json").read_bytes()

    raw = read("receipt")
    require(sha256(raw).hexdigest() == receipt_sha256, "wrong terminal receipt")
    r = json.loads(raw)
    original = {name: read(name) for name in INPUTS}
    pins = {f"{k}.json": sha256(v).hexdigest() for k, v in original.items()}
    require(run.b.pin(pins) == r["evidence_sha256"], "changed measurement")
    data = {name: json.loads(value) for name, value in original.items()}
    return review(data, r, wheel, smoke)


def review(data, r, wheel, smoke):
    plan, opening = data["plan"], data["opening"]
    n = plan["shape"]["pools"]
    require(type(n) is int and n in (2, 3, 4) and (not smoke or n == 2), "wrong group")
    spec = run.b.Screen(n, 9 if smoke else dict(run.CASES)[n])
    require(plan["shape"] == vars(spec) and plan["smoke"] is r["smoke"] is smoke
            and plan["scope"] == "Offline signed TEST microbenchmark only"
            and len(plan["cpu"]) == 1 and plan["provider"] == run.b.PROVIDER and plan["wheel"] == wheel
            and plan["limits"] == run.LIMITS and plan["duty_seed"] == run.DUTY and plan["supply"] == run.TOTAL
            and plan["traces"] == list(run.traces(n)) and r["operators"] == r["live_credit"] == 0
            and r["qualification"] is False, "scope, shape, workload or build mismatch")
    require(plan["code"] == {f"{f}.py": run.b.digest(HERE / f"{f}.py") for f in FILES},
            "different benchmark code")
    last = 2*(spec.members-4) + 9 + 2*(spec.epochs-2)
    require(opening["isolated"] == totals(n, isolated=True) and opening["opened"] == totals(n)
            and opening["duplicate_refusals"] == [["domain_claim","domain_cancel","domain_settle","domain_refund"]]*n,
            "wrong isolation or lifecycle decisions")
    require(len(opening["duties"]) == n and all(
            d["slot"] == i and d["members"] == d["performed"] == spec.members and 0 < d["included"] <= spec.members
            and d["duties"] == spec.count and d["end"] == last and d["start"] == last-43
            for i, d in enumerate(opening["duties"])), "incomplete coverage")
    rows, crossed, measured_cpu, measured_bytes = [], 0, 0, 0
    by_class = {kind: Counter() for kind in KINDS}
    previous_size = 0
    for i, trace in enumerate(plan["traces"]):
        w = data[f"window-{i}"]
        events = w["events"]
        checked = run.score(trace, events, w["cpu_ns"])
        crossed += i%3 + 1
        require(all(w[k] == v for k, v in {**trace, **checked}.items()) and w["totals"] == totals(n, crossed)
                and w["wall_ns"] >= max(w["span_ns"], events[-1]["end"]) and w["public_bytes"] > previous_size
                and all(a["end"] <= b["begin"] for a,b in zip(events, events[1:]))
                and w["cpu_ns"] >= sum(e["cpu_ns"] for e in events), "unreconciled load")
        previous_size = w["public_bytes"]
        for e in events:
            require(e["cpu_ns"] > 0 and e["relay_bytes"] > 0, "missing service costs")
            by_class[e["kind"]].update(cpu_ns=e["cpu_ns"], relay_bytes=e["relay_bytes"], closed=1,
                                      on_time=int(e["end"] <= w["span_ns"]))
            measured_bytes += e["relay_bytes"]
        measured_cpu += w["cpu_ns"]
        rows.append(dict(**checked, mix=trace["mix"], span_ns=w["span_ns"], cpu_ns=w["cpu_ns"]))
    height = last + 5 + 108//n
    heads = r["recovered"]["checkpoints"]
    require(r["terminal"] == r["recovered"]["totals"] == totals(n, 12) and r["blocks"] == n*height
            and r["counts"] == [{k: 12//n for k in KINDS}]*n and r["relay_bytes"] > measured_bytes
            and r["cpu_ns"] >= opening["cpu_ns"] + measured_cpu and r["recovery_ns"] > 0
            and r["public_bytes"] > previous_size and r["wall_ns"] >= opening["wall_ns"] + r["recovery_ns"]
            + sum(data[f"window-{i}"]["wall_ns"] for i in range(6))
            and len(heads) == len(r["exits"]) == n and len({h["chain_id"] for h in heads}) == n
            and all(e["tip"] == h["tip"] and h["height"] == e["height"] == height
                    for e,h in zip(r["exits"], heads)), "incomplete terminal evidence")
    return dict(scope="Recorded TEST measurements only", shape=plan["shape"], smoke=smoke, live_credit=0,
                windows=rows, classes=by_class, measured_cpu_ns=measured_cpu, total_cpu_ns=r["cpu_ns"],
                recovery_ns=r["recovery_ns"], blocks=r["blocks"])


def challenge(folder, wheel, smoke):
    """Test semantic readback even after deliberately disregarding outer hashes."""
    originals = {k: json.loads((folder / f"{k}.json").read_bytes()) for k in (*INPUTS, "receipt")}
    cases = (
        (("receipt", "qualification"), True),
        (("receipt", "blocks"), 0),
        (("receipt", "counts", 0, "job"), 100),
        (("receipt", "recovered", "totals", "supply"), 120001),
        (("receipt", "exits", 0, "tip"), "unbound"),
        (("opening", "duties", 0, "performed"), 0),
        (("opening", "duplicate_refusals", 0), []),
        (("opening", "isolated", "in_transit"), 0),
        (("plan", "limits", "job_ns"), 999*run.S),
        (("plan", "traces", 0, "offers", 0, "kind"), "other"),
        (("window-0", "events", 0, "finality"), []),
        (("window-0", "flags"), ["false pass"]),
        (("window-1", "wall_ns"), 0),
        (("window-1", "events", 0, "relay_bytes"), 0),
        (("window-2", "totals", "application_escrow"), 15),
        (("window-3", "late"), -1),
        (("window-4", "on_time"), {"job": 60}),
        (("window-5", "events", 1, "end"), 0),
    )
    for path, value in cases:
        packet = deepcopy(originals)
        part = packet
        for key in path[:-1]:
            part = part[key]
        part[path[-1]] = value
        try:
            review(packet, packet["receipt"], wheel, smoke)
        except ValueError:
            continue
        raise ValueError(f"accepted altered record at {path}")
    return len(cases)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--receipt-sha256", required=True)
    cli.add_argument("--wheel-sha256", required=True)
    cli.add_argument("--smoke", action="store_true")
    args = cli.parse_args()
    report = audit(args.folder, args.receipt_sha256, args.wheel_sha256, args.smoke)
    report["alterations_refused"] = challenge(args.folder, args.wheel_sha256, args.smoke)
    print(json.dumps(report, sort_keys=True, indent=2))
