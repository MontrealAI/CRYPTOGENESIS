"""Actual TEST readback timings in the job log. Never include them in the deterministic verdict."""
from contextlib import contextmanager
import json
import os
import sys
import time

if __package__:
    from .exact_ladder import geometry, require
else:
    from exact_ladder import geometry, require


@contextmanager
def phase(name):
    if "EXACT_N" not in os.environ:
        yield
        return
    stage = geometry(int(os.environ["EXACT_N"]))
    require(name in {"restore_and_verify_subsets", "copy_and_replay", "participation_and_terminal",
                     "inflate_and_rebuild", "installed_bridge"}, "unknown TEST readback phase")
    meter = None
    if name == "installed_bridge" and sys.platform == "linux":
        if __package__:
            from .replay_meter import ReplayMeter
        else:
            from replay_meter import ReplayMeter
        meter = ReplayMeter()
    start = time.monotonic_ns()
    utc = time.time_ns()
    completed = False
    try:
        yield
        completed = True
    finally:
        row = dict(phase=name, operators=stage["operators"], start_utc_ns=utc,
                   elapsed_ns=time.monotonic_ns()-start, completed=completed)
        if meter is not None:
            row["resources"] = meter.finish()
        print("TEST readback " + json.dumps(row, sort_keys=True, separators=(",", ":")),
              file=sys.stderr, flush=True)
