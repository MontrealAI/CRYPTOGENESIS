"""Execute the two models' bounded measurements and separate exact comparisons."""

from collections import Counter
from itertools import combinations, groupby


def series(rows, account):
    return [row["balance"][account] for _, row in rows]


def measure_history(rows, account):
    values = series(rows, account)
    if not values:
        raise ValueError("a missing history cannot establish absence of change")
    latest = {}
    changes = []
    returns = []
    height = 0
    for value, group in groupby(values):
        length = sum(1 for _ in group)
        if height:
            changes.append(height)
        if value in latest:
            departure = latest[value] + 1
            returns.append([departure - 1, departure, height])
        latest[value] = height + length - 1
        height += length
    return {"changes": changes, "excess_changes": len(changes) - (values[0] != values[-1]),
            "departures_and_first_returns": returns}


def exact_history(rows, account):
    values = series(rows, account)
    assert [int(key.rsplit("/", 1)[1]) for key, _ in rows] == list(range(len(values)))
    changes = [h for h in range(1, len(values)) if values[h - 1] != values[h]]
    returns = []
    for height in changes:
        earlier = [i for i, value in enumerate(values[:height]) if value == values[height]]
        if earlier:
            returns.append([earlier[-1], earlier[-1] + 1, height])
    return {"changes": changes, "excess_changes": len(changes) - (values[0] != values[-1]),
            "departures_and_first_returns": returns}


def measure_proof(rows):
    profiles = [frozenset(row["axioms"]) for _, row in rows]
    by_axiom = sorted(set().union(*profiles))
    overlap = {}
    for first, second in combinations(by_axiom, 2):
        left = sum(first in item for item in profiles)
        right = sum(second in item for item in profiles)
        union = sum(first in item or second in item for item in profiles)
        overlap[first + "/" + second] = left + right - union
    groups = {}
    erased = "Classical.choice"
    for profile in profiles:
        count = groups.setdefault(profile - {erased}, Counter())
        count[erased in profile] += 1
    return {"recorded_axiom_intersections": overlap,
            "different_profiles_merging_after_choice_erasure": sum(count[False] * count[True] for count in groups.values())}


def exact_proof(rows):
    sets = {}
    for name, row in rows:
        for axiom in row["axioms"]:
            sets.setdefault(axiom, set()).add(name)
    overlap = {first + "/" + second: len(sets[first] & sets[second])
               for first, second in combinations(sorted(sets), 2)}
    pairs = 0
    for (_, first), (_, second) in combinations(rows, 2):
        if set(first["axioms"]) ^ set(second["axioms"]) == {"Classical.choice"}:
            pairs += 1
    return {"recorded_axiom_intersections": overlap, "different_profiles_merging_after_choice_erasure": pairs}


def observe(kind, authenticated, independent):
    if kind == "history":
        if len(authenticated) < 5:
            raise ValueError("expected the complete five-history observation")
        output = {}
        for prefix in authenticated:
            for account in ("alice", "bob"):
                result = measure_history(authenticated[prefix], account)
                if result != exact_history(independent[prefix], account):
                    raise ValueError("history excursion measurement disagrees with exact source")
                # Include certified commitments at every observed change.
                result["certified_change_blocks"] = [
                    authenticated[prefix][height][1]["block"] for height in result["changes"]
                ]
                output[prefix + account] = result
        return output
    observed = measure_proof(authenticated["statement/"])
    if observed != exact_proof(independent["statement/"]):
        raise ValueError("recorded axiom profile measurement disagrees with exact source")
    return observed
