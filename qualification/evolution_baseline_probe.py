"""Observe which unmodified EMERGENCE entry points accept a new research case."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from qualification.evolution_receipt_cases import BASE, build, canonical


def qualify(root, frontier):
    project = root.resolve()
    actual = subprocess.check_output(["git", "-C", str(project), "rev-parse", "HEAD"], text=True).strip()
    if actual != BASE or subprocess.check_output(["git", "-C", str(project), "diff", "HEAD", "--",
                                                 "cryptogenesis", "qualification"]).strip():
        raise ValueError("supply a clean checkout of the frozen EMERGENCE code")
    task = next(iter(build()[0].values()))
    raw = canonical(task)
    input_digest = sha256(raw).hexdigest()
    probe = """from cryptogenesis.continuum_missions import OBJECTIVE_MISSIONS, run_selected
from pathlib import Path
import json
name = 'receipt-binding-evidence'
if name in OBJECTIVE_MISSIONS:
    raise ValueError("new mission unexpectedly registered")
try:
    run_selected({name: {"review_status": "reopened"}}, Path("/unused"))
except KeyError as exc:
    if exc.args != (name,):
        raise
    print(json.dumps({"admitted": False, "registered": OBJECTIVE_MISSIONS}))
"""
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "case.json"
        path.write_bytes(raw)
        arguments = ["--input", str(path), "--expected-sha256", input_digest]
        result = subprocess.run([sys.executable, "-B", "-c", probe], cwd=project, capture_output=True,
                                check=True, text=True, timeout=30)
        actions = {"fixed_mission_dispatch": json.loads(result.stdout)}
        for module, extra in (("qualification.correlated_readiness", ["--frontier-source", str(frontier.resolve())]),
                              ("qualification.cost_method", [])):
            proc = subprocess.run([sys.executable, "-B", "-m", module, *arguments, *extra], cwd=project,
                                  capture_output=True, text=True, timeout=30)
            if proc.returncode == 0 or proc.stdout.strip() or not proc.stderr.strip():
                raise ValueError(f"baseline behavior changed for {module}")
            actions[module] = {"admitted": False, "exit_status": proc.returncode,
                               "diagnostic": proc.stderr.strip().splitlines()[-1]}
    return {"source": BASE, "input_sha256": input_digest, "checked_interfaces": actions,
            "scope": "Exact, existing fixed-mission dispatch and both advisory command interfaces. Domain-specific certificate and source verifiers remain the complete conventional paths."}


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--baseline-root", type=Path, required=True)
    p.add_argument("--frontier-source", type=Path, required=True)
    opt = p.parse_args()
    print(json.dumps(qualify(opt.baseline_root, opt.frontier_source), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
