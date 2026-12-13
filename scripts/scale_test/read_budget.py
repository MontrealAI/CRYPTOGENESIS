"""Fail closed before starting any ladder runtime."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from host_ladder import validate

path, n, epochs, source, tree = sys.argv[1:]
raw = Path(path).read_bytes()
plan = json.loads(raw)
validate(plan, int(n), source, tree)
if plan["stage"]["epochs"] != int(epochs) or plan["host"]["run"] != int(os.environ["GITHUB_RUN_ID"]):
    raise ValueError("wrong registered attempt")
if plan["schema"] == "docket-184-exact-v2":
    import time
    from exact_controller import request
    from exact_ladder import before_workers, require
    from host_ladder import measure

    pin = sha256(raw).hexdigest()
    stop = plan["host"]["stop_at"]
    require(os.environ["PLAN_SHA256"] == pin and os.environ.get("EXACT_N") == n
            and int(os.environ["SCALE_STOP_AT"]) == stop and plan["request"] == request()
            and time.time()+plan["projected_seconds"] < stop, "stale plan or request mismatch")
    # Publication consumes time and space even for the fresh 250 recovery.
    sample = measure(Path(path).parent)
    delta = before_workers(plan, sample)
    record = dict(plan_sha256=pin, sample=sample, result=delta)
    print("TEST prelaunch "+json.dumps(record,sort_keys=True,allow_nan=False),file=sys.stderr,flush=True)
    require(not delta["hold"] and time.time()+plan["projected_seconds"] < stop,
            "measured prelaunch shortfall or competing CPU")
elif os.environ.get("EXACT_N"):
    raise ValueError("exact stage requires an exact plan")
print(plan["runtime"]["public_proof_reservation_bytes"])
print(plan["limits"]["minimum_workspace_free_bytes"])
print(plan["limits"]["peak_pss_kib"])
print(plan["os_reserve_kib"])
print(plan["stage"]["founding"])
print(plan["stage"]["election_sizes"][0])
print(plan["stage"]["election_sizes"][-1])
