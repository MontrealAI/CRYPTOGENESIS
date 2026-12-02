"""Build, review, retain, and replay a finite correlated-readiness instrument."""

from argparse import ArgumentParser
from dataclasses import replace
import json
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis.codec import canonical, loads
from cryptogenesis.frontier_adapter import PINS, connect
from cryptogenesis.readiness_review import read_case
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256

from .correlated_readiness import METHOD, specialist


ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "qualification/correlated_readiness.py"
BOUNDS = {"cpu_seconds_per_arm": 30, "wall_seconds_per_arm": 45, "address_space_bytes": 512 * 1024**2,
          "maximum_heldout_cases": 8}
OPERATOR = {"instrument": METHOD, "operation": "readiness-report", "authority": "advisory"}
REVIEW_SOURCE = "cryptogenesis/readiness_review.py"
FREEZE = "qualification/emergence_readiness_freeze.json"
METER_TAG = b"readiness-meter "
METER = """
import json
import os
import sys

pid = os.fork()
if pid == 0:
    try:
        os.execv("/usr/bin/python3", ["/usr/bin/python3", "-sB", *sys.argv[1:]])
    finally:
        os._exit(127)
_, status, usage = os.wait4(pid, 0)
print("readiness-meter " + json.dumps({
    "payload_cpu_ns": round((usage.ru_utime + usage.ru_stime) * 10**9),
    "payload_max_rss_kib": usage.ru_maxrss,
}), file=sys.stderr)
raise SystemExit(os.waitstatus_to_exitcode(status))
"""


def _cpu():
    elapsed = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((elapsed.ru_stime + elapsed.ru_utime) * 10**9)


def _phase(command):
    prior, started = _cpu(), perf_counter_ns()
    bounded = ["prlimit", f"--as={BOUNDS['address_space_bytes']}", f"--cpu={BOUNDS['cpu_seconds_per_arm']}",
               "--", *command]
    out = subprocess.run(bounded, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         check=True, timeout=BOUNDS["wall_seconds_per_arm"])
    last_line = out.stderr.splitlines()[-1] if out.stderr else b""
    if not last_line.startswith(METER_TAG):
        raise ValueError("isolation launcher did not report its inner process resources")
    measured = loads(last_line[len(METER_TAG):])
    return loads(out.stdout), {"elapsed_ns": perf_counter_ns() - started, "launcher_visible_cpu_ns": _cpu() - prior,
                               **measured}


def _sandbox(input_file, frontier_path, output, *, verify=False):
    sandbox = ["unshare", "--user", "--map-root-user", "--net",
               "bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--new-session", "--clearenv",
               "--setenv", "PATH", "/usr/bin:/bin", "--tmpfs", "/tmp", "--dev", "/dev", "--proc", "/proc"]
    for path in ("/usr", "/lib", "/lib64", "/etc/ld.so.cache"):
        if Path(path).exists():
            sandbox.extend(("--ro-bind", path, path))
    sandbox.extend(("--ro-bind", str(ROOT / "cryptogenesis"), "/code/cryptogenesis",
                    "--ro-bind", str(input_file), "/case.json"))
    if verify:
        sandbox.extend(("--ro-bind", str(output / "result.json"), "/result.json"))
    else:
        sandbox.extend(("--ro-bind", str(ROOT / INSTRUMENT), "/code/" + INSTRUMENT,
                        "--bind", str(output), "/output"))
        for path in PINS:
            sandbox.extend(("--ro-bind", str(frontier_path / path), "/frontier/" + path))
    return [*sandbox, "--chdir", "/code", "/usr/bin/python3", "-sB", "-c", METER]


def _isolation(worker):
    code = """
import json
from pathlib import Path

try:
    with Path("/case.json").open("ab"):
        pass
except OSError:
    read_only = True
else:
    read_only = False

print(json.dumps({
    "netns": str(Path("/proc/self/ns/net").readlink()),
    "loopback_only": {line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]} == {"lo"},
    "input_read_only": read_only,
    "host_home_absent": not Path("/home").exists(),
}))
"""
    observation, costs = _phase([*worker, "-c", code])
    observation["independent_netns"] = observation.pop("netns") != str(Path("/proc/self/ns/net").readlink())
    if not all(observation.values()):
        raise ValueError("readiness builder isolation did not match the approved envelope")
    return observation, costs


