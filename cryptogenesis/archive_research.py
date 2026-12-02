"""Evaluate compressed transport of an already authenticated public archive."""

from __future__ import annotations

import argparse
from gzip import compress, GzipFile
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import platform
import tempfile
from time import perf_counter_ns
import zlib

from .archive import verify_archive
from .research import EVIDENCE_SCHEMA, PROPOSAL_SCHEMA, ResearchJournal
from .wallet import read_json, write_json

MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
REQUIRED_CASES = ("signed_content_preserved", "external_checkpoint_checked", "truncation_rejected")


def hash_bytes(data):
    return sha256(data).hexdigest()


def hash_object(data):
    return hash_bytes(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def expand(data, limit):
    with GzipFile(fileobj=BytesIO(data)) as stream:
        expanded = stream.read(limit + 1)
    if len(expanded) > limit:
        raise ValueError("expanded archive exceeds the declared byte budget")
    return expanded


def refused(operation):
    try:
        operation()
    except (ValueError, OSError, EOFError, zlib.error):
        return True
    return False


def run(archive, checkpoint, output):
    if archive.is_symlink() or not archive.is_file():
        raise ValueError("choose a regular public archive")
    with archive.open("rb") as stream:
        data = stream.read(MAX_ARCHIVE_BYTES + 1)
    if not data or len(data) > MAX_ARCHIVE_BYTES:
        raise ValueError("public archive exceeds the selected research workload budget")
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = {
        "archive_verifier": hash_bytes(Path(__file__).with_name("archive.py").read_bytes()),
        "experiment": hash_bytes(Path(__file__).read_bytes()),
        "format": "cryptogenesis.archive.v1",
    }
    workload = hash_object({
        "public_archive": hash_bytes(data), "operator_supplied_checkpoint": checkpoint,
    })
    policy = hash_object({
        "verifier": manifest["archive_verifier"], "externally_supplied_checkpoint": True,
        "unchanged_canonical_bytes": True, "maximum_expanded_bytes": MAX_ARCHIVE_BYTES,
    })
    roles = {
        "baseline": {"artifact_sha256": hash_object({**manifest, "packaging": "identity"}),
                     "security_policy_sha256": policy},
        "candidate": {"artifact_sha256": hash_object({**manifest, "packaging": "gzip-6"}),
                      "security_policy_sha256": policy},
    }
    proposal = {
        "schema": PROPOSAL_SCHEMA,
        "title": "Lossless gzip for standalone signed archive transport",
        "hypothesis": "Reduce bytes for standalone public archive transport by at least 5 percent while preserving the exact signed archive and checkpoint validation.",
        "baseline_rationale": "Use the existing canonical uncompressed JSONL archive with its full completion record and authenticated replay. This workload compares standalone artifacts. Existing transport compression can already capture the same gain.",
        **roles,
        "workload_sha256": workload,
        "acceptance": {
            "objective": {"metric": "artifact_bytes", "direction": "lower", "min_improvement_bps": 500},
            "guardrails": [{"metric": "expanded_bytes", "direction": "lower", "max_regression_bps": 0}],
            "required_security_cases": list(REQUIRED_CASES),
        },
    }
    journal = ResearchJournal(output / "research-journal.jsonl")
    proposal_record = journal.create(proposal)
    environment = {"platform": platform.platform(), "python": platform.python_version(),
                   "zlib": zlib.ZLIB_RUNTIME_VERSION}
    outcomes = {}
    mismatch = {**checkpoint, "block_id": "0" * 96 + ":" + "0" * 96}
    with tempfile.TemporaryDirectory(prefix="cryptogenesis-archive-research-") as directory:
        candidate_archive = Path(directory) / "decoded.jsonl"
        for role in roles:
            started = perf_counter_ns()
            if role == "candidate":
                artifact = compress(data, compresslevel=6, mtime=0)
                decode = lambda payload: expand(payload, len(data))
            else:
                artifact = data
                decode = bytes
            expanded = decode(artifact)
            unpacked = perf_counter_ns()
            candidate_archive.write_bytes(expanded)
            checked = verify_archive(candidate_archive, checkpoint=checkpoint)
            verified = perf_counter_ns()

            def verify_truncated():
                candidate_archive.write_bytes(decode(artifact[:-12]))
                verify_archive(candidate_archive, checkpoint=checkpoint)

            trust_checked = checked.height >= checkpoint["height"] and refused(
                lambda: verify_archive(candidate_archive, checkpoint=mismatch)
            )
            log = {
                "environment": environment,
                "artifact_sha256": hash_bytes(artifact),
                "artifact_bytes": len(artifact), "expanded_bytes": len(expanded),
                "encode_and_decode_ns": unpacked - started, "verify_and_write_ns": verified - unpacked,
                "verified_height": checked.height, "verified_tip": checked.tip,
                "cases": dict(zip(REQUIRED_CASES, (
                    expanded == data, trust_checked, refused(verify_truncated),
                ))),
            }
            log_digest = hash_object(log)
            log_path = output / "logs" / f"{log_digest}.json"
            log_path.parent.mkdir(mode=0o700, exist_ok=True)
            try:
                write_json(log_path, log)
            except FileExistsError:
                if hash_object(read_json(log_path)) != log_digest:
                    raise ValueError("an existing research log does not match its digest")
            outcomes[role] = {
                **roles[role], "workload_sha256": workload, "environment_sha256": hash_object(environment),
                "run_log_sha256": log_digest, "measurement_kind": "observed",
                "metrics": {"artifact_bytes": len(artifact), "expanded_bytes": len(expanded)},
                "security_cases": log["cases"],
            }

    evidence = {
        "schema": EVIDENCE_SCHEMA, "proposal_id": proposal_record["proposal_id"], **outcomes,
        "notes": "One public chain archive and one local host, with the same canonical bytes and verification policy. Timings in run logs are individual observations. No changes to consensus, wallet, or network activation.",
    }
    result = journal.evaluate(proposal_record["proposal_id"], evidence)
    report = {
        "proposal_id": result["proposal_id"], "record_id": result["record_id"],
        "decision": result["payload"]["decision"], "observation": evidence["notes"],
    }
    write_json(output / "report.json", report, replace=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.archive, read_json(args.checkpoint), args.output), indent=2))


if __name__ == "__main__":
    main()
