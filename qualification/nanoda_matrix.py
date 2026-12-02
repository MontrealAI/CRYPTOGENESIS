"""Requalify the frozen public proof exports with two independently built checker revisions."""

from argparse import ArgumentParser
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns

from cryptogenesis.sovereign_pq import export_network_filter
from qualification import cross_round_proof
from qualification.cross_round_proof import AXIOMS, TARGETS
from qualification.frontier_kernel_replay import _export_inventory, _sandbox, _wrong_proof_term
from cryptogenesis.research_storage import sha256

COUNTS = {"paper1": 185, "papers2to4": 137, "machine": 63}
CHECKERS = ("nanoda-baseline", "nanoda-candidate")
HEX_PATTERN = r"[0-9a-f]{64}"


def instrument(path):
    """Measure the actual file passed to each pinned Comparator checker."""
    code = path.read_text()
    changes = (
        (
            "    solutionHandle.flush\n\n    let mut kernelArgs",
            """    solutionHandle.flush
    let digest ← IO.Process.output { cmd := "/usr/bin/sha256sum", args := #[solutionPath.toString] }
    if digest.exitCode != 0 then
      throw <| IO.userError "could not hash the shared proof export"
    IO.println s!"REQUAL-INPUT {kernelName} {digest.stdout.trimAscii.toString}"

    let mut kernelArgs""",
        ),
        (
            "      let ret ← proc.wait\n",
            """      let ret ← proc.wait
      IO.println s!"REQUAL-EXIT {kernelName} {ret}"
""",
        ),
        (
            "    try\n      let proc ← IO.Process.spawn {",
            """    try
      let started ← IO.monoMsNow
      let proc ← IO.Process.spawn {""",
        ),
        (
            '      IO.println s!"REQUAL-EXIT {kernelName} {ret}"',
            """      let stopped ← IO.monoMsNow
      IO.println s!"REQUAL-EXIT {kernelName} {ret} {stopped - started}" """.rstrip(),
        ),
    )
    for original, changed in changes:
        if code.count(original) != 1:
            raise ValueError("source differs from the frozen Comparator instrumentation anchors")
        code = code.replace(original, changed, 1)
    path.write_text(code)


def lattice_result(out, part, status):
    original = (out / "original-config.json").read_bytes()
    declared = json.loads(original)
    names = declared["theorem_names"]
    lines = (out / "comparator.log").read_text().splitlines()
    rows = {}
    for checker in CHECKERS:
        hashes = [m[1] for line in lines if (m := re.fullmatch(
            rf"REQUAL-INPUT {checker} ({HEX_PATTERN})\s+.+", line))]
        exits = [(int(m[1]), int(m[2])) for line in lines if (m := re.fullmatch(
            rf"REQUAL-EXIT {checker} ([0-9]+) ([0-9]+)", line))]
        rows[checker] = {
            "input_sha256": hashes,
            "status_and_wall_ms": exits,
            "accepted": lines.count(f"{checker} kernel accepts the solution") == 1,
        }
    baseline, candidate = rows.values()
    exact_input = len(baseline["input_sha256"]) == 1 and baseline["input_sha256"] == candidate["input_sha256"]
    passed = (
        status == 0
        and exact_input
        and len(names) == len(set(names)) == COUNTS[part]
        and set(declared["permitted_axioms"]) == AXIOMS
        and lines.count("Lean default kernel accepts the solution") == 1
        and lines.count("Your solution is okay!") == 1
        and all(row["accepted"] and len(row["status_and_wall_ms"]) == 1
                and row["status_and_wall_ms"][0][0] == 0 for row in rows.values())
    )
    return {
        "part": part, "verdict": "pass" if passed else "needs-review", "theorems": names,
        "axiom_policy": sorted(declared["permitted_axioms"]), "input_bytes_identical": exact_input,
        "original_config_sha256": sha256(original), "comparator_exit_status": status,
        "checkers": rows,
    }


def hosted_sandbox(workspace, lean_root, nanoda, policy):
    """Apply the same seccomp and mount restrictions on hosted Ubuntu runners."""
    # Only disposable public staging is shared with the launcher.
    workspace.chmod(0o777)
    command = _sandbox(workspace, lean_root, nanoda, policy)
    command[0] = "/usr/bin/bwrap"
    command.insert(1, "--unshare-net")
    command[command.index("--seccomp") + 1] = "3"
    policy_path = f"/proc/{os.getpid()}/fd/{policy.fileno()}"
    # The runner permits a privileged launcher but restricts unprivileged UID maps.
    # No Python, Lean source or proof checker runs outside the restricted namespace as root.
    return ["/usr/bin/sudo", "-n", "/bin/sh", "-c",
            'exec 3< "$1"; shift; exec "$@"', "open-seccomp-policy", policy_path, *command]


