from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from time import perf_counter_ns


root = Path(__file__).parent
plan_path = root / "plan.json"
plan = json.loads(plan_path.read_bytes())
input_run = root / "run-one"
started = datetime.now(timezone.utc)
started_ns = perf_counter_ns()


def run_trial(cpu, stem, fault=None):
    replay = root / (stem + ".json")
    invocation = ["taskset", "-c", str(cpu), str(input_run), str(replay)]
    if fault is not None:
        fault_output = root / (stem + "-fault.json")
        invocation += ["--fault-launch", str(fault), "--fault-output", str(fault_output)]
    tick = perf_counter_ns()
    with (root / (stem + ".log")).open("x") as log:
        subprocess.run(invocation, stdout=log, stderr=subprocess.STDOUT, check=True,
                       timeout=plan["trial_timeout_seconds"])
    if fault is not None:
        failure = json.loads(fault_output.read_bytes())
        if (replay.exists() or failure["guest_launch"] != fault or failure["supervisor_exit"] != -9
                or not failure["child_exit_confirmed"] or failure["complete_verification_report_committed"]):
            raise ValueError("the interrupted replay did not refuse cleanly")
        return {**failure, "wall_ns": perf_counter_ns() - tick}

    report = json.loads(replay.read_bytes())
    if (report["status"] != "PASS_EXACT_FROZEN_REPLAY"
            or report["result_sha256"] != plan["reference_result_sha256"]
            or report["terminal"]["height"] != plan["expected_certified_heights_per_replay"]
            or report["calls"] != plan["expected_application_outcomes_per_replay"]
            or report["fresh_children"] != plan["expected_fresh_children_per_replay"]):
        raise ValueError("unexpected replay identity or resources")
    return {**report, "wall_ns": perf_counter_ns() - tick}


def lane(cpu):
    records = []
    for cycle in range(1, plan["cold_replays_per_lane"] + 1):
        stem = f"cpu-{cpu}-{cycle:02d}"
        record = {"cpu": cpu, "cycle": cycle}
        selected_fault = plan["lane_zero_interruptions"].get(str(cycle))
        if cpu == plan["cpus"][0] and selected_fault is not None:
            record["fault"] = run_trial(cpu, stem + "-interruption", selected_fault)
        record["complete_replay"] = run_trial(cpu, stem)
        records.append(record)
        print(json.dumps(record), flush=True)
    return records


with ThreadPoolExecutor(max_workers=len(plan["cpus"])) as pool:
    rows = [row for batch in pool.map(lane, plan["cpus"]) for row in batch]
terminals = {json.dumps(row["complete_replay"]["terminal"], sort_keys=True) for row in rows}
if len(terminals) != 1:
    raise ValueError("replays did not converge to a single retained checkpoint")
completed = datetime.now(timezone.utc)
record = {
    "schema": "sovereign.installed-history-pressure.v1",
    "plan_sha256": sha256(plan_path.read_bytes()).hexdigest(),
    "trial_source_sha256": sha256((root / "supervisor_history_trial.py").read_bytes()).hexdigest(),
    "started_at_utc": started.isoformat(),
    "completed_at_utc": completed.isoformat(),
    "wall_ns": perf_counter_ns() - started_ns,
    "successful_cold_replays": len(rows),
    "refused_interruptions_recovered": sum("fault" in row for row in rows),
    "certified_height_checks": sum(row["complete_replay"]["terminal"]["height"] for row in rows),
    "application_outcome_checks": sum(row["complete_replay"]["calls"] for row in rows),
    "rows": rows,
}
with (root / "pressure-evidence.json").open("x") as out:
    json.dump(record, out, indent=2)
    out.write("\n")
print(json.dumps({key: value for key, value in record.items() if key != "rows"}), flush=True)
