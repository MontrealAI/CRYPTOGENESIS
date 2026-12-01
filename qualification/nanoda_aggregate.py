"""Independently aggregate a complete immutable nanoda compatibility run."""

from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path, PurePosixPath
import re

from qualification.cross_round_proof import AXIOMS, TARGETS
from qualification.nanoda_matrix import CHECKERS, COUNTS

SOURCE = "487d55985d80f85f6b749248c513ec43eae38336"
BASELINE = "0da9f98feadd3a0a2ef4b3dbcf52a298a6fef929"
CANDIDATE = "7aa17cf6d5aca6a298db935f5a317076db2d1e25"
LEAN = "e8baaa71855a616dc351028f3ad2200051b0671f423a1696a100e809302d5550"
EXPORTER = "076e8e57707e813375e8f9da8bf989799ace9680"
PARTS = ("consensus", "build", *COUNTS)
COMMIT = re.compile(r"[0-9a-f]{40}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_manifest(directory):
    manifest = directory / "SHA256SUMS"
    checked = set()
    for line in manifest.read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  \./(.+)", line)
        if not match:
            raise ValueError("invalid hosted evidence manifest line")
        expected, name = match.groups()
        relative = PurePosixPath(name)
        if name != relative.as_posix() or relative.is_absolute() or ".." in relative.parts or name in checked:
            raise ValueError("unsafe or duplicate hosted evidence path")
        path = directory
        for part in relative.parts:
            path /= part
            if path.is_symlink():
                raise ValueError("hosted evidence cannot contain a symbolic link")
        if file_hash(path) != expected:
            raise ValueError(f"hosted evidence digest mismatch: {name}")
        checked.add(name)
    present = {path.relative_to(directory).as_posix() for path in directory.rglob("*") if path.is_file()}
    if present - {"SHA256SUMS"} != checked:
        raise ValueError("hosted evidence files differ from the hashed inventory")
    return file_hash(manifest)


def read_json(path):
    return json.loads(path.read_bytes())


def commitments(path):
    lines = path.read_text().splitlines()
    required = {f"publisher {SOURCE}", f"exporter {EXPORTER}",
                f"nanoda-baseline {BASELINE}", f"nanoda-candidate {CANDIDATE}"}
    if not required <= set(lines) or not any(line.startswith(LEAN + " ") for line in lines):
        raise ValueError("tool revision commitments differ from the approved experiment")
    rows = {}
    for label, rev in zip(CHECKERS, (BASELINE, CANDIDATE), strict=True):
        matches = [line.split()[0] for line in lines if f"/nanoda-{rev}/target/release/nanoda_bin" in line]
        if len(matches) != 1 or not SHA256.fullmatch(matches[0]):
            raise ValueError("missing checker binary commitment")
        rows[label] = matches[0]
    return rows


def decide(root, harness, run, attempt, *, consensus_generation=None):
    consensus_generation = consensus_generation or (harness, run, attempt)
    if not COMMIT.fullmatch(harness) or not COMMIT.fullmatch(consensus_generation[0]):
        raise ValueError("require a separately pinned complete harness revision")
    receipts, names = {}, set()
    axioms_per_statement = None
    for part in PARTS:
        path = root / part
        manifest_sha = verify_manifest(path)
        meta = read_json(path / "job.json")
        head, job_run, job_attempt = consensus_generation if part == "consensus" else (harness, run, attempt)
        if meta != {"part": part, "status": "success", "harness": head, "source": SOURCE,
                    "run": str(job_run), "attempt": str(job_attempt)}:
            raise ValueError(f"missing successful exact-generation receipt for {part}")
        if part == "build":
            axioms_per_statement = read_json(path / "axioms.json")
            receipts[part] = {"manifest_sha256": manifest_sha}
            continue
        result = read_json(path / "requalification.json")
        if result["part"] != part or result["verdict"] != "pass":
            raise ValueError(f"unaccepted checker comparison for {part}")
        if set(result["checkers"]) != set(CHECKERS):
            raise ValueError(f"expected both checker results for {part}")
        theorem_names = result["theorems"]
        if part == "consensus":
            if tuple(theorem_names) != TARGETS:
                raise ValueError("consensus theorem identities differ from the frozen set")
            a, b = (result["checkers"][key] for key in CHECKERS)
            for name in ("valid", "wrong-term", "withheld-axiom"):
                if any(not verdict[name]["expected_observed"] for verdict in (a, b)):
                    raise ValueError(f"consensus control disagrees: {name}")
                if any(a[name][key] != b[name][key] for key in ("input_sha256", "config_sha256")):
                    raise ValueError(f"consensus control inputs differ: {name}")
        else:
            if len(theorem_names) != COUNTS[part] or len(set(theorem_names)) != COUNTS[part]:
                raise ValueError(f"missing or repeated theorem identities in {part}")
            if set(theorem_names) & names or set(result["axiom_policy"]) != AXIOMS:
                raise ValueError("overlapping theorems or changed axiom policy")
            names.update(theorem_names)
            a, b = (result["checkers"][key] for key in CHECKERS)
            if len(a["input_sha256"]) != 1 or a["input_sha256"] != b["input_sha256"]:
                raise ValueError(f"lattice checkers did not receive the same export in {part}")
            for verdict in (a, b):
                if not verdict["accepted"] or len(verdict["status_and_wall_ms"]) != 1 or verdict["status_and_wall_ms"][0][0]:
                    raise ValueError(f"lattice checker failed in {part}")
        receipts[part] = {
            "manifest_sha256": manifest_sha, "receipt_sha256": file_hash(path / "requalification.json"),
            "binary_sha256": commitments(path / "tool-commitments.txt"),
        }
    if len(names) != 385 or set(axioms_per_statement) != names:
        raise ValueError("lattice input and axiom records do not cover the same 385 statements")
    if any(set(used) != AXIOMS for used in axioms_per_statement.values()):
        raise ValueError("the new lattice axiom inventory differs from the original scope")
    return {
        "schema": "cryptogenesis.nanoda-requalification.v1", "verdict": "pass",
        "harness": harness, "run": run, "attempt": attempt, "publisher": SOURCE,
        "consensus_generation": dict(zip(("harness", "run", "attempt"), consensus_generation, strict=True)),
        "baseline": BASELINE, "candidate": CANDIDATE, "lean_binary_sha256": LEAN,
        "consensus_theorems": len(TARGETS), "lattice_statements": len(names),
        "parts": receipts, "production_authority": False,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Extract verified artifacts into one directory per matrix part")
    parser.add_argument("--harness", required=True)
    parser.add_argument("--run", required=True, type=int)
    parser.add_argument("--attempt", required=True, type=int)
    parser.add_argument("--consensus-harness")
    parser.add_argument("--consensus-run", type=int)
    parser.add_argument("--consensus-attempt", type=int)
    options = parser.parse_args()
    consensus = (options.consensus_harness, options.consensus_run, options.consensus_attempt)
    if any(consensus) and not all(consensus):
        parser.error("pin the separate consensus harness, run and attempt together")
    try:
        report = decide(options.root, options.harness, options.run, options.attempt,
                        consensus_generation=consensus if all(consensus) else None)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"nanoda qualification incomplete: {exc}\n")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
