"""Quarantine and independently review typed, non-executable research artifacts."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
import sqlite3
import stat
from pathlib import Path

from . import codec, continuity_program as program, continuity_research as continuity
from .research_storage import HEX, read_bounded, sha256
from .source_monitor import private_state


CANDIDATE = "cryptogenesis.research-candidate.v1"
POLICY = "cryptogenesis.research-candidate-policy.v1"
REVIEW = "cryptogenesis.research-candidate-review.v1"
KIND = "continuity-judgment"
PROFILE = "pinned-finite-continuity-fixture"
PROGRAM_KIND = "continuity-program"
PROGRAM_PROFILE = "pinned-finite-continuity-program"
SCOPES = {KIND: PROFILE, PROGRAM_KIND: PROGRAM_PROFILE}
NO_AUTHORITY = {"approval_authority": False, "production_authority": False}
FILE_LIMIT = 512 * 1024
DATABASE_SCHEMA = 1
STAGE = "cryptogenesis.research-candidate-stage.v1"


def _require_digest(value):
    if type(value) is not str or HEX.fullmatch(value) is None:
        raise ValueError("provide an independently retained lower-case SHA-256 digest")
    return value


def _fields(value, expected, label):
    if type(value) is not dict or value.keys() != set(expected):
        raise ValueError(f"invalid {label} fields")


def _verify_state(state):
    if not state.is_dir():
        raise ValueError("the research state is missing")
    return private_state(state)


def _database(root, *, create=False, immutable=False):
    path = root / "research-quarantine.sqlite"
    for name in (path, *(Path(f"{path}{suffix}") for suffix in ("-journal", "-wal", "-shm"))):
        # SQLite may unlink a rollback journal as soon as the other writer commits.
        try:
            entry = name.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(entry.st_mode):
            raise ValueError("candidate journal needs a regular local file")
        if entry.st_uid != os.getuid():
            raise ValueError("candidate journal files must be owned by the observer")
    if create:
        # The mode is private before SQLite opens the file, including the
        # interval before the first transaction.
        descriptor = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
        os.close(descriptor)
    mode = "ro" if immutable else "rw"
    db = sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        # SQLite's transactional commit is part of the file format, not
        # candidate-provided data. DELETE mode also permits read-only audits.
        if immutable:
            db.execute("PRAGMA query_only=ON")
        else:
            db.execute("PRAGMA synchronous=EXTRA")
            if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
                raise ValueError("candidate journal does not support rollback recovery")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and create:
            with db:
                db.execute("CREATE TABLE IF NOT EXISTS records "
                           "(receipt TEXT PRIMARY KEY, role TEXT NOT NULL, data BLOB NOT NULL)")
                db.execute(f"PRAGMA user_version={DATABASE_SCHEMA}")
        elif version != DATABASE_SCHEMA:
            raise ValueError("unrecognized candidate journal version")
    except Exception:
        db.close()
        raise
    return db


def _record(role, value):
    data = codec.canonical(value)
    if len(data) > FILE_LIMIT:
        raise ValueError("candidate journal record exceeds its byte limit")
    return (role, sha256(data), data)


def _append(db, row):
    db.execute("INSERT INTO records(role, receipt, data) VALUES(?, ?, ?) ON CONFLICT(receipt) DO NOTHING", row)
    actual = db.execute("SELECT role, data FROM records WHERE receipt=?", (row[1],)).fetchone()
    if actual != (row[0], row[2]):
        raise ValueError("existing candidate journal record differs")


def _read(db, role, expected):
    found = db.execute("SELECT role, length(data) FROM records WHERE receipt=?",
                       (_require_digest(expected),)).fetchone()
    if found is None or found[0] != role or type(found[1]) is not int or not 1 <= found[1] <= FILE_LIMIT:
        raise ValueError("candidate journal has no matching bounded record")
    data, = db.execute("SELECT data FROM records WHERE receipt=?", (expected,)).fetchone()
    if type(data) is not bytes or sha256(data) != expected:
        raise ValueError("candidate journal payload differs from its receipt")
    return codec.loads(data)


def verifier_identity():
    sources = (Path(__file__), Path(codec.__file__), Path(continuity.__file__), Path(program.__file__))
    return {source.name: sha256(read_bounded(source, FILE_LIMIT)) for source in sources}


def reviewed_generator_digest():
    code = read_bounded(Path(program.__file__), FILE_LIMIT)
    return sha256(codec.canonical({"program_sha256": sha256(code), "method": program.descriptor("adaptive", 2)}))


@dataclass(frozen=True)
class PinnedPolicy:
    digest: str
    kind: str
    task: continuity.Task
    facts: dict[str, bool]
    qualification_limits: dict[str, int]
    approved_generators: frozenset[str]
    expected_verifier: dict[str, str]

    @classmethod
    def read(cls, state, path, expected_sha256):
        _require_digest(expected_sha256)
        if Path(path).resolve().is_relative_to(Path(state).resolve()):
            raise ValueError("the pinned review policy belongs outside the writable research state")
        data = read_bounded(path, FILE_LIMIT)
        if sha256(data) != expected_sha256:
            raise ValueError("review policy differs from the independent SHA-256 pin")
        policy = codec.loads(data)
        _fields(policy, ("schema", "kind", "scope", "task", "facts", "approved_generators",
                         "verifier_sources", "qualification_limits"), "research review policy")
        kind = policy["kind"]
        if (policy["schema"] != POLICY or type(kind) is not str or kind not in SCOPES
                or policy["scope"] != SCOPES[kind]):
            raise ValueError("unknown defensive review policy")
        task = continuity.Task.read(policy["task"])
        facts = policy["facts"]
        limits = policy["qualification_limits"]
        if kind == PROGRAM_KIND:
            _fields(facts, (), "program fixture facts")
            _fields(limits, ("minimum_resolved", "maximum_evidence_units"), "program qualification limits")
            assignments = 1 << len(task.checks)
            if (type(limits["minimum_resolved"]) is not int or not 1 <= limits["minimum_resolved"] <= assignments
                    or type(limits["maximum_evidence_units"]) is not int
                    or not 0 <= limits["maximum_evidence_units"] <= task.budget * assignments):
                raise ValueError("program qualification limits do not fit the task")
        else:
            if (type(facts) is not dict or facts.keys() != dict(task.checks).keys()
                    or any(type(value) is not bool for value in facts.values())):
                raise ValueError("judgment policy needs a Boolean fixture for every declared check")
            _fields(limits, (), "judgment qualification limits")
        generators = policy["approved_generators"]
        if type(generators) is not list or not 1 <= len(generators) <= 16:
            raise ValueError("review policy must pin its approved generator identities")
        identities = frozenset(map(_require_digest, generators))
        if len(identities) != len(generators):
            raise ValueError("review policy repeats a generator identity")
        verifier = verifier_identity()
        if policy["verifier_sources"] != verifier:
            raise ValueError("loaded verifier sources differ from the frozen policy")
        return cls(expected_sha256, kind, task, facts.copy(), limits.copy(), identities, verifier)


def _parse_candidate(candidate):
    _fields(candidate, ("schema", "kind", "policy_sha256", "generator_sha256", "payload"), "research candidate")
    kind = candidate["kind"]
    if candidate["schema"] != CANDIDATE or type(kind) is not str or kind not in SCOPES:
        raise ValueError("unknown or executable research candidate kind")
    _require_digest(candidate["policy_sha256"])
    _require_digest(candidate["generator_sha256"])
    payload = candidate["payload"]
    if kind == PROGRAM_KIND:
        _parse_program(payload)
    else:
        _parse_judgment(payload)
    return candidate


def _parse_judgment(judgment):
    _fields(judgment, ("schema", "task_sha256", "observations", "units", "verdict"), "continuity judgment")
    observations = judgment["observations"]
    if (judgment["schema"] != continuity.CERTIFICATE_SCHEMA
            or type(judgment["units"]) is not int or not 0 <= judgment["units"] <= 64
            or judgment["verdict"] not in ("supported", "refuted", "needs-evidence")
            or type(observations) is not dict or len(observations) > 10
            or any(type(name) is not str or not continuity.NAME.fullmatch(name) or type(value) is not bool
                   for name, value in observations.items())):
        raise ValueError("invalid continuity judgment data")
    _require_digest(judgment["task_sha256"])


def _parse_program(payload):
    _fields(payload, ("schema", "task_sha256", "root", "nodes"), "continuity program")
    _require_digest(payload["task_sha256"])
    root, nodes = payload["root"], payload["nodes"]
    if (payload["schema"] != program.PROGRAM_SCHEMA or type(nodes) is not list or not 1 <= len(nodes) <= 2047
            or type(root) is not int or root != len(nodes) - 1):
        raise ValueError("invalid continuity program size or root")
    for index, node in enumerate(nodes):
        if type(node) is not dict:
            raise ValueError("invalid continuity program node")
        if node.keys() == {"verdict"}:
            if type(node["verdict"]) is not str or node["verdict"] not in program.VERDICTS:
                raise ValueError("invalid continuity program conclusion")
        elif (node.keys() != {"check", "false", "true"} or type(node["check"]) is not str
              or not continuity.NAME.fullmatch(node["check"])
              or any(type(node[edge]) is not int or not 0 <= node[edge] < index for edge in ("false", "true"))):
            raise ValueError("invalid or executable continuity program operation")


def continuity_candidate(payload, *, generator_sha256, policy_sha256, kind=KIND):
    """Package data from a reviewed constructor without granting authority."""
    return _parse_candidate({
        "schema": CANDIDATE, "kind": kind, "policy_sha256": policy_sha256,
        "generator_sha256": generator_sha256, "payload": payload,
    })


def construct_candidate(state, task_file, task_sha256, policy_sha256, *, parent_cycle=None):
    """Build one typed candidate from a pinned public task using the fixed constructor."""
    _require_digest(task_sha256)
    _require_digest(policy_sha256)
    source = read_bounded(task_file, FILE_LIMIT)
    if sha256(source) != task_sha256:
        raise ValueError("construction task differs from its authorized SHA-256 pin")
    task = continuity.Task.read(codec.loads(source))
    payload, explored = program.compile_program(task, program.descriptor("adaptive", 2))
    candidate = continuity_candidate(payload, generator_sha256=reviewed_generator_digest(),
                                     policy_sha256=policy_sha256, kind=PROGRAM_KIND)
    staged = stage_candidate(state, candidate, parent_cycle=parent_cycle)
    return {**staged, "construction_task_sha256": task_sha256, "task_sha256": task.sha256,
            "explored_states": explored, "program_nodes": len(payload["nodes"])}


def stage_candidate(state, candidate, *, parent_cycle=None):
    candidate = _parse_candidate(candidate)
    if parent_cycle is not None:
        _require_digest(parent_cycle)
    root = private_state(Path(state))
    candidate_record = _record("candidate", candidate)
    stage = {"schema": STAGE, "candidate_receipt": candidate_record[1], "parent_cycle": parent_cycle, **NO_AUTHORITY}
    stage_record = _record("stage", stage)
    db = _database(root, create=True)
    try:
        with db:
            _append(db, candidate_record)
            _append(db, stage_record)
    finally:
        db.close()
    return {"state": "quarantined", "stage_receipt": stage_record[1], **stage}


def _verdict(db, stage_receipt, policy):
    stage = _read(db, "stage", stage_receipt)
    _fields(stage, ("schema", "candidate_receipt", "parent_cycle", *NO_AUTHORITY), "quarantine stage")
    if stage["schema"] != STAGE or any(stage[key] is not flag for key, flag in NO_AUTHORITY.items()):
        raise ValueError("a quarantine stage cannot carry authority")
    if stage["parent_cycle"] is not None:
        _require_digest(stage["parent_cycle"])
    candidate = _parse_candidate(_read(db, "candidate", stage["candidate_receipt"]))
    kind = candidate["kind"]
    if candidate["policy_sha256"] != policy.digest or kind != policy.kind:
        raise ValueError("candidate belongs to a different pinned policy")
    payload = candidate["payload"]
    accepted = False
    result = None
    if candidate["generator_sha256"] not in policy.approved_generators:
        reason = "generator-identity-not-admitted"
    elif payload["task_sha256"] != policy.task.sha256:
        reason = "task-differs-from-policy"
    else:
        try:
            result, accepted = _evaluate(policy, payload)
        except ValueError:
            reason = "candidate-fails-independent-checks"
        else:
            reason = "independent-checks-agree" if accepted else "program-misses-pinned-qualification-limits"
    return {
        "schema": REVIEW, "kind": kind, "scope": SCOPES[kind],
        "stage_receipt": stage_receipt, "candidate_receipt": stage["candidate_receipt"],
        "parent_cycle": stage["parent_cycle"], "policy_sha256": policy.digest,
        "generator_sha256": candidate["generator_sha256"], "generator_origin_authenticated": False,
        "task_sha256": policy.task.sha256,
        "verifier_sources": policy.expected_verifier,
        "decision": "eligible-for-research-review" if accepted else "retained-in-quarantine",
        "reason": reason, "result": result, **NO_AUTHORITY,
    }


def _evaluate(policy, payload):
    if policy.kind == KIND:
        return {"conclusion": continuity.verify_judgment(policy.task, payload, policy.facts.__getitem__)}, True
    metrics = program.validate_program(policy.task, payload)
    limits = policy.qualification_limits
    passed = (metrics["resolved"] >= limits["minimum_resolved"]
              and metrics["evidence_units"] <= limits["maximum_evidence_units"])
    return {"metrics": metrics, "qualification_limits": limits}, passed


def review_candidate(state, stage_receipt, policy_file, expected_policy_sha256):
    root = _verify_state(Path(state))
    policy = PinnedPolicy.read(root, policy_file, expected_policy_sha256)
    db = _database(root)
    try:
        with db:
            evidence = _verdict(db, stage_receipt, policy)
            record = _record("review", evidence)
            _append(db, record)
        return {**evidence, "review_receipt": record[1]}
    finally:
        db.close()


def _inspect_review(state, stage_receipt, review_receipt, policy_file, expected_policy_sha256, *, export):
    root = _verify_state(Path(state))
    policy = PinnedPolicy.read(root, policy_file, expected_policy_sha256)
    db = _database(root, immutable=True)
    try:
        evidence = _read(db, "review", review_receipt)
        if evidence != _verdict(db, stage_receipt, policy):
            raise ValueError("retained candidate review differs from the independently computed verdict")
        review = {**evidence, "review_receipt": review_receipt}
        if not export:
            return review
        if evidence["decision"] != "eligible-for-research-review":
            raise ValueError("candidate remains in quarantine")
        return {"candidate": _read(db, "candidate", evidence["candidate_receipt"]), "review": review}
    finally:
        db.close()


def verify_review(state, stage_receipt, review_receipt, policy_file, expected_policy_sha256):
    return _inspect_review(state, stage_receipt, review_receipt, policy_file, expected_policy_sha256, export=False)


def export_candidate(state, stage_receipt, review_receipt, policy_file, expected_policy_sha256):
    """Retrieve qualified research data together with its rechecked advisory receipt."""
    return _inspect_review(state, stage_receipt, review_receipt, policy_file, expected_policy_sha256, export=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    commands = parser.add_subparsers(dest="action", required=True)
    stage = commands.add_parser("stage", help="quarantine a typed JSON candidate")
    stage.add_argument("candidate", type=Path)
    stage.add_argument("--parent-cycle", help="retain the public cycle digest for provenance")
    for action in ("review", "verify", "export"):
        command = commands.add_parser(action)
        command.add_argument("stage_receipt")
        if action in ("verify", "export"):
            command.add_argument("review_receipt")
        command.add_argument("--policy", required=True, type=Path)
        command.add_argument("--policy-sha256", required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == "stage":
            result = stage_candidate(args.state, codec.loads(read_bounded(args.candidate, FILE_LIMIT)),
                                     parent_cycle=args.parent_cycle)
        elif args.action == "review":
            result = review_candidate(args.state, args.stage_receipt, args.policy, args.policy_sha256)
        elif args.action == "verify":
            result = verify_review(args.state, args.stage_receipt, args.review_receipt,
                                   args.policy, args.policy_sha256)
        else:
            result = export_candidate(args.state, args.stage_receipt, args.review_receipt,
                                      args.policy, args.policy_sha256)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"research quarantine: {error}\n")
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
