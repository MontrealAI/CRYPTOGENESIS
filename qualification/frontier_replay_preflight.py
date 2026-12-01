"""Check the pinned publisher workload and the worker's measured replay headroom."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

from cryptogenesis.sovereign_pq import LabError
from qualification.frontier_kernel_replay import assess_resources
from qualification.frontier_math_scope import LINUX_X86_64_BINARY_SHA256, audit_inventory


def preflight(snapshot, workspace, lean_root):
    inventory = audit_inventory(snapshot)
    workspace = workspace.resolve(strict=True)
    if not workspace.is_dir():
        raise LabError("the proof workspace must be a directory")
    measured = assess_resources(workspace)
    estimates = measured["publisher_estimates"]
    tools = {name: shutil.which(name) is not None for name in ("git", "go", "cargo", "jq")}
    for name in ("lean", "lake"):
        binary = lean_root / "bin" / name
        tools[name] = binary.is_file() and os.access(binary, os.X_OK)
    lean_pin = None
    if tools["lean"] and measured["architecture"] == "x86_64":
        with (lean_root / "bin" / "lean").open("rb") as stream:
            lean_pin = sha256(stream.read(1024 * 1024 + 1)).hexdigest() == LINUX_X86_64_BINARY_SHA256
    capacity = {
        "workspace_headroom": measured["free_bytes_in_workspace"] >= estimates["workspace_bytes"],
        "lake_memory_headroom": measured["available_memory_bytes"] >= estimates["lake_memory_bytes"],
        "comparator_memory_headroom": measured["available_memory_bytes"] >= estimates["comparator_peak_memory_bytes"],
    }
    blockers = [name for name, passes in capacity.items() if not passes]
    blockers.extend(f"missing_{name}" for name, present in tools.items() if not present)
    if lean_pin is False:
        blockers.append("lean_x86_64_binary_pin_mismatch")
    return {
        "schema": "cryptogenesis.frontier-replay-preflight.v1",
        "upstream_commit": inventory["upstream_commit"], "lattices_tree": inventory["lattices_tree"],
        "selected_statements": inventory["comparator_covered_statements"],
        "configured_secondary_kernel": inventory["configured_secondary_kernel"],
        "expected_toolchain": inventory["lean_toolchain_pin"], "publisher_tool_presence": tools,
        "lean_x86_64_binary_pin_matches": lean_pin, "worker": measured, "capacity": capacity,
        "capacity_or_tool_blockers": sorted(blockers),
        "worker_precheck": "BLOCKED" if blockers else "ESTIMATED HEADROOM PRESENT",
        "published_proof_replay": "NOT RUN",
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("snapshot", "workspace", "lean-root"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = preflight(**vars(args))
    except (LabError, OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f"proof preflight refused: {error}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    return 2 if result["capacity_or_tool_blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
