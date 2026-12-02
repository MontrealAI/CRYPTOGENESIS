"""Qualify staged diagnostics and successor transfer on an isolated worker."""

from argparse import ArgumentParser
import json
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import diagnostic_review as reviewer
from cryptogenesis.frontier_adapter import PINS
from cryptogenesis.research_storage import retain, retained


ROOT = Path(__file__).resolve().parents[1]


def _phase(command):
    prior = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = perf_counter_ns()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, check=True, timeout=25)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    return json.loads(result.stdout), {
        "wall_ns": perf_counter_ns() - started,
        "cpu_ns": round((after.ru_utime + after.ru_stime - prior.ru_utime - prior.ru_stime) * 1_000_000_000),
        "invocations": 1,
    }


def _sandbox(state, intake, frontier):
    command = ["unshare", "--user", "--map-root-user", "--net", "bwrap", "--unshare-all", "--share-net",
               "--die-with-parent", "--new-session", "--clearenv", "--setenv", "PATH", "/usr/bin:/bin", "--tmpfs", "/tmp",
               "--dev", "/dev", "--proc", "/proc"]
    for directory in ("/usr", "/lib", "/lib64", "/etc/ld.so.cache"):
        if Path(directory).exists():
            command.extend(("--ro-bind", directory, directory))
    command.extend(("--ro-bind", str(ROOT / "cryptogenesis"), "/code/cryptogenesis",
                    "--ro-bind", str(ROOT / "qualification/defensive_discovery.py"),
                    "/code/qualification/defensive_discovery.py",
                    "--ro-bind", str(intake.resolve()), "/intake.json",
                    "--tmpfs", "/research"))
    for relative in PINS:
        command.extend(("--ro-bind", str(frontier / relative), f"/frontier/{relative}"))
    for name in ("diagnostic-candidates", "diagnostic-graphs"):
        target = state / name
        target.mkdir(mode=0o700, exist_ok=True)
        command.extend(("--bind", str(target), f"/research/{name}"))
    for name in ("diagnostic-reviews", "diagnostic-flywheel", "diagnostic-capabilities"):
        target = state / name
        target.mkdir(mode=0o700, exist_ok=True)
        command.extend(("--ro-bind", str(target), f"/research/{name}"))
    return [*command, "--chdir", "/code", "/usr/bin/python3", "-sB"]


def _isolation(command):
    source = """
import json
from pathlib import Path
def readonly(path):
    try:
        with Path(path).open("ab"):
            pass
    except OSError:
        return True
    return False

print(json.dumps({
    "network": str(Path("/proc/self/ns/net").readlink()),
    "loopback_only": {line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]} == {"lo"},
    "review_intake_read_only": readonly("/intake.json"),
    "reviewer_source_read_only": readonly("/code/cryptogenesis/diagnostic_review.py"),
    "review_receipts_read_only": readonly("/research/diagnostic-reviews/worker-review"),
    "host_home_absent": not Path("/home").exists(),
}))
"""
    proof, cost = _phase([*command, "-c", source])
    proof["separate_network_namespace"] = proof.pop("network") != str(Path("/proc/self/ns/net").readlink())
    if not all(proof.values()):
        raise ValueError("diagnostic worker isolation check failed")
    return proof, cost


def _cycle(intake, pin, frontier, state, *, inherited=None):
    sandbox = _sandbox(state, intake, frontier)
    isolation, isolation_cost = _isolation(sandbox)
    worker = """
from contextlib import redirect_stdout
from io import StringIO
import json
import sys
from time import process_time_ns

started = process_time_ns()
from qualification.defensive_discovery import main
output = StringIO()
with redirect_stdout(output):
    status = main(sys.argv[1:])
if status:
    raise SystemExit(status)
print(json.dumps({"result": json.loads(output.getvalue()),
                  "python_worker_cpu_ns": process_time_ns() - started}))
"""
    observation, discovery_cost = _phase([
        *sandbox, "-c", worker, "--state", "/research",
        "--intake", "/intake.json", "--intake-sha256", pin, "--frontier-source", "/frontier", "discover", "--compare",
        *(("--inherited-capability", inherited) if inherited else ()),
    ])
    discovery = observation["result"]
    discovery_cost["python_worker_cpu_ns"] = observation["python_worker_cpu_ns"]
    if discovery["status"] != "quarantined" or not discovery["matches_exact_specialist"]:
        raise ValueError("diagnostic construction diverged from its matched exact control")
    candidate = discovery["candidate_receipt"]
    review_command = [sys.executable, "-m", "cryptogenesis.diagnostic_review", "--state", str(state),
                      "--intake", str(intake), "--intake-sha256", pin, "--candidate", candidate]
    review, review_cost = _phase(review_command)
    if review["metrics"] != discovery["metrics"] or any(review[key] is not flag for key, flag in reviewer.NO_AUTHORITY.items()):
        raise ValueError("separate diagnostic review disagreed with the worker")
    return {
        "discovery": discovery, "review": review, "isolation": isolation,
        "phase_cost": {"namespace_check": isolation_cost, "worker_and_controls": discovery_cost,
                       "independent_review": review_cost},
        "candidate": retained(state / "diagnostic-candidates", candidate),
        "graph": retained(state / "diagnostic-graphs", discovery["graph_receipt"]),
    }


def qualify(pilot, pilot_pin, successor, successor_pin, frontier, state):
    initial = _cycle(pilot, pilot_pin, frontier, state)
    capability, retention_cost = _phase([
        sys.executable, "-m", "qualification.defensive_discovery", "--state", str(state),
        "--intake", str(pilot), "--intake-sha256", pilot_pin, "--frontier-source", str(frontier),
        "retain", "--candidate", initial["discovery"]["candidate_receipt"], "--review", initial["review"]["review_receipt"],
    ])
    transferred = _cycle(successor, successor_pin, frontier, state, inherited=capability["capability_receipt"])
    if transferred["discovery"]["inherited"] != capability["id"]:
        raise ValueError("successor did not use the independently retained scope")
    report = {
        "schema": "cryptogenesis.diagnostic-qualification.v1",
        "source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "pilot": initial, "retained_capability": capability, "retention_cost": retention_cost, "successor": transferred,
        "cost_scope": "Wall time covers each full phase. The namespace wrapper and the inner Python worker CPU are "
                      "reported separately. Kernel namespace overhead, model and human effort remain unmetered.",
        "authority": "advisory",
    }
    report["report_receipt"] = retain(state / "diagnostic-qualifications", report)
    return report


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument("--pilot-pin", required=True)
    parser.add_argument("--successor", type=Path, required=True)
    parser.add_argument("--successor-pin", required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        with TemporaryDirectory(prefix="diagnostic-gate-") as state:
            report = qualify(args.pilot.resolve(), args.pilot_pin, args.successor.resolve(), args.successor_pin,
                             args.frontier_source.resolve(), Path(state))
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"diagnostic gate: process failed with exit {error.returncode}: {error.stderr.decode()}")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"diagnostic gate: {error}\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
