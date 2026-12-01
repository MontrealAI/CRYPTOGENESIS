"""Compile bounded passive evidence recipes. The evaluator is a separate process."""

from argparse import ArgumentParser
from functools import cache
from heapq import heappop, heappush
from itertools import combinations, product
import json
from pathlib import Path

FIELDS = ("headline", "binding", "replay", "scope", "controls")
METHODS = ("G0", "G1", "G2", "direct-model", "exact", "adaptive")
CAP = 4
LIMIT = 256 * 1024


def decision(rows):
    labels = {row["label"] for row in rows}
    return labels.pop() if len(labels) == 1 else None


def fit(rows, fields):
    return {"".join(map(str, bits)): decision(
        [row for row in rows if tuple(row["facts"][name] for name in fields) == bits])
        for bits in product((0, 1), repeat=len(fields))}


def contrast(rows, fields, table):
    opposite = any(left["label"] != right["label"]
                   and left["facts"]["headline"] == right["facts"]["headline"]
                   for left, right in combinations(rows, 2))
    return opposite and all(
        table["".join(str(row["facts"][name]) for name in fields)] is row["label"] for row in rows)


def checked_recipes(recipes):
    if type(recipes) is not list or len(recipes) != 3:
        raise ValueError("provide three observation nominations")
    for row in recipes:
        if (type(row) is not list or not 1 <= len(row) <= CAP or any(type(x) is not str for x in row)
                or len(set(row)) != len(row) or any(x not in FIELDS for x in row)):
            raise ValueError("unsupported nomination")
    return [tuple(row) for row in recipes]


def _complete(operations, facts):
    return [op for op in operations if op["phase"] == "selection"
            and set(op["needs"]) <= facts and op["output"] not in facts]


def route(task, wanted, *, start=None, budget=CAP):
    """Find minimum cost closure with alternative producers and shared inputs."""
    target = set(wanted)
    available = frozenset(task["available"] if start is None else start)
    queue = [(0, (), available)]
    best = {}
    while queue:
        units, steps, facts = heappop(queue)
        if units > budget or facts in best:
            continue
        best[facts] = units
        if target <= facts:
            return units, steps, facts
        for op in _complete(task["operations"], facts):
            heappush(queue, (units + op["units"], steps + (op["id"],), facts | {op["output"]}))
    return None


def ordered_attempts(task, fields, budget):
    """Replay G0/G1 acquisition in declared order with a charged failed attempt."""
    facts = set(task["available"])
    steps = []
    total = 0
    for name in fields:
        if name in facts:
            continue
        for op in task["operations"]:
            if op["output"] != name:
                continue
            if op["phase"] == "selection" and not set(op["needs"]) <= facts:
                # The earlier procedure can prepare a directly available input
                # when it reaches a producer. It picks producers in order.
                prerequisites = set(op["needs"]) - facts
                for setup in _complete(task["operations"], facts):
                    if setup["output"] in prerequisites and total + setup["units"] <= budget:
                        total += setup["units"]
                        steps.append(setup["id"])
                        facts.add(setup["output"])
            ready = op["phase"] == "selection" and set(op["needs"]) <= facts
            units = op["units"] if ready else task["failed_attempt_units"]
            if total + units > budget:
                break
            total += units
            steps.append(op["id"])
            if ready:
                facts.add(name)
                break
        if name not in facts:
            return total, steps, False
    return total, steps, True


def exact_routes(task):
    """Independent exhaustive set baseline for complete reachable closures."""
    operations = [op for op in task["operations"] if op["phase"] == "selection"]
    routes = {}
    for count in range(1, min(len(operations), CAP) + 1):
        for subset in combinations(operations, count):
            units = sum(op["units"] for op in subset)
            if units > CAP:
                continue
            available = set(task["available"])
            pending = list(subset)
            steps = []
            while pending:
                ready = next((op for op in pending if set(op["needs"]) <= available
                              and op["output"] not in available), None)
                if ready is None:
                    break
                pending.remove(ready)
                steps.append(ready["id"])
                available.add(ready["output"])
            if pending:
                continue
            observable = frozenset(available.intersection(FIELDS))
            candidate = (units, tuple(steps))
            if observable and (observable not in routes or candidate < routes[observable]):
                routes[observable] = candidate
    return routes


def adaptive(task, data=None, allowed=FIELDS):
    """Construct a contingent acquisition policy over development worlds."""
    data = task["development"] if data is None else data
    initial = frozenset(task["available"])

    @cache
    def solve(rows, remaining, available):
        partition = [data[i] for i in rows]
        label = decision(partition)
        if label is not None or not rows:
            return len(rows), 0, {"label": label}
        winner = (0, 0, {"label": None})
        for field in allowed:
            if field in available:
                continue
            split = tuple(tuple(i for i in rows if data[i]["facts"][field] == bit) for bit in (0, 1))
            if not all(split):
                continue
            path = route(task, (field,), start=available, budget=remaining)
            if path is None:
                continue
            units, steps, acquired = path
            branches = [solve(group, remaining - units, acquired) for group in split]
            resolved = sum(branch[0] for branch in branches)
            cost = units * len(rows) + sum(branch[1] for branch in branches)
            if (resolved, -cost) > (winner[0], -winner[1]):
                winner = resolved, cost, {"query": field, "steps": list(steps),
                                          "false": branches[0][2], "true": branches[1][2]}
        return winner

    return {"tree": solve(tuple(range(len(data))), CAP, initial)[2], "attempts": []}


