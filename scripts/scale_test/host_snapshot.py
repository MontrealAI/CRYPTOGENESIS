"""Measure a possible TEST workspace without allocating a pool or disclosing host identities.

Run on each candidate in the target Linux execution namespace. Snapshots are
time-limited observations only. The operator must separately attest exclusive
resources net of prior commitments, costs, custody, and the actual run window.
"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
from time import sleep, time_ns

if __package__:
    from . import federation_capacity as cap
else:
    import federation_capacity as cap


def ceilings(directory, affinity, memory):
    """Clamp visible CPU and RAM by all visible v2 ancestors of this process."""
    cores = 1000 * affinity
    for group in directory:
        if (group / "cpu.max").is_file():
            quota, period = (group / "cpu.max").read_text().split()
            if quota != "max":
                cores = min(cores, int(quota) * 1000 // int(period))
        if (group / "memory.max").is_file():
            limit = (group / "memory.max").read_text().strip()
            if limit != "max":
                used = int((group / "memory.current").read_text())
                memory = min(memory, max(0, int(limit) - used) // 1024)
    return cores, memory


def hierarchy():
    root = Path("/sys/fs/cgroup")
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::/"):
            path = (root / line[4:]).resolve()
            if not path.is_relative_to(root) or not path.is_dir():
                return []
            return [d for d in (path, *path.parents) if d.is_relative_to(root)]
    return []


def sample(path):
    disk = os.statvfs(path)
    ram = next(int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()
               if l.startswith("MemAvailable:"))
    groups = hierarchy()
    cores, ram = ceilings(groups, len(os.sched_getaffinity(0)), ram)
    return {"utc_ms": time_ns() // 1_000_000, "cpu_millicores": cores, "pss_kib": ram,
            "workspace_bytes": disk.f_frsize * disk.f_bavail, "cgroup_v2_visible": bool(groups)}


def report(slot, samples):
    if type(slot) is not int or slot not in (0, 1) or not samples:
        raise ValueError("expected a populated, one-slot TEST observation")
    budget = cap.requirements(2, cap.H519_GROWTH)
    floor = {name: budget[name] // 2 for name in cap.RESOURCES}
    # #184 comment 7655198974, run 48978220649. Rounded up from the larger
    # whole-run or duty-window measurement on either trial. Admission always
    # recomputes this from both independently authenticated trial receipts.
    ceiling = floor["cpu_millicores"]
    floor["cpu_millicores"] = 3519
    observed = {name: min(s[name] for s in samples) for name in cap.RESOURCES}
    return {"scope": "TEST planning only, before host-specific support and incumbent commitments",
            "cpu_basis_run": "48978220649", "cpu_consumption_ceiling_millicores": ceiling,
            "candidate_slot": slot, "reserved": False, "launch_authorized": False,
            "per_pool_planning_budget": floor, "minimum_visible": observed,
            "shortfall_vs_planning_budget": {k: max(0, floor[k] - observed[k]) for k in floor},
            "samples": samples}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--slot", required=True, type=int, choices=(0, 1))
    parser.add_argument("--samples", type=int, choices=range(1, 14), default=1)
    args = parser.parse_args()
    rows = []
    for i in range(args.samples):
        if i:
            sleep(5)
        rows.append(sample(args.workspace))
    print(json.dumps(report(args.slot, rows), sort_keys=True))
