#!/usr/bin/env python3
import argparse
from collections import Counter
from functools import lru_cache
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



def feasible_probe_patterns(candidates, negatives):
    """Uniform support over distinct realizable joint probe labelings."""
    size = 1 << len(candidates)
    unions = [0] * size
    positive_worlds = [0] * len(candidates)
    worlds = 0
    for pattern in range(size):
        if pattern:
            last = pattern & -pattern
            unions[pattern] = unions[pattern ^ last] | candidates[last.bit_length() - 1]
        omitted = unions[pattern]
        if any(mask & ~omitted == 0 for mask in negatives):
            continue
        if any(not (pattern & (1 << index)) and mask & ~omitted == 0
               for index, mask in enumerate(candidates)):
            continue
        world = 1 << pattern
        worlds |= world
        for index in range(len(candidates)):
            if pattern & (1 << index):
                positive_worlds[index] |= world
    return worlds, positive_worlds


def surrogate_weights(space, task, probes):
    # Most weight follows the available unlabeled records. One-field variations
    # provide partial credit for generalization beyond those exact failure masks.
    weights = Counter()
    positives = sorted(task["positive"], key=lambda row: json.dumps(row, sort_keys=True))
    anchors = [(row, typed_row(row)) for row in positives]
    for row in probes:
        original = space.mask(row)
        if space.decide(original) != "undetermined":
            continue
        weights[original] += 2.0
        typed = typed_row(row)
        anchor, anchor_values = min(
            anchors,
            key=lambda item: sum(typed.get(k) != item[1].get(k) for k in space.presence),
        )
        neighbors = set()
        for key in space.presence:
            if typed.get(key) == anchor_values[key]:
                continue
            closer, farther = row.copy(), anchor.copy()
            closer[key] = anchor[key]
            if key in row:
                farther[key] = row[key]
            else:
                del farther[key]
            neighbors.update((space.mask(closer), space.mask(farther)))
        neighbors.discard(original)
        neighbors = {mask for mask in neighbors if space.decide(mask) == "undetermined"}
        for neighbor in sorted(neighbors):
            weights[neighbor] += 1.0 / len(neighbors)
    return weights


def choose(task, probes, budget):
    space = HypothesisSpace(task)
    if 0 in space.negative:
        return None
    first = {}
    for index, row in enumerate(probes):
        mask = space.mask(row)
        if space.decide(mask) == "undetermined":
            first.setdefault(mask, index)
    candidates = list(first)
    if not candidates:
        return None
    if len(candidates) == 1:
        return first[candidates[0]]
    worlds, positive_worlds = feasible_probe_patterns(candidates, space.negative)
    weights = surrogate_weights(space, task, probes)
    targets = list(weights)

    @lru_cache(maxsize=None)
    def implied_negative(required):
        return sum(1 << i for i, target in enumerate(targets) if required & ~target == 0)

    @lru_cache(maxsize=None)
    def prior_decisions(omitted):
        certain = sum(1 << i for i, target in enumerate(targets) if target & ~omitted == 0)
        for mask in space.negative:
            certain |= implied_negative(mask & ~omitted)
        return certain

    @lru_cache(maxsize=None)
    def weight(certain):
        return sum(weights[target] for i, target in enumerate(targets) if certain & (1 << i))

    def utility(omitted, added_negatives):
        certain = prior_decisions(omitted)
        for mask in added_negatives:
            certain |= implied_negative(mask & ~omitted)
        return weight(certain)

    def best(live_worlds, omitted, negatives, depth):
        count = live_worlds.bit_count()
        best_rank = None
        best_index = None
        for index, candidate in enumerate(candidates):
            positive = live_worlds & positive_worlds[index]
            negative = live_worlds ^ positive
            if not positive or not negative:
                continue
            immediate = 0.0
            terminal = 0.0
            for branch, extra_omitted, extra_negatives in (
                (positive, omitted | candidate, negatives),
                (negative, omitted, negatives + (candidate,)),
            ):
                probability = branch.bit_count() / count
                current = utility(extra_omitted, extra_negatives)
                immediate += probability * current
                if depth > 1:
                    _, continuation = best(branch, extra_omitted, extra_negatives, depth - 1)
                    current = max(current, continuation)
                terminal += probability * current
            balance = min(positive.bit_count(), negative.bit_count())
            rank = (round(terminal, 10), round(immediate, 10), balance)
            if best_rank is None or rank > best_rank:
                best_index, best_rank = index, rank
        if best_index is None:
            return None, utility(omitted, negatives)
        return best_index, best_rank[0]

    index, _ = best(worlds, 0, (), budget)
    return first[candidates[index]] if index is not None else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--budget", type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    request = read_pinned_input(args)
    print(json.dumps({"probe": choose(request["task"], request["probes"], args.budget)},
                     separators=(",", ":")))


if __name__ == "__main__":
    main()
