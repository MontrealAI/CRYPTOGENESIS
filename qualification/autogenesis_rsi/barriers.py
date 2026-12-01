"""Diagnose which missing evidence prevents a scoped disposition."""

from argparse import ArgumentParser
from collections import Counter
from itertools import combinations, product
import json
from pathlib import Path

from .fixtures import FIELDS, digest, serialize
from .followup_fixtures import prepare
from .review import CAP, interpret


def reachable_observations(task):
    """Enumerate every affordable selection-time subset independently of the planner."""
    operations = [row for row in task["operations"] if row["phase"] == "selection"]
    possible = set()
    for count in range(CAP + 1):
        for plan in combinations(operations, count):
            if sum(row["units"] for row in plan) > CAP:
                continue
            available = set(task["available"])
            todo = list(plan)
            while todo:
                ready = [op for op in todo if all(fact in available for fact in op["needs"])]
                if not ready:
                    break
                for op in ready:
                    available.add(op["output"])
                    todo.remove(op)
            if not todo:
                possible.add(tuple(sorted(set(FIELDS).intersection(available))))
    return sorted(possible, key=lambda keys: (len(keys), keys))


def extreme_truths(task):
    """Minimal and maximal monotone predicates permitted by training evidence."""
    def active(record):
        return {field for field in FIELDS if record["facts"][field]}

    positives = [active(row) for row in task["development"] if row["label"]]
    negatives = [active(row) for row in task["development"] if not row["label"]]
    if any(yes <= no for yes, no in product(positives, negatives)):
        raise ValueError("development observations contradict monotonicity")
    values = []
    for bits in product((0, 1), repeat=len(FIELDS)):
        facts = dict(zip(FIELDS, bits))
        selected = active({"facts": facts})
        lower = any(positive <= selected for positive in positives)
        upper = not any(selected <= negative for negative in negatives)
        values.append((facts, lower, upper))
    return values


def _possibilities(worlds, observed, keys):
    return [(facts, lower, upper) for facts, lower, upper in worlds
            if all(facts[name] == observed[name] for name in keys)]


def diagnose(programs):
    dossiers, seal = prepare()
    if type(programs) is not list or len(programs) != len(dossiers):
        raise ValueError("expected one frozen successor per transfer cell")
    reasons = Counter()
    witnesses = {}
    checked = 0
    for program, (task, withheld) in zip(programs, dossiers, strict=True):
        reachable = reachable_observations(task)
        worlds = extreme_truths(task)
        for row in withheld:
            verdict, _, _ = interpret(task, program, row["facts"])
            if verdict is not None:
                if verdict is not row["label"]:
                    raise ValueError("the successor made an incorrect definite disposition")
                continue
            checked += 1
            full, = _possibilities(worlds, row["facts"], FIELDS)
            example = {"family": task["family"], "cohort": task["cohort"], "profile": task["profile"],
                       "heldout_receipt": row["receipt"], "actual_observations": row["facts"]}
            if full[1] != full[2]:
                cause = "training-does-not-identify-verdict-even-with-all-five-observations"
                example["two_development_compatible_verdicts"] = [full[1], full[2]]
            else:
                alternatives = []
                for observation in reachable:
                    possible = _possibilities(worlds, row["facts"], observation)
                    labels = {label for _, lower, upper in possible for label in (lower, upper)}
                    if len(labels) == 1:
                        alternatives.append({"observations": observation, "verdict": labels.pop()})
                if not alternatives:
                    cause = "no-affordable-available-observation-set-settles-verdict"
                    example["affordable_observation_sets_exhausted"] = len(reachable)
                    all_reachable = set().union(*reachable)
                    compatible = _possibilities(worlds, row["facts"], all_reachable)
                    other = next((facts for facts, lower, upper in compatible
                                  if lower != full[1] or upper != full[1]), None)
                    if other is not None:
                        example["compatible_counterexample_world"] = other
                else:
                    cause = "available-certificate-exists-on-a-different-acquisition-branch"
                    example["smallest_settling_certificate"] = alternatives[0]
            reasons[cause] += 1
            witnesses.setdefault(cause, example)
    return {"schema": "cryptogenesis.autogenesis-rsi-barriers.v1", "cases": checked,
            "partition": dict(reasons), "examples": witnesses, "fixture_sha256": seal["fixtures_sha256"],
            "programs_sha256": digest(serialize(programs)), "production_authority": False}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    with args.replay.open("rb") as stream:
        raw = stream.read(2 * 1024 * 1024 + 1)
    if len(raw) > 2 * 1024 * 1024:
        parser.error("replay exceeds the passive review envelope")
    replay = json.loads(raw)
    print(json.dumps(diagnose(replay["transfer"]["successor"]["programs"]), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
