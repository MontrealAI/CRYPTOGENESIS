"""Reconcile immutable GitHub job archives with pinned lattice statements and raw kernel outputs."""

import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from qualification.emergence_replay import check_axioms, check_build, check_kernels, inventory, read_config
from qualification.frontier_math_scope import CONFIGS, UPSTREAM, audit_inventory

REPOSITORY = "MontrealAI/CRYPTOGENESIS"
REPOSITORY_ID = 1478386594
PARTS = ("build", *CONFIGS)
API = f"https://api.github.com/repos/{REPOSITORY}/actions"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check_zip(artifact, directory):
    with zipfile.ZipFile(artifact) as archive:
        paths = set()
        for item in archive.infolist():
            path = Path(item.filename)
            if path.is_absolute() or ".." in path.parts or path in paths:
                raise ValueError("invalid or duplicate archive path")
            paths.add(path)
        if sum(info.file_size for info in archive.infolist()) > 400000000:
            raise ValueError("unexpectedly large job evidence")
        archive.extractall(directory)
    manifest = directory / "SHA256SUMS"
    expected = {}
    for line in manifest.read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  \./([^\n]+)", line)
        if not match or match[2] in expected:
            raise ValueError("invalid job integrity manifest")
        expected[match[2]] = match[1]
    actual = {str(p.relative_to(directory)): digest(p)
              for p in directory.rglob("*") if p.is_file() and p != manifest}
    if expected != actual:
        raise ValueError("job integrity manifest disagrees with downloaded files")
    return actual


def check_export_targets(repository, part, directory):
    config = read_config(repository, part)
    log = (directory / f"comparator-{part}.log").read_text()
    rows = re.findall(r"^Exporting #\[([^\]]*)\] from (\S+)$", log, re.MULTILINE)
    if [module for _, module in rows] != [config["challenge_module"], config["solution_module"]]:
        raise ValueError("expected two exact module exports")
    selected = config["theorem_names"]
    for target_string, _ in rows:
        targets = target_string.split(", ")
        if targets[:4] != ["Quot", "Quot.mk", "Quot.lift", "Quot.ind"] or targets[4:4 + len(selected)] != selected:
            raise ValueError("raw exported targets differ from the pinned theorem identities")
    if rows[0][0] != rows[1][0]:
        raise ValueError("challenge and solution raw export targets differ")
    return {"raw_exports_checked": 2, "theorems_per_export": len(selected)}


def unique(items, key, value):
    matches = [item for item in items if item[key] == value]
    if len(matches) != 1:
        raise ValueError(f"expected a unique {key} equal to {value}")
    return matches[0]


def verify_part(directory, repository, selected, source_inventory, artifacts, jobs, part, run, attempt, harness):
    name = f"lattice-replay-{part}-{run}-{attempt}"
    archive = directory / f"{name}.zip"
    entry = unique(artifacts, "name", name)
    job = unique(jobs, "name", f"replay ({part})")
    source_run = entry["workflow_run"]
    if (source_run["id"] != run or source_run["head_sha"] != harness
            or source_run["repository_id"] != REPOSITORY_ID or source_run["head_repository_id"] != REPOSITORY_ID
            or entry["url"] != f"{API}/artifacts/{entry['id']}"):
        raise ValueError(f"GitHub artifact identity differs for {part}")
    if (job["run_id"] != run or job["run_attempt"] != attempt or job["head_sha"] != harness
            or job["run_url"] != f"{API}/runs/{run}" or job["status"] != "completed" or job["conclusion"] != "success"):
        raise ValueError(f"GitHub job did not complete successfully at the selected revision: {part}")
    step_name = ("Record each compared theorem's axiom dependencies" if part == "build"
                 else "Run pinned Comparator with Lean and nanoda")
    for name_of_step in ("Fetch pinned dependencies and build the selected Lean modules", step_name):
        if unique(job["steps"], "name", name_of_step)["conclusion"] != "success":
            raise ValueError(f"required step did not succeed: {name_of_step}")
    if entry["size_in_bytes"] != archive.stat().st_size or archive.stat().st_size > 400000000:
        raise ValueError(f"archive length differs for {part}")
    archive_digest = digest(archive)
    if entry["digest"] != "sha256:" + archive_digest:
        raise ValueError(f"archive digest differs for {part}")
    with TemporaryDirectory() as tmp:
        target = Path(tmp)
        files = check_zip(archive, target)
        embedded = json.loads((target / "job.json").read_text())
        expected = {"part": part, "status": "success", "source": UPSTREAM, "harness": harness,
                    "run": str(run), "attempt": str(attempt)}
        if embedded != expected:
            raise ValueError(f"embedded job identity differs for {part}")
        if json.loads((target / "selected-statements.json").read_text()) != selected:
            raise ValueError("job statement identities differ")
        if json.loads((target / "source-inventory.json").read_text())["inventory"] != source_inventory:
            raise ValueError("job source inventory differs")
        check_build(target / "build.log")
        if part == "build":
            report = check_axioms(repository, target / "axioms.log")
            if report != json.loads((target / "axioms.json").read_text()):
                raise ValueError("derived axiom report differs from raw output")
            outcome = {"axiom_inventory_names": len(report), "raw_axioms_sha256": files["axioms.log"]}
        else:
            report = check_kernels(repository, part, target / "comparator")
            if report != json.loads((target / "kernel-acceptance.json").read_text()):
                raise ValueError("derived checker report differs from raw logs")
            outcome = {**report, **check_export_targets(repository, part, target / "comparator")}
    return {"artifact_id": entry["id"], "archive_sha256": archive_digest, "job_id": job["id"], **outcome}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path, help="local Git repository containing the pinned publisher commit")
    parser.add_argument("--run", required=True, type=int)
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--harness", required=True)
    parser.add_argument("--part", choices=PARTS, help="emit one explicitly partial receipt, even for the build job")
    args = parser.parse_args()
    try:
        if min(args.run, args.attempt) <= 0 or not re.fullmatch(r"[a-f0-9]{40}", args.harness):
            raise ValueError("expected a positive run and attempt and an exact harness commit")
        artifacts = json.loads((args.archives / "github-artifacts.json").read_text())["artifacts"]
        jobs = json.loads((args.archives / "github-jobs.json").read_text())["jobs"]
        selected = inventory(args.source)
        source_inventory = audit_inventory(args.source)
        parts = (args.part,) if args.part else PARTS
        results = {p: verify_part(args.archives, args.source, selected, source_inventory, artifacts, jobs,
                                  p, args.run, args.attempt, args.harness) for p in parts}
        result = {"schema": "cryptogenesis.lattice-replay-receipt.v1", "source": UPSTREAM, "harness": args.harness,
                  "repository": REPOSITORY, "run": args.run, "attempt": args.attempt,
                  "scope": "partial" if args.part else "complete", "parts": results,
                  "verified_dual_kernel_statements": sum(r.get("selected", 0) for r in results.values()),
                  "verified_axiom_inventory_names": results.get("build", {}).get("axiom_inventory_names", 0)}
    except (ValueError, KeyError, OSError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"proof evidence rejected: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
