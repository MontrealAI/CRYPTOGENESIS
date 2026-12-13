"""Offline sensitivity only. Run with python -IB duty_budget.py PUBLIC_ROOT.

Compare 110-height spans of complete rotation pairs with the missing 110.
The spans overlap and are not independent repeats. No missing outcome is
imputed. For the ceiling, hold pre-window time and export reserves fixed,
grant the duty window every remaining second and budget zero for terminal
work. Real recovery, terminal work and slack require separate measurements.
"""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

INDEX = "022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
PROFILE = "d23683c8a36f284fa9f2488df88e18d163a05e070577c2b7dbdcc4058bd19184"


def require(ok):
    if not ok:
        raise ValueError("wrong a3 evidence or interval")


def pinned(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest)
    return raw


def analyze(root):
    index = json.loads(pinned(root/"inventory.json", INDEX))
    profile = json.loads(pinned(Path(__file__).resolve().parents[1]/"a3-storage"/"partial-window.json", PROFILE))
    plan = json.loads(pinned(root/"host.json",index["host.json"][1]))
    host = plan["host"]
    stage = plan["stage"]
    require(host["run"] == profile["run"] == 49030351092 and profile["inventory"] == INDEX
            and profile["qualification_credit"] is False and stage["terminal"] == 819)
    def native(name):
        path = "stage-250/native/" + name
        return pinned(root/path,index[path][1])

    w = json.loads(native("duty-coverage.json"))
    start, end = w["start_utc_ms"], w["end_utc_ms"]
    first, last = stage["first"], w["end_height"]
    observed = last-first+1
    missing = stage["last"]-last
    require((first,last,missing) == (501,706,110) and w["start_after_height"] == first-1
            and (end-start)/1000 == profile["duty_window_observed_s"])
    # Retention timestamps bracket each complete pair. The outer campaign
    # clock contributes setup/close only to the full-window calculation.
    rows = [r for r in map(json.loads,native("local-runtime-samples.jsonl").splitlines())
            if r["height"] >= first]
    require([r["height"] for r in rows] == list(range(first,last+1))
            and all(r["operation"] == ("commit entropy" if r["height"]%2 else "rotate committee")
                    for r in rows))
    times = [start] + [r["observed_at_ms"] for r in rows]
    require(all(a < b for a,b in zip(times,times[1:])) and times[-1] <= end)
    pairs = [(times[i+missing]-times[i],first+i) for i in range(0,observed-missing+1,2)]
    best, height = min(pairs)
    stop = host["stop_at"]*1000
    require(stop == 1000*(host["job_started_at"]+359*60-host["route"]["producer_reserve_s"]))
    total = observed+missing
    ceiling = (stop-start)/1000/total
    pace = (end-start)/1000/observed
    cpu = profile["phase_observations"]["h501_706"]
    sampled = cpu["retained_process_cpu_s"]/observed
    outside = cpu["outside_adjacent_committees_cpu_s"]/observed
    # Optimistic even for a CPU-bound workload. Assumes full utilization,
    # unchanged other costs and no benefit from speeding up earlier phases.
    available = host["effective_cores"]*ceiling
    return dict(run=host["run"],qualification_credit=False,launch_authorized=False,
                remaining_at_h706_s=(stop-end)/1000,overlapping_spans=len(pairs),
                span_heights=missing,fastest_span=[height,height+missing-1],
                fastest_s=best/1000,median_s=median(t for t,_ in pairs)/1000,
                slowest_s=max(pairs)[0]/1000,observed_s_per_height=round(pace,4),
                duty_only_ceiling_s_per_height=round(ceiling,4),
                required_elapsed_reduction_pct=round(100*(1-ceiling/pace),3),
                sampled_cpu_s_per_height=round(sampled,4),
                ideal_cpu_ceiling_s_per_height=round(available,4),
                required_cut_pct_if_only_outside_workers_change=round(100*(sampled-available)/outside,3))


if __name__ == "__main__":
    print(json.dumps(analyze(Path(sys.argv[1])),sort_keys=True,indent=2))
