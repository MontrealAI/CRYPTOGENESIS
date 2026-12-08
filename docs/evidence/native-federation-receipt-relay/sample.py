"""Sample a matrix process tree and preserve evidence even if the matrix dies."""
from collections import defaultdict
import json
import os
from pathlib import Path
import subprocess
import sys
import time


PROC = Path("/proc")
CGROUP = Path("/sys/fs/cgroup")


def read(path):
    try:
        return path.read_text()
    except OSError:
        return None


def fields(raw):
    return {key: int(value.split()[0]) for row in (raw or "").splitlines()
            for key, sep, value in [row.partition(":")] if sep and value.strip() and value.strip().split()[0].isdigit()}


def sample(root, start, volume):
    processes, children = {}, defaultdict(list)
    for node in PROC.iterdir():
        if node.name.isdecimal():
            pid = int(node.name)
            status = fields(read(node / "status"))
            if "PPid" in status:
                children[status["PPid"]].append(pid)
                processes[pid] = status
    pending, visited = [root], set()
    metrics = dict(processes=0, threads=0, rss_kib=0, pss_kib=0, pss_sampled=0,
                   cpu_ticks=0, voluntary_switches=0, nonvoluntary_switches=0, fds=0)
    while pending:
        pid = pending.pop()
        if pid in visited:
            continue
        visited.add(pid)
        node = PROC / str(pid)
        status = processes.get(pid)
        if not status:
            continue
        metrics["processes"] += 1
        for output, key in (("threads", "Threads"), ("rss_kib", "VmRSS"),
                            ("voluntary_switches", "voluntary_ctxt_switches"),
                            ("nonvoluntary_switches", "nonvoluntary_ctxt_switches")):
            metrics[output] += status.get(key, 0)
        raw = read(node / "stat")
        if raw:
            values = raw.rsplit(")", 1)[1].split()
            metrics["cpu_ticks"] += int(values[11]) + int(values[12])
        pss = fields(read(node / "smaps_rollup")).get("Pss")
        if pss is not None:
            metrics["pss_kib"] += pss
            metrics["pss_sampled"] += 1
        try:
            metrics["fds"] += len(list((node / "fd").iterdir()))
        except OSError:
            pass
        pending.extend(children[pid])
    disk = os.statvfs(volume)
    return {"elapsed_s": round(time.monotonic() - start, 3), **metrics,
            "host_available_kib": fields(read(PROC / "meminfo")).get("MemAvailable"),
            "host_proc": {k: read(PROC / "pressure" / k) for k in ("cpu", "memory", "io")},
            "cgroup": {k: read(CGROUP / k) for k in ("cpu.stat", "memory.current", "memory.events",
                                                     "memory.max", "pids.current", "pids.max")},
            "storage_available_bytes": disk.f_bavail * disk.f_frsize,
            "storage_available_inodes": disk.f_favail,
            "loopback": next((row.strip() for row in (read(PROC / "net/dev") or "").splitlines()
                              if row.strip().startswith("lo:")), None)}


def main():
    path = Path(sys.argv[1])
    path.mkdir()
    with (path / "driver.log").open("w") as log, (path / "samples.jsonl").open("w", buffering=1) as out:
        started = time.monotonic()
        proc = subprocess.Popen(sys.argv[2:], stdout=log, stderr=subprocess.STDOUT)
        while proc.poll() is None:
            out.write(json.dumps(sample(proc.pid, started, path)) + "\n")
            time.sleep(.75)
        out.write(json.dumps({"returncode": proc.returncode, "elapsed_s": time.monotonic() - started}) + "\n")
    raise SystemExit(proc.returncode)


if __name__ == "__main__":
    main()
