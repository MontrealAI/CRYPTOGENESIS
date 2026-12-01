"""Exact query-by-committee baseline for the compact passive audit cases."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from qualification.evolution_binding_control import facts


def select(task, probes):
    common = set.intersection(*(facts(row) for row in task["positive"]))
    if len(common) > 16:
        raise ValueError("this exact committee comparison admits at most sixteen positive atoms")
    negative = [facts(row) for row in task["negative"]]
    probe_facts = [facts(row) for row in probes]
    yes = [0] * len(probes)
    total = 0
    for n in range(len(common) + 1):
        for atoms in combinations(common, n):
            hypothesis = frozenset(atoms)
            if any(hypothesis <= row for row in negative):
                continue
            total += 1
            for idx, row in enumerate(probe_facts):
                yes[idx] += hypothesis <= row
    sizes = [min(count, total-count) for count in yes]
    return sizes.index(max(sizes)) if any(sizes) else None


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--expected-sha256", required=True)
    args = p.parse_args()
    raw = args.input.read_bytes()
    if sha256(raw).hexdigest() != args.expected_sha256:
        p.error("incorrect input pin")
    pool = json.loads(raw)
    print(json.dumps({"probe": select(pool["task"], pool["probes"])}))


if __name__ == "__main__":
    main()
