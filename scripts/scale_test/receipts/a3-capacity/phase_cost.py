"""Read-only phase accounting for the stopped a3 producer. No stage admission."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import ladder_index

INVENTORY = "022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
HOST = "967c1a3175854979499b2610e12e474e5ffd41eefc861a124074468d99283b73"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def span(frames, roles, returning, committee):
    """Difference only stable generations. Exclude other processes from worker CPU."""
    require(len(frames) >= 2 and returning <= roles.keys(), "incomplete span")
    require(len(set(roles.values())) == len(roles), "duplicate worker")
    ticks = {}
    groups = dict(restarting=0, other_committee=0, outside=0)
    previous = {}
    require(all(a[0] < b[0] for a,b in zip(frames,frames[1:])), 'unordered samples')
    for t, processes in frames:
        for name, pid in roles.items():
            p = processes.get(pid)
            require(p is not None and ticks.setdefault(pid, p["start_ticks"]) == p["start_ticks"],
                    "absent or replaced generation")
            cpu = round(p["cpu_seconds_to_date"] * 1000)
            delta = cpu - previous.get(pid, cpu)
            require(delta >= 0, "counter regression")
            previous[pid] = cpu
            group = "restarting" if name in returning else "other_committee" if name in committee else "outside"
            groups[group] += delta
    duration = frames[-1][0] - frames[0][0]
    require(duration > 0, "invalid interval")
    return dict(samples=len(frames), workers=len(roles), start_offset_ms=frames[0][0],
                last_offset_ms=frames[-1][0], span_ms=duration, sampled_worker_cpu_ms=groups,
                outside_mean_cores=round(groups["outside"]/duration, 4),
                restarting_lifetime_cpu_ms_at_last=sorted(previous[roles[r]] for r in returning))


def analyze(root):
    ladder_index.index(root, INVENTORY)
    require(ladder_index.digest(root/"host.json") == HOST, "host pin")
    plan = json.loads((root/"host.json").read_bytes())
    stage = root/"stage-250"
    native = stage/"native"
    cold = json.loads((native/"cold-proof-recovery.json").read_bytes())
    parked, source = cold["returning_role"], cold["unavailable_provider"]
    with (native/"local-runtime-samples.jsonl").open("rb") as stream:
        rows = {r["height"]: r for r in map(json.loads, stream) if 496 <= r["height"] <= 501}
    clocks = {h:r["observed_at_ms"] for h,r in rows.items()}
    workers = {h:{k:v["pid"] for k,v in r["runtimes"].items()} for h,r in rows.items()}
    active = {h:{k for k,v in r["runtimes"].items() if v["active"]} for h,r in rows.items()}
    changed = {k for k,p in workers[497].items() if workers[496][k] != p}
    require(len(changed)==2 and changed <= active[496] and active[496].isdisjoint(active[497])
            and workers[497]==workers[498], "handoff")
    require(workers[499] == workers[500] == {k:v for k,v in workers[498].items() if k != parked}
            and cold["checkpoint"]["tip"]==rows[500]["tip"] and source in active[500]
            and len(workers[501])==250 and cold["refetched_seals"]==2 and cold["corrupt_proof_refused"],
            "cold exercise")
    back, provider = workers[501][parked], workers[501][source]
    require(back != workers[498][parked] and provider != workers[500][source], "restart")
    limit = plan["limits"]["max_cold_proof_recovery_ms"]
    # h500 retention was recorded BEFORE the provider fault and recovery timer.
    # The next sample starts after the preceding process scan has finished.
    # Use the next timestamp to exclude straddling scans at the right boundary.
    before = clocks[498]-rows[498]["submission_to_retention_ms"]
    handoff, recovery = [], []
    offsets = []
    with gzip.open(stage/"profile-samples.jsonl.gz") as trace:
        for raw in trace:
            row = json.loads(raw)
            t = row["observed_at_ms"]
            if t < before:
                continue
            offsets.append(t - round(row["elapsed_s"] * 1000))
            procs = {p["pid"]:p for p in row["processes"]}
            if t <= clocks[498]:
                handoff.append((t-before,procs))
            if t >= clocks[500]:
                recovery.append((t-clocks[500],procs))
                if provider in procs:
                    break
    require(max(offsets)-min(offsets) <= 5, "trace clocks diverged")
    require(provider in recovery[-1][1] and recovery[-1][0] >= cold["recovery_ms"], "provider order")
    pre = [(t,p) for (t,p),(next_t,_) in zip(recovery,recovery[1:])
           if next_t < cold["recovery_ms"] and back in p]
    require(all(provider not in p and workers[500][source] not in p for _,p in pre), "provider present")
    serial = []
    for t,p in pre:
        if p[back]["thread_count"] != 1:
            break
        serial.append((t,p))
    subset = {k:v for k,v in workers[501].items() if k != source}
    require(all(workers[500][k] == v for k,v in subset.items() if k != parked), "unrelated turnover")
    result = span(serial,subset,{parked},active[500])
    require(2 <= len(serial) < len(pre), "missing thread transition")
    # The recovery timer runs before launch. The PID is already present by
    # the end of scan zero, hence the timer started no later than scan one.
    # Bracket the deadline using scans entirely outside this uncertainty.
    early = [(t,p[back]) for (t,p),(next_t,_) in zip(serial,serial[1:]) if next_t < limit-10]
    late = [(t,p[back]) for t,p in serial if t > serial[1][0]+limit+10]
    require(early and late and 0 < serial[0][0], "cannot bracket cold deadline")
    complete = [(t,p) for (t,p),(next_t,_) in zip(handoff,handoff[1:])
                if next_t < rows[498]["submission_to_retention_ms"] and set(workers[497].values()) <= p.keys()]
    return dict(run=plan["host"]["run"], inventory=INVENTORY, host=HOST, decision="HOLD",
                qualification_credit=False, effective_cores=plan["host"]["effective_cores"],
                h498_offer_to_retention_ms=rows[498]["submission_to_retention_ms"],
                h498_limit_ms=plan["limits"]["max_offer_to_retention_ms"],
                h497_h498_overlap=span(complete,workers[497],changed,active[496]|active[497]),
                h500_cold_ms=cold["recovery_ms"], h500_limit_ms=limit,
                clock_offset_range_ms=max(offsets)-min(offsets),
                h500_start_upper_offset_ms=serial[1][0],
                h500_deadline_bracket=[dict(scan_offset_ms=t, lifetime_cpu_ms=round(p["cpu_seconds_to_date"]*1000))
                                       for t,p in (early[-1],late[0])],
                h500_one_thread_samples=result, next_scan_offset_ms=pre[len(serial)][0],
                provider_first_seen_offset_ms=recovery[-1][0])


if __name__ == "__main__":
    print(json.dumps(analyze(Path(sys.argv[1])), indent=2, sort_keys=True))
