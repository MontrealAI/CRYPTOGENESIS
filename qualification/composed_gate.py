"""Isolate, independently review, retain, and benchmark compound diagnostic construction."""

from argparse import ArgumentParser
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import composed_review as reviewer
from cryptogenesis.codec import canonical
from cryptogenesis.frontier_adapter import PINS
from cryptogenesis.research_storage import retain, retained

from .diagnostic_gate import ROOT, _phase


WRITABLE = ("composition-candidates", "composition-graphs")
READ_ONLY = ("composition-reviews", "composition-flywheel", "composition-capabilities")


def _worker(state, intake, inventory, frontier):
    command = ["unshare", "--user", "--map-root-user", "--net",
               "bwrap", "--unshare-all", "--share-net", "--die-with-parent", "--new-session",
               "--clearenv", "--setenv", "PATH", "/usr/bin:/bin", "--tmpfs", "/tmp",
               "--dev", "/dev", "--proc", "/proc"]
    for path in ("/usr", "/lib", "/lib64", "/etc/ld.so.cache"):
        if Path(path).exists():
            command.extend(("--ro-bind", path, path))
    command.extend(("--ro-bind", str(ROOT / "cryptogenesis"), "/code/cryptogenesis",
                    "--ro-bind", str(intake), "/intake.json",
                    "--ro-bind", str(inventory), "/inventory.json", "--tmpfs", "/research"))
    for module in ("composed_discovery.py", "defensive_discovery.py"):
        command.extend(("--ro-bind", str(ROOT / "qualification" / module), f"/code/qualification/{module}"))
    for path in PINS:
        command.extend(("--ro-bind", str(frontier / path), f"/frontier/{path}"))
    for flag, names in (("--bind", WRITABLE), ("--ro-bind", READ_ONLY)):
        for name in names:
            source = state / name
            source.mkdir(mode=0o700, parents=True, exist_ok=True)
            command.extend((flag, str(source), "/research/" + name))
    return [*command, "--chdir", "/code", "/usr/bin/python3", "-sB"]


def _isolation(worker):
    probe = """
import json
from pathlib import Path

def read_only(path):
    try:
        with Path(path).open("ab"):
            pass
    except OSError:
        return True
    return False

print(json.dumps({
    "network": str(Path("/proc/self/ns/net").readlink()),
    "loopback_only": {row.split(":")[0].strip() for row in Path("/proc/net/dev").read_text().splitlines()[2:]} == {"lo"},
    "pinned_intake_read_only": read_only("/intake.json"),
    "pinned_inventory_read_only": read_only("/inventory.json"),
    "reviewer_source_read_only": read_only("/code/cryptogenesis/composed_review.py"),
    "review_receipts_read_only": read_only("/research/composition-reviews/worker-review"),
    "flywheel_read_only": read_only("/research/composition-flywheel/worker-capability"),
    "host_home_absent": not Path("/home").exists(),
}))
"""
    observed, cost = _phase([*worker, "-c", probe])
    observed["independent_network_namespace"] = observed.pop("network") != str(Path("/proc/self/ns/net").readlink())
    if not all(observed.values()):
        raise ValueError("composition worker boundary failed its read-only isolation check")
    return observed, cost


def _arguments(state, mandate, pin, inventory, inventory_pin):
    return ["--state", str(state), "--intake", str(mandate), "--intake-sha256", pin,
            "--inventory", str(inventory), "--inventory-sha256", inventory_pin]


def _read_only_execution(state, mandate, pin, candidate, receipt, command, artifact):
    case = next(item for item in reviewer.read_intake(mandate, pin) if item.identity == artifact["case"])
    probes = (*case.installed, *reviewer.select_probes(case, artifact["added_probes"]))
    results = []
    for facts, expected in zip(artifact["witness"], ("supported", "refuted"), strict=True):
        observations = {probe.name: reviewer.evaluate(probe.routes, facts) for probe in probes}
        path = state / "observations.json"
        path.write_bytes(canonical(observations))
        value, cost = _phase([*command, "--candidate", candidate, "--review-receipt", receipt,
                              "--observations", str(path)])
        if value["verdict"] not in (expected, "needs-evidence") or any(
            value[key] is not flag for key, flag in reviewer.NO_AUTHORITY.items()
        ):
            raise ValueError("independently reviewed program returned an unsound witness verdict")
        results.append({"model_verdict": expected, "result": value, "cost": cost})
    return results


