#!/usr/bin/env python3
"""Synthesize a budgeted diagnostic decision tree by exact finite search."""
import argparse
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
from time import process_time


def solve(case):
    started = process_time()
    atoms = {name: index for index, name in enumerate(case["domains"])}
    world_count = 1 << len(atoms)
    universe = (1 << world_count) - 1

    def literal(world, name):
        atom = name.removeprefix("!")
        value = bool(world & (1 << atoms[atom]))
        return not value if name.startswith("!") else value

    def mask(routes):
        return sum(1 << world for world in range(world_count)
                   if any(all(literal(world, name) for name in route)
                          for route in routes))

    positive = universe
    for requirement in case["requirements"]:
        positive &= mask(requirement["routes"])

    installed = tuple(probe["id"] for probe in case["installed"])
    candidates = tuple(probe["id"] for probe in case["available"])
    probes = {probe["id"]: (probe["units"], mask(probe["routes"]))
              for probe in case["installed"] + case["available"]}
    groups = [universe]
    for probe in installed:
        yes = probes[probe][1]
        groups = [part for group in groups
                  for part in (group & yes, group & ~yes) if part]
    ambiguous = 0
    for group in groups:
        if group & positive and group & ~positive:
            ambiguous |= group

    @lru_cache(None)
    def best(worlds, remaining, budget):
        # Objective coordinates: ambiguous worlds resolved, all resolved,
        # negated sum of per-world observation costs.
        size = worlds.bit_count()
        if not worlds & positive or not worlds & ~positive:
            label = "supported" if worlds & positive else "refuted"
            return ((worlds & ambiguous).bit_count(), size, 0), label
        best_score, tree = (0, 0, 0), "needs-evidence"
        for probe in remaining:
            units, observation = probes[probe]
            yes, no = worlds & observation, worlds & ~observation
            if units > budget or not (yes and no):
                continue
            rest = tuple(item for item in remaining if item != probe)
            y, ytree = best(yes, rest, budget - units)
            n, ntree = best(no, rest, budget - units)
            score = (y[0] + n[0], y[1] + n[1], y[2] + n[2] - size * units)
            if score > best_score:
                best_score, tree = score, {"check": probe, "true": ytree, "false": ntree}
        return best_score, tree

    scores = []
    winner = None
    for count in range(min(2, len(candidates)) + 1):
        for subset in combinations(candidates, count):
            score, tree = best(universe, installed + subset, case["budget"])
            scores.append({"probes": subset, "score": score})
            if winner is None or score > winner[0]:
                winner = score, subset, tree

    score, subset, tree = winner
    result = {"case": case["id"], "probes": subset, "tree": tree}
    labels = {"supported": 0, "refuted": 0, "needs-evidence": 0}
    total_units = resolved_ambiguous = worst_cost = 0
    for world in range(world_count):
        bit = 1 << world
        leaf = tree
        cost = 0
        while isinstance(leaf, dict):
            probe = leaf["check"]
            assert probe in installed + subset
            units, observation = probes[probe]
            cost += units
            leaf = leaf["true" if bit & observation else "false"]
        assert cost <= case["budget"]
        if leaf != "needs-evidence":
            assert (leaf == "supported") == bool(bit & positive)
            resolved_ambiguous += bool(bit & ambiguous)
        labels[leaf] += 1
        total_units += cost
        worst_cost = max(worst_cost, cost)
    assert score == (resolved_ambiguous, world_count - labels["needs-evidence"], -total_units)
    audit = {"worlds": world_count, "positive_worlds": positive.bit_count(),
             "installed_ambiguity_worlds": ambiguous.bit_count(),
             "resolved_installed_ambiguity_worlds": resolved_ambiguous,
             "total_resolved": score[1], "evidence_units": total_units,
             "max_path_units": worst_cost, "verdict_counts": labels,
             "probe_sets_compared": len(scores), "subset_scores": scores,
             "distinct_dp_states": best.cache_info().misses, "dp_cache_hits": best.cache_info().hits,
             "solver_process_cpu_seconds": process_time() - started}
    return result, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    (case,) = json.loads(args.input.read_text())["cases"]
    result, audit = solve(case)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, payload in [("result", result), ("audit", audit)]:
        (args.output / (name + ".json")).write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(result))
    print(json.dumps({k: v for k, v in audit.items() if k != "subset_scores"}))


if __name__ == "__main__":
    main()
