"""Portable evidence journal for a prospectively funded, valueless productive campaign.

Each publication is an atomic compare-and-append against a separately held head.
The journal authenticates file identity and stage order. Native settlement,
operating rights, technical acceptance and complete-cost claims use their
respective verifiers and original records.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import HEX, read_bounded, sha256

STAGES = {
    "freeze": {"opportunity", "mission", "evaluation", "economy"},
    "fund": {"native_history", "funded_head"},
    "build": {"executable", "construction"},
    "review": {"technical_review", "evidence"},
    "reward": {"native_history", "reward"},
    "rights": {"asset", "certified_rights"},
    "operate": {"delivery", "customer_decision"},
    "purchase": {"payment", "authorized_operation"},
    "reconcile": {"accounts", "economy_decision"},
    "reinvest": {"sale_lineage", "successor_contract", "funded_head"},
    "successor": {"successor_executable", "construction", "operation"},
    "compare": {"comparison", "independent_evaluation"},
    "close": {"decisions", "native_history", "terminal_head"},
}
ORDER = tuple(STAGES)
OBSERVATIONS = {"freeze", "fund", "build", "reward", "rights", "purchase", "reinvest", "successor", "close"}
DISPOSITIONS = {"accepted", "observed", "declined", "inconclusive"}
REFUND = {"resolution", "native_history", "terminal_head"}
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}\Z")
DEFAULT_BUDGET = 256 * 1024 * 1024
RECEIPT_LIMIT = 128 * 1024


def directory(path, create=False):
    if create:
        path.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"expected a real directory at {path}")
    return path


def sync_directory(path):
    if os.name == "posix":
        descriptor = os.open(path, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def valid_id(value):
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def stream_object(path, budget, destination=None):
    descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(descriptor, "rb") as source:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > budget:
            raise ValueError("evidence is not a regular file within the local read budget")
        digest = hashlib.sha256()
        count = 0
        while data := source.read(1024 * 1024):
            count += len(data)
            if count > budget:
                raise ValueError("evidence exceeded the local read budget")
            digest.update(data)
            if destination is not None:
                destination.write(data)
        if count != metadata.st_size or count == 0:
            raise ValueError("empty evidence or size changed during read")
        return {"sha256": digest.hexdigest(), "bytes": count}


def store_object(root, source, budget):
    fd, temp_name = tempfile.mkstemp(dir=root, prefix=".staging-")
    temporary = Path(temp_name)
    try:
        with os.fdopen(fd, "wb") as target:
            ref = stream_object(source, budget, target)
            target.flush()
            os.fsync(target.fileno())
        output = root / ref["sha256"]
        try:
            os.link(temporary, output)
        except FileExistsError:
            if stream_object(output, budget) != ref:
                raise ValueError("existing content-addressed evidence differs")
        sync_directory(root)
    finally:
        temporary.unlink(missing_ok=True)
    return ref


def next_stage(last):
    if last is None:
        return "freeze"
    if last["stage"] in {"close", "resolve"}:
        return None
    if last["outcome"] in {"declined", "inconclusive"}:
        return "resolve"
    return ORDER[ORDER.index(last["stage"]) + 1]


def check_transition(row, last, previous):
    if not isinstance(row, dict) or set(row) != {"v", "campaign", "seq", "previous", "stage", "outcome", "evidence"}:
        raise ValueError("unexpected journal event fields")
    if type(row["v"]) is not int or row["v"] != 1 or not valid_id(row["campaign"]):
        raise ValueError("invalid campaign identity or version")
    seq = 0 if last is None else last["seq"] + 1
    if type(row["seq"]) is not int or row["seq"] != seq or row["previous"] != previous:
        raise ValueError("event sequence or predecessor differs")
    if last and last["campaign"] != row["campaign"]:
        raise ValueError("campaign changed between events")
    stage, outcome = row["stage"], row["outcome"]
    if stage != next_stage(last) or not isinstance(stage, str) or outcome not in DISPOSITIONS:
        raise ValueError("stage or disposition is inadmissible")
    wanted = "observed" if stage in OBSERVATIONS or stage == "resolve" else "accepted"
    if outcome != wanted and outcome not in {"declined", "inconclusive"}:
        raise ValueError(f"{stage} requires a recorded {wanted} disposition")
    if stage == "resolve" and outcome != "observed":
        raise ValueError("resolution must record a terminal native disposition")
    evidence = row["evidence"]
    required = REFUND if stage == "resolve" else STAGES[stage]
    if outcome in {"declined", "inconclusive"}:
        required = {"adverse"}
    if not isinstance(evidence, dict) or not required.issubset(evidence):
        raise ValueError(f"{stage} lacks required evidence")
    for key, ref in evidence.items():
        if not valid_id(key) or type(ref) is not dict or set(ref) != {"sha256", "bytes"}:
            raise ValueError("unexpected evidence descriptor")
        if type(ref["bytes"]) is not int or ref["bytes"] <= 0 or type(ref["sha256"]) is not str or not HEX.fullmatch(ref["sha256"]):
            raise ValueError("invalid evidence length or SHA-256")


def history(root, budget=DEFAULT_BUDGET):
    directory(root)
    events, objects = directory(root / "events"), directory(root / "objects")
    rows = []
    previous = None
    seen = set()
    names = sorted(entry.name for entry in events.iterdir() if not entry.name.startswith(".staging-"))
    for idx, name in enumerate(names):
        if name != f"{idx:08d}.json":
            raise ValueError("noncontiguous event files")
        raw = read_bounded(events / name, RECEIPT_LIMIT)
        row = loads(raw)
        if canonical(row) != raw:
            raise ValueError("journal event uses a different encoding")
        check_transition(row, rows[-1] if rows else None, previous)
        for ref in row["evidence"].values():
            token = ref["sha256"], ref["bytes"]
            if token not in seen:
                if stream_object(objects / token[0], budget) != ref:
                    raise ValueError("evidence differs from event commitment")
                seen.add(token)
        rows.append(row)
        previous = sha256(raw)
    return rows, previous


def append(root, campaign, stage, outcome, files, expected, budget=DEFAULT_BUDGET):
    if not valid_id(campaign) or type(budget) is not int or budget <= 0:
        raise ValueError("invalid campaign identifier or read budget")
    if stage == "freeze":
        directory(root, True)
        for name in ("events", "objects"):
            directory(root / name, True)
        sync_directory(root)
        sync_directory(root.parent)
    rows, head = history(root, budget)
    # An acknowledged append may have been interrupted before its receipt reached the caller.
    retry = bool(rows) and rows[-1]["previous"] == expected and rows[-1]["stage"] == stage
    if not retry and expected != head:
        raise ValueError("held checkpoint is stale")
    idx = len(rows) - int(retry)
    evidence = {name: store_object(root / "objects", path, budget) for name, path in files.items()}
    event = {"v": 1, "campaign": campaign, "seq": idx, "previous": expected,
             "stage": stage, "outcome": outcome, "evidence": evidence}
    check_transition(event, rows[idx - 1] if idx else None, expected)
    raw = canonical(event)
    if len(raw) > RECEIPT_LIMIT:
        raise ValueError("stage references exceed the portable event read budget")
    final = root / "events" / f"{idx:08d}.json"
    fd, name = tempfile.mkstemp(dir=final.parent, prefix=".staging-")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temporary, final)
        except FileExistsError:
            if read_bounded(final, RECEIPT_LIMIT) != raw:
                raise ValueError("competing publication or different retry")
        sync_directory(final.parent)
    finally:
        temporary.unlink(missing_ok=True)
    return {"campaign": campaign, "seq": idx, "stage": stage, "head_sha256": sha256(raw)}


def verify(root, expected, budget=DEFAULT_BUDGET):
    if type(expected) is not str or not HEX.fullmatch(expected):
        raise ValueError("verification requires a separately retained terminal digest")
    rows, head = history(root, budget)
    if head != expected:
        raise ValueError("campaign does not match the supplied checkpoint")
    return {"campaign": rows[0]["campaign"], "head_sha256": head, "events": len(rows),
            "stage": rows[-1]["stage"], "disposition": rows[-1]["outcome"],
            "next_stage": next_stage(rows[-1]), "scope": "journal order and original evidence bytes"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for kind in ("append", "verify", "status"):
        cmd = sub.add_parser(kind)
        cmd.add_argument("directory", type=Path)
        cmd.add_argument("--max-object-bytes", type=int, default=DEFAULT_BUDGET)
        if kind == "append":
            cmd.add_argument("--campaign", required=True)
            cmd.add_argument("--stage", required=True, choices=[*ORDER, "resolve"])
            cmd.add_argument("--outcome", required=True, choices=sorted(DISPOSITIONS))
            cmd.add_argument("--previous", required=True, help="held head SHA-256, or 'initial' for the first event")
            cmd.add_argument("--file", nargs=2, action="append", required=True, metavar=("ROLE", "PATH"))
        elif kind == "verify":
            cmd.add_argument("--head", required=True)
    args = parser.parse_args()
    try:
        if args.max_object_bytes <= 0:
            raise ValueError("local resource budget must be positive")
        if args.command == "append":
            files = {key: Path(path) for key, path in args.file}
            if len(files) != len(args.file):
                raise ValueError("duplicate evidence role")
            expected = None if args.previous == "initial" else args.previous
            result = append(args.directory, args.campaign, args.stage, args.outcome, files, expected, args.max_object_bytes)
        elif args.command == "verify":
            result = verify(args.directory, args.head, args.max_object_bytes)
        else:
            rows, head = history(args.directory, args.max_object_bytes)
            result = {"events": len(rows), "head_sha256": head,
                      "next_stage": next_stage(rows[-1] if rows else None)}
    except (KeyError, TypeError, OSError, ValueError) as exc:
        parser.exit(1, f"campaign journal refused: {exc}\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