def _cycle(task, frontier, state, *, arm, inherited=None, execute=False):
    mandate, pin, inventory, inventory_pin = task
    worker = _worker(state, mandate, inventory, frontier)
    isolation, isolation_cost = _isolation(worker)
    result, worker_cost = _phase([
        *worker, "-m", "qualification.composed_discovery",
        *_arguments("/research", "/intake.json", pin, "/inventory.json", inventory_pin),
        "--frontier-source", "/frontier", "discover", "--arm", arm,
        *(("--inherited-capability", inherited) if inherited else ()),
    ])
    output = {"discovery": result, "isolation": isolation, "cost": {"namespace": isolation_cost, "worker": worker_cost}}
    if result["status"] == "no-qualified-diagnostic":
        return output
    command = [sys.executable, "-m", "cryptogenesis.composed_review",
               *_arguments(state, mandate, pin, inventory, inventory_pin)]
    candidate = result["candidate"]
    review, reviewer_cost = _phase([*command, "--candidate", candidate])
    if review["metrics"] != result["metrics"] or any(review[key] is not flag
                                                       for key, flag in reviewer.NO_AUTHORITY.items()):
        raise ValueError("independent compound diagnostic review disagreed with construction")
    artifact = retained(state / "composition-candidates", candidate)
    output.update(review=review, candidate=artifact,
                  graph=retained(state / "composition-graphs", result["graph"]))
    output["cost"]["independent_review"] = reviewer_cost
    if execute:
        output["observed_execution"] = _read_only_execution(state, mandate, pin, candidate, review["review_receipt"],
                                                             command, artifact)
    return output


def _matched(left, right):
    if (left["discovery"]["status"] != "quarantined" or right["discovery"]["status"] != "quarantined"
            or left["discovery"]["candidate"] != right["discovery"]["candidate"]
            or left["review"]["review_receipt"] != right["review"]["review_receipt"]):
        raise ValueError("screened and exact arms diverged from the matched review")
    return True


def _costs(cycles, extra=()):
    measurements = [*extra]
    counts = {"verification_calls": 0, "exact_search_states": 0, "qualification_assignments": 0, "screen_calls": 0}
    for cycle in cycles:
        measurements.extend(cycle["cost"].values())
        measurements.extend(item["cost"] for item in cycle.get("observed_execution", ()))
        for examined in cycle["discovery"]["considered"]:
            for name in counts:
                counts[name] += examined.get("search", {}).get(name, 0)
    return {**counts, **{field: sum(item[field] for item in measurements)
                         for field in ("cpu_ns", "wall_ns", "invocations")}, "cycle_model_invocations": 0}


def qualify(pilot, successor, frontier, state):
    started = perf_counter_ns()
    shared = state / "screened"
    first = _cycle(pilot, frontier, shared, arm="screened", execute=True)
    exact_first = _cycle(pilot, frontier, state / "exact-pilot", arm="exact", execute=True)
    incumbent = _cycle(pilot, frontier, state / "single-pilot", arm="single")
    _matched(first, exact_first)
    capability, retention_cost = _phase([
        sys.executable, "-m", "qualification.composed_discovery", *_arguments(shared, *pilot),
        "--frontier-source", str(frontier), "retain", "--candidate", first["discovery"]["candidate"],
        "--review", first["review"]["review_receipt"],
    ])
    transferred = _cycle(successor, frontier, shared, arm="screened",
                         inherited=capability["capability_receipt"], execute=True)
    exact_next = _cycle(successor, frontier, state / "exact-successor", arm="exact", execute=True)
    cold = _cycle(successor, frontier, state / "cold-successor", arm="screened", execute=True)
    _matched(transferred, exact_next)
    _matched(transferred, cold)
    if transferred["discovery"]["inherited"] != capability["id"]:
        raise ValueError("successor did not use the separately retained scope")
    report = {
        "schema": "cryptogenesis.composed-diagnostic-qualification.v1",
        "source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "pilot": {"screened": first, "exact": exact_first, "single_probe": incumbent},
        "successor": {"inherited": transferred, "exact": exact_next, "cold": cold},
        "retained_capability": capability, "retention_cost": retention_cost,
        "cycle_costs": {
            "screened_with_retention": _costs((first, transferred), (retention_cost,)),
            "exact_specialist": _costs((exact_first, exact_next)),
            "cold_successor": _costs((cold,)),
            "inherited_successor_including_retention": _costs((transferred,), (retention_cost,)),
        },
        "qualification_wall_ns": perf_counter_ns() - started,
        "cost_scope": "Per-arm phase CPU and wall include namespace checks, failed choices, independent verification, "
                      "two witnessed executions and retention where used. Human/model design, host orchestration CPU, "
                      "and provisioning remain unmetered. No production or approval authority is present.",
    }
    return {**report, "qualification_receipt": retain(state / "qualification-reports", report)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("pilot", "successor"):
        parser.add_argument(f"--{name}", type=Path, required=True)
        parser.add_argument(f"--{name}-pin", required=True)
        parser.add_argument(f"--{name}-inventory", type=Path, required=True)
        parser.add_argument(f"--{name}-inventory-pin", required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    args = parser.parse_args(argv)
    pilot = (args.pilot.resolve(), args.pilot_pin, args.pilot_inventory.resolve(), args.pilot_inventory_pin)
    successor = (args.successor.resolve(), args.successor_pin, args.successor_inventory.resolve(), args.successor_inventory_pin)
    try:
        with TemporaryDirectory(prefix="composition-gate-") as directory:
            outcome = qualify(pilot, successor, args.frontier_source.resolve(), Path(directory))
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"composed gate: child exit {error.returncode}: {error.stderr.decode()}")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"composed gate: {error}\n")
    print(json.dumps(outcome, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
