"""Compile passive acquisition logic and choose bounded calibration experiments."""

from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import resource
from time import perf_counter_ns


WIDTH = 5
WORLDS = 1 << WIDTH
UNIVERSE = (1 << WORLDS) - 1
FEATURES = tuple(sum(1 << world for world in range(WORLDS) if world & (1 << field))
                 for field in range(WIDTH))


@cache
def monotone_models(width):
    """Join a lower and upper slice where the latter pointwise contains the former."""
    if width == 0:
        return (0, 1)
    lower_dimension = monotone_models(width - 1)
    stride = 1 << (width - 1)
    return tuple(left | (right << stride) for left in lower_dimension for right in lower_dimension
                 if left & right == left)


def conjunction_models():
    return tuple(sum(1 << world for world in range(WORLDS) if world & required == required)
                 for required in range(WORLDS))


def fit(models, examples):
    for row in examples:
        bit = 1 << row["world"]
        models = tuple(rule for rule in models if bool(rule & bit) == row["accept"])
    return models


def bounds(models):
    if not models:
        return 0, 0
    positives, possible = UNIVERSE, 0
    for rule in models:
        positives &= rule
        possible |= rule
    return positives, UNIVERSE ^ possible


def compiler(costs, positives, negatives, budget):
    """Optimize verified coverage, then observation cost, over all input worlds."""
    @cache
    def solve(worlds, remaining):
        count = worlds.bit_count()
        if worlds & positives == worlds:
            return count, 0, {"label": True}
        if worlds & negatives == worlds:
            return count, 0, {"label": False}
        best = 0, 0, {"label": None}
        for field, cost in enumerate(costs):
            on = FEATURES[field] & worlds
            off = worlds ^ on
            if cost > remaining or not on or not off:
                continue
            yes, no = solve(on, remaining - cost), solve(off, remaining - cost)
            score = yes[0] + no[0], yes[1] + no[1] - cost * count
            if score > best[:2]:
                best = *score, {"field": field, "zero": no[2], "one": yes[2]}
        return best

    return solve(UNIVERSE, budget)


def nominated(cell, budget):
    """Adapt the old fixed recipe and development-signature lookup to the new dossier."""
    for fields in cell["nominations"]:
        if sum(cell["costs"][i] for i in fields) > budget:
            continue
        mask = sum(1 << i for i in fields)
        labels = {}
        for row in cell["development"]:
            labels.setdefault(row["world"] & mask, set()).add(row["accept"])

        def branch(index, signature):
            if index == len(fields):
                choices = labels.get(signature, ())
                return {"label": next(iter(choices)) if len(choices) == 1 else None}
            field = fields[index]
            return {"field": field, "zero": branch(index + 1, signature),
                    "one": branch(index + 1, signature | (1 << field))}

        return branch(0, 0)
    return {"label": None}


def split(models, world):
    bit = 1 << world
    return (tuple(model for model in models if not model & bit),
            tuple(model for model in models if model & bit))


def balanced_probe(models, candidates):
    """The conventional greedy active-learning comparator."""
    best, selected = 0, None
    for world in candidates:
        balance = min(map(len, split(models, world)))
        if balance > best:
            best, selected = balance, world
    return selected


def useful_probe(models, candidates, costs, budget, horizon, calibration_cost):
    """Choose an experiment by expected deployable coverage over viable hypotheses."""
    @cache
    def value(positives, negatives):
        return compiler(costs, positives, negatives, budget)[:2]

    @cache
    def search(subset, options, depth):
        coverage, cost = value(*bounds(subset))
        best, selected = (coverage * len(subset), cost * len(subset)), None
        if depth:
            for world in options:
                zero, one = split(subset, world)
                if not zero or not one:
                    continue
                rest = tuple(option for option in options if option != world)
                no, yes = (search(child, rest, depth - 1)[0] for child in (zero, one))
                score = no[0] + yes[0], no[1] + yes[1] - calibration_cost * len(subset)
                if score > best:
                    best, selected = score, world
        return best, selected

    return search(models, candidates, horizon)[1]


def proposal(cell, arm, calibration, budget, steps, calibration_cost, *, final):
    if arm == "G0":
        return {"tree": nominated(cell, budget)} if final else {"probe": None}
    models = conjunction_models() if arm == "specialist" else monotone_models(WIDTH)
    models = fit(models, [*cell["development"], *calibration])
    costs = tuple(cell["costs"])
    if final:
        return {"tree": compiler(costs, *bounds(models), budget)[2]}
    available = tuple(sorted(set(cell["calibration"]) - {row["world"] for row in calibration}))
    probe = None
    if arm in ("specialist", "ordinary-reuse"):
        probe = balanced_probe(models, available)
    elif arm in ("myopic-value", "G2"):
        horizon = min(1, steps) if arm == "myopic-value" else steps
        probe = useful_probe(models, available, costs, budget, horizon, calibration_cost)
    return {"probe": probe}


def main():
    start = perf_counter_ns()
    dossier = json.loads(Path("dossier.json").read_bytes())
    inheritance = dossier["inheritance"]
    if inheritance is not None and inheritance["planner_sha256"] != sha256(Path(__file__).read_bytes()).hexdigest():
        raise ValueError("the successor received a substituted observation compiler")
    arm = dossier["arm"]
    results = {cell["id"]: proposal(cell, arm, dossier["history"][cell["id"]], dossier["budget"],
                                    dossier["steps"], dossier["calibration_cost"], final=dossier["final"])
               for cell in dossier["cells"]}
    observed = resource.getrusage(resource.RUSAGE_SELF)
    print(json.dumps({"results": results, "wall_ns": perf_counter_ns() - start,
                      "cpu_ns": round((observed.ru_utime + observed.ru_stime) * 1e9),
                      "peak_rss_kib": observed.ru_maxrss}, sort_keys=True))


if __name__ == "__main__":
    main()