def _run_case(path, pin, frontier, folder, arm):
    folder.mkdir(mode=0o700, parents=True)
    worker = _sandbox(path, frontier, folder)
    isolation, isolation_cost = _isolation(worker)
    args = ("--input", "/case.json", "--expected-sha256", pin)
    result, construction_cost = _phase([
        *worker, "-m", "qualification.correlated_readiness", *args, "--frontier-source", "/frontier",
        "--arm", arm, "--metrics", "/output/metrics.json",
    ])
    (folder / "result.json").write_bytes(canonical(result))
    review, acceptance_cost = _phase([
        *_sandbox(path, frontier, folder, verify=True), "-m", "cryptogenesis.readiness_review", *args,
        "--result", "/result.json",
    ])
    cost = {"namespace": isolation_cost, "construction": construction_cost, "independent_review": acceptance_cost}
    return {"input_sha256": pin, "result": result, "accepted": review["verified"], "independent_review": review,
            "builder": loads(read_bounded(folder / "metrics.json", 32 * 1024)), "isolation": isolation, "cost": cost}


def _conditions(frontier):
    files = {name: sha256(read_bounded(ROOT / name, 64 * 1024))
             for name in (INSTRUMENT, REVIEW_SOURCE, FREEZE)}
    return {"instrument": files[INSTRUMENT], "reviewer": files[REVIEW_SOURCE], "contract": files[FREEZE],
            "frontier": sha256(canonical(frontier.provenance()))}


def _total(rows, retention=None):
    phases = [phase for row in rows for phase in row["cost"].values()]
    total = {field: sum(phase[field] for phase in phases)
             for field in ("payload_cpu_ns", "launcher_visible_cpu_ns", "elapsed_ns")}
    total["retention_host_cpu_ns"] = retention["host_cpu_ns"] if retention else 0
    total["elapsed_ns"] += retention["elapsed_ns"] if retention else 0
    # Ancestor wait accounting may overlap part of the payload on other
    # hosts. Charge all of it for the budget, and publish both meters.
    conservative_cpu = total["payload_cpu_ns"] + total["launcher_visible_cpu_ns"] + total["retention_host_cpu_ns"]
    if (conservative_cpu > BOUNDS["cpu_seconds_per_arm"] * 10**9
            or total["elapsed_ns"] > BOUNDS["wall_seconds_per_arm"] * 10**9
            or max(phase["payload_max_rss_kib"] for phase in phases) * 1024 > BOUNDS["address_space_bytes"]):
        raise ValueError("arm exceeded its cumulative qualification budget")
    return {**total, "conservative_total_cpu_ns": conservative_cpu,
            "peak_payload_rss_kib": max(phase["payload_max_rss_kib"] for phase in phases),
            "phases": len(phases) + bool(retention), "model_calls": 0}


def _envelope(holdouts):
    if not 1 <= len(holdouts) <= BOUNDS["maximum_heldout_cases"]:
        raise ValueError("supply one to eight independently pinned held-out cases")
    pairs = []
    for item in holdouts:
        path, separator, pin = item.rpartition("=")
        if not path or not separator:
            raise ValueError("supply held-out case as PATH=SHA256")
        path = Path(path).resolve(strict=True)
        read_case(path, pin)
        pairs.append((path, pin))
    if len(set(pin for _path, pin in pairs)) != len(pairs):
        raise ValueError("held-out cases must be distinct")
    return pairs


