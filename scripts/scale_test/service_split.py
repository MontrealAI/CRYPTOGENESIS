"""Service sensitivity only. Read retained public samples, never decide qualification."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_ladder import geometry, require

A3 = "0841ac6d0c9c8b56e3564253bc463f52f0d82f32036e69edfbfced15067e22d9"


def split(path, pin, n, *, adverse=False):
    stage = geometry(n)
    first = stage["first"]
    if adverse:
        require(n == 250 and pin == A3, "only original failed a3")
    end = 706 if adverse else stage["last"]
    digest = sha256()
    ids = prev = None
    expected = first
    times = {"commit entropy": [], "rotate committee": []}
    with Path(path).open("rb") as src:
        for raw in src:
            digest.update(raw)
            row = json.loads(raw)
            h = row["height"]
            if not first <= h <= end:
                continue
            op = "commit entropy" if h % 2 else "rotate committee"
            require(h == expected and row["operation"] == op, "missing or reordered sample")
            expected += 1
            workers = row["runtimes"]
            current = {k:v["pid"] for k,v in workers.items()}
            require(len(set(current.values())) == len(current) == n and
                    all(type(p) is int and p > 0 for p in current.values()) and
                    (ids is None or current == ids), "worker coverage or identity changed")
            ids = current
            require(all(v["height"] == h and v["tip"] == row["tip"] and type(v["active"]) is bool
                        for v in workers.values()), "unconverged sample")
            active = {k for k,v in workers.items() if v["active"]}
            require(len(active) == (4 if h == first else stage["election_sizes"][-1]) and
                    (h == first or h % 2 == 0 or active == prev), "wrong committee observations")
            prev = active
            elapsed = row["submission_to_retention_ms"]
            require(type(elapsed) is int and elapsed >= 0, "invalid service clock")
            times[op].append(elapsed)
    require(expected == end+1 and digest.hexdigest() == pin, "incomplete or unbound input")
    return dict(samples_sha256=pin, first=first, last=end, observed_roles=n,
                qualification_credit=False, launch_authorized=False,
                by_operation={op:dict(count=len(seq), total_ms=sum(seq), median_ms=median(seq))
                              for op,seq in times.items()})


def adverse_sensitivity(path):
    result = split(path, A3, 250, adverse=True)
    # Use the same rounded full-window and optimistic averages as duty_budget.json.
    # The residual includes work outside the two submission-to-retention clocks.
    means = {op:r["total_ms"]/r["count"]/1000 for op,r in result["by_operation"].items()}
    required = 2*(49.1933-32.1165)
    result.update(optimistic_pair_saving_s=round(required,4),
                  outside_retention_s_per_pair=round(2*49.1933-sum(means.values()),4),
                  required_pct_if_only_this_operation_improves={
                      op:round(100*required/t,2) for op,t in means.items()})
    return result


if __name__ == "__main__":
    print(json.dumps(adverse_sensitivity(sys.argv[1]), indent=2, sort_keys=True))
