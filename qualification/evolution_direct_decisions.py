#!/usr/bin/env python3
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import re


def read_pinned_input(args):
    raw = Path(args.input).read_bytes()
    expected = args.expected_sha256
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        raise ValueError("expected a full SHA-256 hex digest")
    if not hmac.compare_digest(expected.lower(), hashlib.sha256(raw).hexdigest()):
        raise ValueError("input SHA-256 mismatch")
    return json.loads(raw.decode("utf-8"))


def typed_row(row):
    return {key: (type(value), value) for key, value in row.items()}


class HypothesisSpace:
    """A failure mask records which predicates common to all positives a row fails."""

    def __init__(self, task):
        if task["schema"] != "cryptogenesis.evidence-binding-task.v1":
            raise ValueError("unsupported task schema")
        positives = [typed_row(row) for row in task["positive"]]
        columns = []
        self.presence = []
        self.literals = []
        self.pairs = []
        for key in sorted(positives[0]):
            if any(key not in row for row in positives):
                continue
            column = tuple(row[key] for row in positives)
            self.presence.append(key)
            if all(value == column[0] for value in column):
                self.literals.append((key, column[0]))
            for previous_key, previous_column in columns:
                if column == previous_column:
                    self.pairs.append((previous_key, key))
            columns.append((key, column))
        # Supersets impose redundant hitting constraints on every hypothesis.
        masks = sorted({self.mask(row) for row in task["negative"]}, key=int.bit_count)
        self.negative = []
        for mask in masks:
            if all(prior & mask != prior for prior in self.negative):
                self.negative.append(mask)

    def mask(self, row):
        values = typed_row(row)
        bit = 1
        failed = 0
        for key in self.presence:
            if key not in values:
                failed |= bit
            bit <<= 1
        for key, literal in self.literals:
            if values.get(key) != literal:
                failed |= bit
            bit <<= 1
        for left, right in self.pairs:
            if left not in values or values[left] != values.get(right):
                failed |= bit
            bit <<= 1
        return failed

    def decide(self, mask):
        if 0 in self.negative:
            return "undetermined"
        if not mask:
            return "consistent"
        if any(negative & mask == negative for negative in self.negative):
            return "inconsistent"
        return "undetermined"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--expected-sha256", required=True)
    args = parser.parse_args()
    task = read_pinned_input(args)
    space = HypothesisSpace(task)
    decisions = [space.decide(space.mask(row)) for row in task["queries"]]
    print(json.dumps({"decisions": decisions}, separators=(",", ":")))


if __name__ == "__main__":
    main()