def consensus_result(out, old, candidate, *, sandbox=_sandbox):
    prior = json.loads((out / "consensus/receipt.json").read_text())
    with gzip.open(out / "consensus/export.ndjson.gz", "rb") as stream:
        export = stream.read(8 * 1024 * 1024 + 1)
    metadata, theorems, axioms = _export_inventory(export)
    if (len(export) != prior["export_bytes"] or sha256(export) != prior["export_sha256"]
            or not set(TARGETS) <= theorems.keys() or tuple(prior["targets"]) != TARGETS
            or axioms != AXIOMS):
        raise ValueError("generated consensus export differs from its retained receipt")
    wrong = _wrong_proof_term(export, theorems, (TARGETS[0], TARGETS[2]))
    if sha256(wrong) != prior["wrong_proof_term_rejected_sha256"]:
        raise ValueError("wrong-term control differs from the recorded construction")
    cases = {
        "valid": (export, sorted(AXIOMS)),
        "wrong-term": (wrong, sorted(AXIOMS)),
        "withheld-axiom": (export, sorted(AXIOMS - {"Classical.choice"})),
    }
    lean_root = Path(shutil.which("lean")).resolve().parent.parent
    rows = {}
    with TemporaryDirectory() as tmp, TemporaryFile() as policy:
        room = Path(tmp)
        export_network_filter(policy.fileno())
        for checker, binary in zip(CHECKERS, (old, candidate), strict=True):
            rows[checker] = {}
            for name, (payload, allowed) in cases.items():
                config = {
                    "export_file_path": "/lab/proof.ndjson", "num_threads": 1,
                    "permitted_axioms": allowed, "unpermitted_axiom_hard_error": True,
                    "nat_extension": True, "string_extension": True, "print_axioms": False,
                    "print_success_message": True,
                }
                config_text = json.dumps(config, sort_keys=True).encode()
                (room / "proof.ndjson").write_bytes(payload)
                (room / "nanoda.json").write_bytes(config_text)
                policy.seek(0)
                stem = out / f"{checker}-{name}"
                invocation = sandbox(room, lean_root, binary.resolve(strict=True), policy)
                invocation[invocation.index("/lab") - 2] = "--ro-bind"
                command = ["/usr/bin/time", "-v", "-o", str(stem.with_suffix(".resources")),
                           *invocation, "/nanoda", "nanoda.json"]
                start = perf_counter_ns()
                with stem.with_suffix(".stdout").open("wb") as stdout, stem.with_suffix(".stderr").open("wb") as stderr:
                    try:
                        result = subprocess.run(command, pass_fds=(policy.fileno(),), stdin=subprocess.DEVNULL,
                                                stdout=stdout, stderr=stderr, check=False, timeout=90)
                        code = result.returncode
                    except subprocess.TimeoutExpired:
                        code = "timeout"
                stdout = stem.with_suffix(".stdout").read_bytes()
                stderr = stem.with_suffix(".stderr").read_bytes()
                if name == "valid":
                    expected = f'Checked {prior["declarations_checked"]} declarations with no errors'.encode()
                    matched = code == 0 and stdout.strip() == expected and not stderr
                elif name == "wrong-term":
                    matched = code == 101 and not stdout and b"assertion failed: self.def_eq(u, v)" in stderr
                else:
                    matched = code == 1 and not stdout and b'unpermitted axiom "Classical.choice"' in stderr
                rows[checker][name] = {
                    "expected_observed": matched, "exit": code, "elapsed_ns": perf_counter_ns() - start,
                    "input_sha256": sha256(payload), "config_sha256": sha256(config_text),
                    "stdout_sha256": sha256(stdout), "stderr_sha256": sha256(stderr),
                }
    passed = all(row["expected_observed"] for checker in rows.values() for row in checker.values())
    return {
        "part": "consensus", "verdict": "pass" if passed else "needs-review",
        "input_sha256": sha256(export), "theorems": TARGETS, "declarations": prior["declarations_checked"],
        "metadata": metadata, "scope": "Certified consensus model only.",
        "upstream_regression": "No separate upstream test fixture was identified in PR #98.",
        "checkers": rows,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--instrument", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--part", choices=COUNTS)
    parser.add_argument("--comparator-status", type=int)
    parser.add_argument("--old", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--hosted-baseline-source", type=Path)
    parser.add_argument("--exporter", type=Path)
    args = parser.parse_args()
    if args.instrument:
        instrument(args.instrument)
        return 0
    if not args.out or (args.part is None and not (args.old and args.candidate)):
        parser.error("supply the output directory and both consensus checkers or the lattice part")

    sandbox = _sandbox
    if args.hosted_baseline_source:
        if args.part or not args.exporter:
            parser.error("hosted consensus needs the pinned exporter and both checkers")
        sandbox = hosted_sandbox
        cross_round_proof._sandbox = sandbox
        lean_root = Path(shutil.which("lean")).resolve().parent.parent
        # A runner-owned repository may be unreadable to the mapped launcher.
        # Generate only fixed public proof inputs in a disposable staging root.
        with TemporaryDirectory() as tmp:
            stage = Path(tmp)
            stage.chmod(0o755)

            for name in ("old", "candidate"):
                target = stage / name
                shutil.copyfile(getattr(args, name), target)
                target.chmod(0o555)
                setattr(args, name, target)
            receipt = cross_round_proof.replay(
                lean_root, args.exporter, args.hosted_baseline_source, args.old,
                sha256(args.old.read_bytes()), stage / "consensus",
            )
            shutil.copytree(stage / "consensus", args.out / "consensus")
            report = consensus_result(args.out, args.old, args.candidate, sandbox=sandbox)
        (args.out / "baseline-export.json").write_text(json.dumps(receipt, sort_keys=True) + "\n")

    elif args.part:
        report = lattice_result(args.out, args.part, args.comparator_status)
    else:
        report = consensus_result(args.out, args.old, args.candidate, sandbox=sandbox)
    (args.out / "requalification.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "theorems"}, sort_keys=True))
    return 0 if report["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
