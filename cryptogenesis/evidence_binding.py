"""Induce and apply passive consistency checks to public experiment receipts."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path

from .research_storage import read_bounded, sha256


SCHEMA = "cryptogenesis.evidence-binding-task.v1"
PROGRAM = "cryptogenesis.evidence-binding-program.v1"
ARMS = ("exact", "compressed", "literals", "presence")
MAX_INPUT = 2 * 1024 * 1024


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate field")
        obj[key] = value
    return obj


def string(value, maximum):
    return type(value) is str and len(value.encode("utf-8")) <= maximum


def validate_row(row):
    if type(row) is not dict or len(row) > 32:
        raise ValueError("expected a flat record with at most 32 fields")
    for key, value in row.items():
        if not key or not string(key, 80):
            raise ValueError("invalid field name")
        if type(value) not in (bool, int) and not string(value, 512):
            raise ValueError("invalid receipt scalar")


def load_task(path, pin):
    data = read_bounded(path, MAX_INPUT)
    if sha256(data) != pin:
        raise ValueError("task differs from the independent input commitment")
    task = json.loads(data.decode("utf-8"), object_pairs_hook=unique)
    validate(task)
    return task


def validate(task):
    if (type(task) is not dict or set(task) != {"schema", "mission", "positive", "negative", "queries"}
            or task["schema"] != SCHEMA or not string(task["mission"], 256) or not task["mission"]):
        raise ValueError("invalid receipt experiment")
    for key in ("positive", "negative", "queries"):
        rows = task[key]
        if type(rows) is not list or len(rows) > 128 or (key == "positive" and not rows):
            raise ValueError("invalid experiment size")
        for row in rows:
            validate_row(row)
    keys = {key for row in task["positive"] + task["negative"] for key in row}
    if not 1 <= len(keys) <= 32:
        raise ValueError("expected 1 to 32 training keys")


def equal(left, right):
    return type(left) is type(right) and left == right


def holds(atom, row):
    op, key, *tail = atom
    if key not in row:
        return False
    if op == "has":
        return True
    if op == "literal":
        return equal(row[key], tail[0])
    return tail[0] in row and equal(row[key], row[tail[0]])


def candidates(positive, arm):
    first = positive[0]
    keys = sorted(first)
    atoms = [("has", key) for key in keys]
    if arm != "presence":
        atoms.extend(("literal", key, first[key]) for key in keys)
    if arm in ("exact", "compressed"):
        atoms.extend(("equal", k, j) for k, j in combinations(keys, 2))
    return [list(atom) for atom in atoms if all(holds(atom, row) for row in positive)]


def failures(atoms, row):
    return tuple(i for i, atom in enumerate(atoms) if not holds(atom, row))


def compile_task(task, arm="exact"):
    """Emit a closed data program. All allowed conjunctions fit this representation."""
    if arm not in ARMS:
        raise ValueError("unrecognized experiment method")
    validate(task)
    atoms = candidates(task["positive"], arm)
    clauses = sorted(set(failures(atoms, row) for row in task["negative"]), key=lambda c: (len(c), c))
    if arm == "compressed":
        kept = []
        for clause in clauses:
            mask = set(clause)
            if not any(prior <= mask for prior in kept):
                kept.append(mask)
        clauses = [tuple(sorted(clause)) for clause in kept]
    return {"schema": PROGRAM, "method": arm, "atoms": atoms,
            "reject_training_negatives": [list(clause) for clause in clauses]}


def decide(program, row):
    # A possible accepting conjunction may choose only atoms satisfied by the query.
    # It must choose at least one failed test from every negative training record.
    failed = set(failures(program["atoms"], row))
    clauses = program["reject_training_negatives"]
    if any(not clause for clause in clauses):
        return "undetermined"
    if not failed:
        return "consistent"
    if any(failed.issuperset(clause) for clause in clauses):
        return "inconsistent"
    return "undetermined"


def evaluate(task, arm):
    program = compile_task(task, arm)
    return {"decisions": [decide(program, row) for row in task["queries"]]}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--arm", choices=ARMS, default="exact")
    args = parser.parse_args(argv)
    try:
        result = evaluate(load_task(args.input, args.expected_sha256), args.arm)
    except (ValueError, OSError, RecursionError) as error:
        parser.exit(1, f"evidence binding: {error}\n")
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
