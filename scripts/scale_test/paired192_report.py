"""Replay the same-host arm receipts, then compare identical workload cells only."""
import argparse
from itertools import combinations
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paired192_host as host
from paired192_inputs import audit, b, s, paired, S, IDLE, ORDER, REPEATS, require, roster, crosscheck
from pool_report import read, csv_bytes

LABELS = crosscheck.LAYOUTS


def telemetry(samples, machine, side):
    require(len(samples) > 1 and samples[0]["t"] <= side["start"] < side["end"] <= samples[-1]["t"],
            "incomplete monitor")
    for left, right in zip(samples, samples[1:]):
        require(0 < right["t"] - left["t"] <= 3*S, "telemetry gap")
        require(all(right[k] == left[k] for k in ("nr_throttled", "throttled_us", "core_throttles")),
                "throttling observed, preserve the attempt")
    first, last = samples[0], samples[-1]
    require(len(first["busy_ticks"]) == len(machine["siblings"]), "sibling topology drift")
    active = []
    for initial, final in zip(first["busy_ticks"], last["busy_ticks"], strict=True):
        delta = [y-x for x,y in zip(initial, final, strict=True)]
        require(len(delta) == 8 and sum(delta) > 0, "bad processor counters")
        active.append(1 - (delta[3] + delta[4]) / sum(delta))
    require(len(active) == len(machine["siblings"]), "missing sibling counters")
    main = active.pop(machine["siblings"].index(machine["cpu"]))
    return dict(samples=len(samples), max_load=max(x["load"][0] for x in samples),
                max_temp_mC=max(x["temperature_mC"] for x in samples), busy=main,
                max_sibling_busy=max(active, default=0), core_throttle_visible=first["core_throttles"] is not None)


def replay(root, approved):
    manifest = read((root / "manifest.json").read_bytes())
    require(b.pin(manifest) == approved and manifest["schedule"] == host.PIN and
            manifest["inputs"] == b.digest(host.inputs.__file__) and
            manifest["program"] == b.digest(host.__file__), "wrong or unreviewed evidence")
    require(b.pin(host.inputs.schedule()) == host.PIN, "schedule mismatch")
    machine = manifest["runs"][0]["host"]
    require(manifest["allocation"] and machine["cpu"] in machine["siblings"] and
            manifest["monitor"] not in machine["siblings"], "monitor interference")
    cpu = machine["cpu"]
    end = manifest["start"] * S
    rows, histories, stages, misses = [], [], [], []
    credentials, chains = set(), set()
    last_tick = 0
    with paired(cpu):
        for (rep, arm), record in zip(ORDER, manifest["runs"], strict=True):
            name = f"{REPEATS[rep]}-{arm+2}"
            require(record["name"] == name and record["host"] == machine and
                    end <= record["start"] < record["end"] <= manifest["end"] * S,
                    "wrong order, overlap or placement")
            end = record["end"]
            folder = root / name
            require(b.digest(root / (name+".jsonl")) == record["sampling"] and
                    b.digest(root / (name+".json")) == record["side"] and
                    b.digest(folder / "receipt.json") == record["evidence"], "unbound evidence")
            side = read((root / (name+".json")).read_bytes())
            require(side["affinity"] == [cpu] and side["roster"] == b.pin(roster()) and
                    0 <= side["idle_cpu"] <= side["idle_wall"]
                    and side["idle_wall"] >= IDLE, "roster, affinity, keys or idle interval")
            individual = side["individual"]
            require(len(individual) == len(set(individual)) == 384 and
                    b.pin(individual) == side["fresh"] and credentials.isdisjoint(individual),
                    "credential reused")
            credentials.update(individual)
            require(side["start"] > last_tick, "monotonic overlap")
            last_tick = side["end"]
            samples = [read(line) for line in (root / (name+".jsonl")).read_bytes().splitlines()]
            env = telemetry(samples, machine, side)
            packet = {p.name:p.read_bytes() for p in folder.glob("*.json")}
            windows, legs, slow, total, ids = audit.audit(packet, rep, arm)
            require(chains.isdisjoint(ids), "chain reused")
            chains.update(ids)
            total.update(**env, idle_cpu=side["idle_cpu"]/S, idle_wall=side["idle_wall"]/S,
                         application_writes=side["final_writes"]-side["initial_writes"])
            require(total["full"] >= total["idle_cpu"] + total["warm"] + total["setup"] +
                    total["cold_cpu"] + total["charged"], "incomplete CPU accounting")
            previous = side["start"] + side["idle_wall"]
            heights = [2*s.CASES[arm][1]+321] * (arm+2)
            for row, meta in zip(windows, side["windows"], strict=True):
                cell = row["cell"]
                w = read(packet[f"w{cell}.json"])
                require(previous <= meta["start"] < meta["end"] <= side["end"] and
                        meta["end"] - meta["start"] >= w["elapsed_ns"] and meta["writes"] >= 0,
                        "overlap or write counter drift")
                previous = meta["end"]
                warm, _ = s.trace(arm+2, rep, cell, True)
                audit.old.arrival_blocks(heights, warm)
                _, stage = crosscheck.reconstruct(w, arm+2, cell, {**row, "pass_window":str(row["pass_window"]),
                                                  "queue":str(row["queue"])}, heights)
                row.update(writes_including_warm=meta["writes"], sync_wall=stage["sync"]/S,
                           guarded=guarded(row),
                           setup=total["setup"], idle=total["idle_cpu"], idle_wall=total["idle_wall"],
                           steady_ns=w["steady_cpu_ns"], charged_ns=w["cpu_ns"],
                           lag_ns=w["cut_ns"]-w["span_ns"])
            histories.append(total)
            rows.extend(windows)
            stages.extend(legs)
            misses.extend(slow)
    return rows, histories, stages, misses


