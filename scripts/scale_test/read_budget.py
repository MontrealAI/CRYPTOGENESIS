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
print(plan["runtime"]["public_proof_reservation_bytes"])
print(plan["limits"]["minimum_workspace_free_bytes"])
print(plan["limits"]["peak_pss_kib"])
print(plan["os_reserve_kib"])
