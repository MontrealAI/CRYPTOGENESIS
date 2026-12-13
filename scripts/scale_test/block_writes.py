"""Redacted TEST workspace block counters. Observe only, never flush the host."""
import json
import os
from pathlib import Path
import sys
from time import monotonic_ns

LABEL = "TEST block writes "
PHASES = {
    "produce": ("setup", "campaign", "seal", "package", "delivery"),
    "replay": ("setup", "download", "restore", "verification", "receipt"),
}
REASONS = ("counter_unavailable", "device_changed", "counter_reset", "missing_boundary")


def sectors(device, rows):
    """Field 7 after the name, in 512-byte sectors. Never add parent/child devices."""
    key = [str(os.major(device)), str(os.minor(device))]
    matches = [fields for fields in map(str.split, rows) if fields[:2] == key]
    if len(matches) == 1 and len(matches[0]) >= 10 and matches[0][9].isdecimal():
        return int(matches[0][9])
    return None


def snapshot(workspace, temporary):
    device = count = None
    try:
        device = workspace.stat().st_dev
        if temporary.stat().st_dev == device:
            with open("/proc/diskstats", encoding="ascii") as data:
                count = sectors(device, data)
    except (OSError, UnicodeError):
        pass
    return dict(device=device, sectors=count, ns=monotonic_ns())


def interval(old, new, role, phase):
    reason = None
    size = elapsed = None
    if old is None or old["ns"] >= new["ns"]:
        reason = "missing_boundary"
    else:
        elapsed = new["ns"] - old["ns"]
        if old["sectors"] is None or new["sectors"] is None:
            reason = "counter_unavailable"
        elif old["device"] != new["device"]:
            reason = "device_changed"
        elif old["sectors"] > new["sectors"]:
            reason = "counter_reset"
        else:
            size = 512 * (new["sectors"] - old["sectors"])
    return dict(role=role, phase=phase, elapsed_ns=elapsed,
                device_written_bytes=size, unavailable=reason)


def mark(phase):
    """The raw counter is job-local. Only deltas go to the pinned job log."""
    role = os.environ["GITHUB_JOB"]
    phases = ("start", *PHASES[role])
    index = phases.index(phase)
    temp = Path(os.environ["RUNNER_TEMP"])
    state = temp / ("test-block-writes-" + role + ".json")
    now = dict(snapshot(Path.cwd(), temp), phase=phase)
    if index:
        try:
            old = json.loads(state.read_bytes())
            if old["phase"] != phases[index - 1]:
                old = None
        except (OSError, ValueError, KeyError):
            old = None
        row = interval(old, now, role, phase)
        print(LABEL + json.dumps(row, sort_keys=True), flush=True)
    try:
        if index == len(phases)-1:
            state.unlink(missing_ok=True)
        else:
            state.write_text(json.dumps(now))
    except OSError:
        # A meter failure must never prevent retention of an adverse archive.
        print("TEST block counter state unavailable", file=sys.stderr)


def read(log, role):
    rows = [json.loads(body[len(LABEL):]) for _, body in log if body.startswith(LABEL)]
    if tuple(r["phase"] for r in rows) != PHASES[role]:
        raise ValueError("incomplete or repeated TEST block observations")
    total = 0
    for row in rows:
        size, elapsed, reason = (row[k] for k in ("device_written_bytes", "elapsed_ns", "unavailable"))
        if (row["role"] != role or set(row) != {"phase","role","elapsed_ns","device_written_bytes","unavailable"}
                or not (type(elapsed) is int and elapsed > 0 and reason != "missing_boundary"
                        or elapsed is None and reason == "missing_boundary")
                or not (reason is None and type(size) is int and size >= 0 and size % 512 == 0
                        or reason in REASONS and size is None)):
            raise ValueError("inconsistent TEST block counter")
        total = None if total is None or size is None else total + size
    return dict(phases=rows, device_written_bytes=total)


if __name__ == "__main__":
    mark(sys.argv[1])