def fixed(task, data, allowed=FIELDS):
    paths = exact_routes(task)
    best = (0, 0)
    result = {"tree": {"label": None}, "attempts": []}
    for fields, (units, steps) in sorted(paths.items(), key=lambda item: (item[1], tuple(sorted(item[0])))):
        if not fields <= set(allowed):
            continue
        names = sorted(fields)
        table = fit(data, names)
        resolved = sum(table["".join(str(row["facts"][name]) for name in names)] is not None for row in data)
        if (resolved, -units) > best:
            best = (resolved, -units)
            result = {"fields": names, "table": table, "steps": list(steps), "attempts": []}
    return result


def completions(rows, assumption):
    """Propagate only conclusions shared by every compatible evidence world."""
    universe = tuple(product((0, 1), repeat=len(FIELDS)))
    training = [(tuple(row["facts"][name] for name in FIELDS), row["label"]) for row in rows]
    if assumption == "conjunction":
        rules = [tuple(i for i, needed in enumerate(mask) if needed) for mask in universe]
        rules = [rule for rule in rules if all(all(world[i] for i in rule) == label for world, label in training)]
        possible = [{all(world[i] for i in rule) for rule in rules} for world in universe]
    else:
        def below(smaller, larger):
            return all(x <= y for x, y in zip(smaller, larger, strict=True))

        positive = [world for world, label in training if label]
        negative = [world for world, label in training if not label]
        if any(below(yes, no) for yes, no in product(positive, negative)):
            return [{"facts": dict(zip(FIELDS, world)), "label": None} for world in universe]
        possible = []
        for world in universe:
            if any(below(known, world) for known in positive):
                possible.append({True})
            elif any(below(world, known) for known in negative):
                possible.append({False})
            else:
                possible.append({False, True})
    return [{"facts": dict(zip(FIELDS, world)), "label": labels.pop() if len(labels) == 1 else None}
            for world, labels in zip(universe, possible, strict=True)]


def compile_policy(task):
    policy = task["policy"]
    choices = {"assumption": ("conjunction", "monotone"), "search": ("nominated", "exhaustive"),
               "acquisition": ("fixed", "contingent")}
    if (type(policy) is not dict or set(policy) != set(choices)
            or any(policy[name] not in values for name, values in choices.items())):
        raise ValueError("unsupported passive inventor policy")
    recipes = checked_recipes(task["recipes"])
    nominated = set().union(*recipes)
    allowed = tuple(name for name in FIELDS if policy["search"] == "exhaustive" or name in nominated)
    data = completions(task["development"], policy["assumption"])
    if policy["acquisition"] == "contingent":
        return adaptive(task, data, allowed)
    return fixed(task, data, allowed)


def compile_method(task, method):
    rows = task["development"]
    recipes = checked_recipes(task["recipes"])
    if method == "adaptive":
        return adaptive(task)
    if method == "exact":
        return fixed(task, rows)
    if method == "policy":
        return compile_policy(task)

    attempts = []
    remaining = CAP
    for fields in recipes:
        table = fit(rows, fields)
        if method != "G0" and not contrast(rows, fields, table):
            attempts.append({"fields": list(fields), "disposition": "insufficient-development-evidence", "units": 0})
            continue
        if method in ("G0", "G1"):
            units, steps, ready = ordered_attempts(task, fields, remaining)
            if ready:
                return {"fields": list(fields), "table": table, "steps": steps, "attempts": attempts}
            attempts.append({"fields": list(fields), "disposition": "producer-exhausted", "units": units,
                             "steps": steps})
            remaining -= units
            if not remaining:
                break
            continue
        path = route(task, fields)
        if path is None:
            attempts.append({"fields": list(fields), "disposition": "no-selection-time-producer", "units": 0})
            continue
        units, steps, _facts = path
        attempts.append({"fields": list(fields), "disposition": "reachable", "units": units, "steps": list(steps)})

    reachable = [row for row in attempts if row["disposition"] == "reachable"]
    if reachable:
        chosen = min(reachable, key=lambda row: row["units"])
        names = chosen["fields"]
        return {"fields": names, "table": fit(rows, names), "steps": chosen["steps"], "attempts": attempts}
    return {"tree": {"label": None}, "attempts": attempts}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=(*METHODS, "policy"))
    parser.add_argument("dossier", type=Path)
    args = parser.parse_args()
    with args.dossier.open("rb") as file:
        raw = file.read(LIMIT + 1)
    if len(raw) > LIMIT:
        parser.error("dossier exceeds the passive input limit")
    payload = json.loads(raw)
    print(json.dumps([compile_method(task, args.method) for task in payload], separators=(",", ":"), sort_keys=True))


if __name__ == "__main__":
    main()
