"""Fail closed before starting any ladder runtime."""
import json
import os
from pathlib import Path
import sys

from host_ladder import validate

path, n, epochs, source, tree = sys.argv[1:]
plan = json.loads(Path(path).read_bytes())
validate(plan, int(n), source, tree)
if plan["stage"]["epochs"] != int(epochs) or plan["host"]["run"] != int(os.environ["GITHUB_RUN_ID"]):
    raise ValueError("wrong registered attempt")
if plan["schema"] == "docket-184-exact-v2":
    import time
    if (os.environ.get("EXACT_N") != n or int(os.environ["SCALE_STOP_AT"]) != plan["host"]["stop_at"]
            or time.time()+plan["projected_seconds"] >= plan["host"]["stop_at"]
            or plan["request"] != json.loads(Path(__file__).with_name("exact-request.json").read_bytes())):
        raise ValueError("stale plan or request mismatch")
    if int(n) >= 256:
        from exact_ladder import remaining, require
        from host_ladder import measure
        h = measure(Path(path).parent)
        delta = remaining(plan,h["free_bytes"],h["available_kib"])
        print("TEST prelaunch "+json.dumps(delta,sort_keys=True),file=sys.stderr)
        require(not (delta["missing_bytes"] or delta["missing_kib"]), "measured prelaunch shortfall")
        require(h["effective_cores"] == plan["host"]["effective_cores"] and
                h["affinity"] == plan["host"]["affinity"] and
                100*h["busy_fraction"] <= plan["request"]["policy"]["capacity"]["max_busy_percent"],
                "changed allocation or competing CPU")
print(plan["runtime"]["public_proof_reservation_bytes"])
print(plan["limits"]["minimum_workspace_free_bytes"])
print(plan["limits"]["peak_pss_kib"])
print(plan["os_reserve_kib"])
print(plan["stage"]["founding"])
print(plan["stage"]["election_sizes"][0])
print(plan["stage"]["election_sizes"][-1])