def advantage(x, y):
    """5% or better, charging the leader the full timer delay and giving its peer the benefit."""
    return (x["ontime"] >= y["ontime"] > 0 and
            100*x["steady_ns"]*y["ontime"] <= 95*(y["steady_ns"]-y["lag_ns"])*x["ontime"] and
            100*x["charged_ns"]*y["ontime"] <= 95*y["charged_ns"]*x["ontime"])


def amortization(a, b):
    # Hold timely volume fixed at the lower observed rate. Scope excludes unmeasured history growth.
    freq = min(a["rate"], b["rate"])
    fixed = a["setup"] - b["setup"]
    marginal = a["charged_per_paid"] - b["charged_per_paid"]
    flip = -fixed / marginal if fixed * marginal < 0 else None
    return dict(delta_setup_s=fixed, delta_cost_s=marginal, matched_rate=freq,
                crossover_payments=flip, crossover_active_hours=flip/(3600*freq) if flip else None,
                **{f"delta_s_{h}h":fixed + h*3600*freq*marginal for h in (1,8,24,168)})


def guarded(row):
    return (row["pass_window"] and not row["flags"] and row["count_over_750"] == 0
            and row["block100"] <= 750 and row["block99"] <= 750 and row["cross99"] <= 2000
            and row["queue"][-1] <= 1 and not row["queue"][-1] > row["queue"][1] > 0)


def decisions(rows):
    by = {(r["cell"],r["layout"],r["seed"]): r for r in rows}
    require(len(rows) == len(by) == 63, "need exactly nine complete histories")
    choices, pairs, projections = [], [], []
    for mix in (25,50,75):
        eligible = set(LABELS)
        for cell,(share,offer) in enumerate(crosscheck.MATRIX):
            if share != mix:
                continue
            group = {name:[by[cell,name,k] for k in REPEATS] for name in LABELS}
            passes = {name:sum(guarded(r) for r in entries) for name,entries in group.items()}
            eligible.intersection_update(name for name in LABELS if passes[name] == 3)
            wins = {name:set() for name in eligible}
            for a,bname in combinations(sorted(eligible),2):
                data = list(zip(group[a], group[bname], strict=True))
                if all(advantage(x,y) for x,y in data):
                    wins[a].add(bname)
                if all(advantage(y,x) for x,y in data):
                    wins[bname].add(a)
                key = dict(share=share,offer=offer,left=a,right=bname)
                costs = {}
                for col in ("per_paid", "charged_per_paid"):
                    deltas = [100*(1-x[col]/y[col]) for x,y in data]
                    costs.update({col+"_pct_JKL":deltas, col+"_median":median(deltas),
                                  col+"_min":min(deltas), col+"_max":max(deltas)})
                pairs.append(dict(**key, **costs, preferred=a if bname in wins[a] else
                                  bname if a in wins[bname] else "inconclusive"))
                for x,y in data:
                    projections.append(dict(**key,seed=x["seed"],**amortization(x,y)))
            lead = [name for name in eligible if len(eligible)>1 and wins[name] == eligible-{name}]
            choices.append(dict(share=share,offer=offer,guarded_passes=passes,contiguous=sorted(eligible),
                                efficiency=lead[0] if lead else "inconclusive" if len(eligible)>1
                                else "no shared pass"))
    return choices, pairs, projections


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("reviewed_manifest_sha256")
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    rows, history, legs, misses = replay(args.source, args.reviewed_manifest_sha256)
    steps, pairs, projection = decisions(rows)
    args.output.mkdir()
    for name, table in (("windows",rows), ("histories",history), ("legs",legs), ("over750",misses),
                        ("steps",steps), ("pairs",pairs), ("modeled",projection)):
        if table:
            path = args.output / (name + ".csv")
            path.write_bytes(csv_bytes(table))
            print(b.digest(path), path.name)
    for mix in (25,50,75):
        print(mix, {name:max((r["offer"] for r in steps if r["share"] == mix and
                              name in r["contiguous"]),default=None) for name in LABELS})


if __name__ == "__main__":
    main()
