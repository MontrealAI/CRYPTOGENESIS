"""Linux TEST diagnostics. Never move, signal or delegate a worker."""
import os
from pathlib import Path
from time import monotonic_ns

from exact_ladder import require


def snapshot(peers, allowed):
    # Process totals include threads but exclude the launcher's other children.
    start = monotonic_ns()
    workers = {}
    for role, worker in peers.peers.items():
        pid = worker.pid
        require(type(pid) is int and pid > 0, "invalid worker PID")
        stat = Path(f"/proc/{pid}/stat").read_bytes()
        fields = stat.rsplit(b") ", 1)[1].split()
        require(int(stat.split(b" ", 1)[0]) == pid and fields[0] not in (b"Z", b"X", b"x")
                and os.sched_getaffinity(pid) == allowed, "dead worker or changed CPU set")
        workers[role] = [pid, int(fields[19]), int(fields[11])+int(fields[12])]
    return dict(start=start, end=monotonic_ns(), hz=os.sysconf("SC_CLK_TCK"), workers=workers)


class Split:
    """Recompute from raw counters and independently retained runtime identities."""
    def __init__(self):
        self.previous = None
        self.hz = None
        self.end = 0
        self.scan_ns = 0
        self.ticks = dict(outgoing=0, incoming_only=0, follower=0, between_calls=0)

    def add(self, row, pids, outgoing, incoming):
        require(set(pids) == set(row["first_seen_ns"]) and len(set(pids.values())) == len(pids)
                and outgoing | incoming <= pids.keys(), "CPU roster mismatch")
        for field in ("cpu_before", "cpu_after"):
            sample = row[field]
            start, end, hz = sample["start"], sample["end"], sample["hz"]
            require(all(type(x) is int for x in (start, end, hz))
                    and max(self.end, row["start_ns"]) <= start < end <= row["end_ns"]
                    and hz > 0 and self.hz in (None, hz), "invalid CPU sample clock")
            self.end, self.hz = end, hz
            self.scan_ns += end-start
            current = sample["workers"]
            require(current.keys() == pids.keys(), "CPU sample missing role")
            for role, values in current.items():
                require(type(values) is list and len(values) == 3
                        and all(type(x) is int and x >= 0 for x in values)
                        and values[0] == pids[role] > 0, "invalid CPU observation")
                if self.previous is None:
                    continue
                prior = self.previous[role]
                delta = values[2] - prior[2]
                require(prior[:2] == values[:2] and delta >= 0, "worker replaced or CPU reversed")
                group = ("between_calls" if field == "cpu_before" else
                         "outgoing" if role in outgoing else
                         "incoming_only" if role in incoming else "follower")
                self.ticks[group] += delta
            self.previous = current

    def summary(self):
        return dict(worker_ticks=self.ticks, ticks_per_second=self.hz, scan_elapsed_ns=self.scan_ns)