def run(pilot, pilot_pin, holdouts, frontier_path, state):
    wall, cpu = perf_counter_ns(), resource.getrusage(resource.RUSAGE_SELF)
    frontier = connect(frontier_path)
    scope = _conditions(frontier)
    initial = read_case(pilot, pilot_pin)
    unchanged, incumbent = specialist(replace(initial, fault_limit=min(initial.fault_limit, 1)))
    if unchanged["baseline_minimal_outages"] or initial.fault_limit <= 1:
        raise ValueError("the reviewed pilot must distinguish single and correlated loss")
    if any(pin == pilot_pin for _path, pin in holdouts):
        raise ValueError("held-out inputs must differ from the construction pilot")
    alternatives = ("constructed", "exact")
    index = frontier.evidence_index("correlated-readiness-comparison")
    experiments = [{"id": arm, "priority": len(alternatives) - order, "spec": {"arm": arm, "pilot": pilot_pin},
                    "dependencies": scope} for order, arm in enumerate(alternatives)]

    def experiment(spec):
        arm = spec["arm"]
        return _run_case(pilot, spec["pilot"], frontier_path, state / f"pilot-{arm}", arm)

    selected = frontier.successor_select(index, experiments, len(experiments), experiment)
    by_arm = {row["id"]: row["result"] for row in selected["outcomes"]}
    if (selected["verification_calls"] != len(alternatives) or selected["unresolved"] or set(by_arm) != set(alternatives)
            or not all(row["accepted"] for row in by_arm.values())):
        raise ValueError("both bounded candidate routes require independent acceptance")
    constructed, exact = (by_arm[arm] for arm in alternatives)
    if constructed["result"] != exact["result"] or not constructed["result"]["baseline_minimal_outages"]:
        raise ValueError("pilot comparison failed to establish a correlated-outage gap")
    pilot_review = retain(state / "review-receipts", {
        "input_sha256": pilot_pin, "result_sha256": constructed["independent_review"]["result_sha256"],
        "verified": True, "verifier": scope["reviewer"], "approval_authority": False,
    })
    graph = frontier.graph({
        "objective": "Determine whether independently operated roles preserve the declared service thresholds",
        "workshop": {"uncertainty": "Does single-domain preflight omit a binding correlated outage?",
                     "routes": ["single-domain replay", "exact budget-ordered replay", "compiled outage obligations"],
                     "sources": [{"title": "Existing single-domain sovereign deployment preflight and release audit"}],
                     "case_ids": [pilot_pin]},
        "artifacts": {"readiness-report": {"sha256": constructed["independent_review"]["result_sha256"]}},
        "verification": {"checks": [{"passed": True}]}, "spec": {"scope": scope},
    }, {"status": "independently replayed in scoped model"}, [])
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    graph_id = retain(state / "graphs", graph)
    retain_started = perf_counter_ns()
    retain_cpu = resource.getrusage(resource.RUSAGE_SELF)
    capability = frontier.retention.store(state / "flywheel", {
        "instrument": {"path": INSTRUMENT, "sha256": scope["instrument"]},
        "applicability": {"schema_version": 1, "conditions": scope,
                          "assumptions": ["Failure-domain availability is monotone. Every alternative adds only a route."],
                          "uncertainty": "Independent exposure mapping and operator approval remain separate.", "failures": []},
        "generative_operator": {"language": "bounded-correlated-readiness", "program": OPERATOR},
        "provenance": {"upstream": frontier.provenance()},
        "verification": {"status": "verified-in-scope", "receipt_sha256": pilot_review},
        "costs": {"authority": "advisory"}, "exposure": [], "supersedes": [],
    })
    inherited = frontier.retention.retrieve(state / "flywheel", {"schema_version": 1, "conditions": scope}, ROOT)
    records = [row["record"] for row in inherited["records"] if row["id"] == capability]
    if (len(records) != 1 or records[0]["generative_operator"]["program"] != OPERATOR
            or records[0]["verification"]["receipt_sha256"] != pilot_review
            or not retained(state / "review-receipts", pilot_review)["verified"]):
        raise ValueError("retained method failed source-bound recovery")
    retained_metrics = resource.getrusage(resource.RUSAGE_SELF)
    retention = {"elapsed_ns": perf_counter_ns() - retain_started, "host_cpu_ns": round(
        (retained_metrics.ru_utime + retained_metrics.ru_stime - retain_cpu.ru_utime - retain_cpu.ru_stime) * 10**9),
        "phase": "host-Flywheel-store-and-retrieve"}
    successor = {arm: [] for arm in alternatives}
    for number, (path, pin) in enumerate(holdouts, start=1):
        for arm in alternatives:
            row = _run_case(path, pin, frontier_path, state / f"heldout-{number}-{arm}", arm)
            successor[arm].append(row)
        if successor["constructed"][-1]["result"] != successor["exact"][-1]["result"]:
            raise ValueError("withheld direct specialist and retained method disagree")
    end_cpu = resource.getrusage(resource.RUSAGE_SELF)
    output = {"schema": "cryptogenesis.correlated-readiness-qualification.v1", "scope": scope,
              "frontier": frontier.provenance(), "contract": BOUNDS, "pilot": by_arm,
              "legacy_single_domain": {"result": unchanged, "counts": incumbent},
              "independent_pilot_review": pilot_review, "graph": graph, "graph_sha256": graph_id,
              "capability": capability, "retention_cost": retention, "heldout": successor,
              "arm_totals": {"constructed": _total([constructed, *successor["constructed"]], retention),
                             "exact": _total([exact, *successor["exact"]])},
              "qualification_elapsed_ns": perf_counter_ns() - wall,
              "qualification_host_cpu_ns": round(
                  (end_cpu.ru_utime + end_cpu.ru_stime - cpu.ru_utime - cpu.ru_stime) * 10**9),
              "cost_scope": "Inner wait4 measures constructor, review, and isolation Python processes. Launcher-visible CPU "
                            "and Flywheel CPU are charged separately. Their conservative sum can include overlap. "
                            "External authoring and human intervention unmetered.", "approval_authority": False}
    return {**output, "qualification_sha256": retain(state / "qualification", output)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument("--pilot-pin", required=True)
    parser.add_argument("--heldout", action="append", default=[], help="independently pinned PATH=SHA256")
    parser.add_argument("--frontier-source", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        with TemporaryDirectory(prefix="correlated-readiness-") as folder:
            report = run(args.pilot.resolve(), args.pilot_pin, _envelope(args.heldout), args.frontier_source.resolve(),
                         Path(folder))
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"readiness experiment: child exited {error.returncode}: {error.stderr.decode()}\n")
    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"readiness experiment: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
