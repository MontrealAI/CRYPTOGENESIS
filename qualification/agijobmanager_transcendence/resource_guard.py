"""Assess a local funded-Job batch between independently reconciled checkpoints."""

from argparse import ArgumentParser
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from cryptogenesis.wallet import write_json


@dataclass(frozen=True)
class Space:
    bytes: int
    inodes: int

    def __post_init__(self):
        if any(type(value) is not int or value < 0 for value in (self.bytes, self.inodes)):
            raise ValueError("filesystem reserves must be nonnegative integers")


def boot_commitment():
    return sha256(Path("/proc/sys/kernel/random/boot_id").read_bytes()).hexdigest()


def assess(root, *, deadline_ns, expected_boot, floor, next_batch, next_batch_ns, checkpoint=None):
    """Read available resources without starting work or changing any state."""
    if type(deadline_ns) is not int or deadline_ns <= 0 or type(next_batch_ns) is not int or next_batch_ns < 0:
        raise ValueError("include a positive monotonic deadline and a nonnegative batch time reserve")
    if not root.is_dir():
        raise ValueError("use an existing directory on the actual campaign filesystem")
    current_boot = boot_commitment()
    filesystem = os.statvfs(root)
    observed_ns = time.monotonic_ns()
    available_bytes = filesystem.f_bavail * filesystem.f_frsize
    available_inodes = filesystem.f_favail if filesystem.f_files > 0 and filesystem.f_favail >= 0 else None
    required_bytes = floor.bytes + next_batch.bytes
    required_inodes = floor.inodes + next_batch.inodes
    remaining_ns = deadline_ns - observed_ns if current_boot == expected_boot else None
    reasons = []
    if remaining_ns is None:
        reasons.append("monotonic_boot_changed")
    elif remaining_ns <= 0 or remaining_ns < next_batch_ns:
        reasons.append("wall_time_reserve")
    if available_bytes < required_bytes:
        reasons.append("free_bytes_reserve")
    if required_inodes and (available_inodes is None or available_inodes < required_inodes):
        reasons.append("free_inodes_reserve")
    return {"schema": "sovereign.agijobmanager.local-load-resource-check.v1",
            "decision": "REFUSE_NEXT_BATCH" if reasons else "RESOURCE_CHECK_PASS",
            "reasons": reasons, "checkpoint": checkpoint,
            "available_bytes": available_bytes, "required_bytes": required_bytes,
            "available_inodes": available_inodes, "required_inodes": required_inodes,
            "observed_monotonic_ns": str(observed_ns), "remaining_ns": None if remaining_ns is None else str(remaining_ns),
            "next_batch_ns": str(next_batch_ns)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory on the filesystem used by the next batch")
    parser.add_argument("--deadline-ns", type=int, required=True)
    parser.add_argument("--boot-sha256", required=True, help="SHA-256 of Linux boot_id bytes at campaign start")
    parser.add_argument("--minimum-free-bytes", type=int, required=True)
    parser.add_argument("--minimum-free-inodes", type=int, required=True)
    parser.add_argument("--next-batch-bytes", type=int, required=True)
    parser.add_argument("--next-batch-inodes", type=int, required=True)
    parser.add_argument("--next-batch-ns", type=int, required=True)
    parser.add_argument("--checkpoint", help="last independently verified checkpoint reference")
    parser.add_argument("--receipt", type=Path, help="new receipt path on storage reserved for evidence")
    args = parser.parse_args(argv)
    try:
        report = assess(args.root, deadline_ns=args.deadline_ns, expected_boot=args.boot_sha256,
                        floor=Space(args.minimum_free_bytes, args.minimum_free_inodes),
                        next_batch=Space(args.next_batch_bytes, args.next_batch_inodes),
                        next_batch_ns=args.next_batch_ns, checkpoint=args.checkpoint)
    except (OSError, ValueError) as error:
        parser.exit(1, f"resource check could not verify the execution environment: {error}\n")
    print(json.dumps(report, sort_keys=True), flush=True)
    if args.receipt is not None:
        try:
            write_json(args.receipt, report)
        except (OSError, ValueError) as error:
            parser.exit(1, f"resource receipt could not be retained: {error}\n")
    return 2 if report["reasons"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
