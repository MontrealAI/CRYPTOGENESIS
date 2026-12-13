"""Observe public TEST staging on one filesystem. Never log paths or modify verdicts."""
from contextlib import contextmanager
import json
import os
import sys
from threading import Event, Thread
from time import monotonic_ns

# The runtime profile measures validator work separately. This sampler runs
# only during transfer and keyless verification. Polls give a lower bound.
PERIOD_NS = 250_000_000
LABEL = "TEST staging "


def allocated(*roots):
    """Linux allocated file blocks under fresh, non-overlapping public outputs."""
    total = 0
    for root in roots:
        for entry in root.rglob("*"):
            if entry.is_symlink():
                raise ValueError("linked staging output")
            if entry.is_file():
                total += entry.stat().st_blocks * 512
    return total


def free(path):
    fs = os.statvfs(path)
    return fs.f_bavail * fs.f_frsize


@contextmanager
def sample(path, phase, *others):
    if any(os.stat(d).st_dev != os.stat(path).st_dev for d in others):
        raise ValueError("unmeasured temporary filesystem")
    start = monotonic_ns()
    first = free(path)
    row = dict(phase=phase, interval_ns=PERIOD_NS, samples=1, start_free=first,
               minimum_free=first, complete=False)
    done = Event()
    errors = []

    def update():
        value = free(path)
        row["minimum_free"] = min(row["minimum_free"], value)
        row["samples"] += 1
        return value

    def observe():
        try:
            while not done.wait(PERIOD_NS / 1e9):
                update()
        except OSError as exc:
            errors.append(exc)

    worker = Thread(target=observe, daemon=True)
    worker.start()
    try:
        yield row
        if errors:
            raise errors[0]
        row["complete"] = True
    finally:
        done.set()
        worker.join()
        row["end_free"] = update()
        row["elapsed_ns"] = monotonic_ns() - start
        row["peak_sampled_growth_bytes"] = first - row["minimum_free"]
        if errors:
            row["complete"] = False
        print(LABEL + json.dumps(row, sort_keys=True, separators=(",", ":")), file=sys.stderr, flush=True)
    if errors:
        raise errors[0]


def validated(row, phase):
    if not (row["phase"] == phase and row["complete"] is True
            and all(type(row[k]) is int and row[k] >= 0 for k in (
                "samples", "interval_ns", "elapsed_ns", "start_free", "end_free",
                "minimum_free", "peak_sampled_growth_bytes"))
            and row["samples"] >= 2 and row["interval_ns"] > 0 and row["elapsed_ns"] > 0
            and row["minimum_free"] <= min(row["start_free"], row["end_free"])
            and row["peak_sampled_growth_bytes"] == row["start_free"] - row["minimum_free"]):
        raise ValueError("incomplete TEST staging observation")
    if phase in ("package","restore"):
        size = row["output_allocated_bytes"]
        if type(size) is not int or size < 0:
            raise ValueError("missing allocation measurement")
    return row


def one(log, phase):
    rows = [json.loads(body[len(LABEL):]) for _, body in log if body.startswith(LABEL)]
    result, = (r for r in rows if r["phase"] == phase)
    return validated(result, phase)
