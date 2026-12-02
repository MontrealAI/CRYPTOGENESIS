"""Evaluate constructors on case outcomes withheld from their sandbox."""

from dataclasses import dataclass
from random import Random
from time import perf_counter_ns

from . import constructor, domains, isolated

PARTS = ("paper1", "papers2to4", "machine")
WORDS = ("policy", "certificate", "receipt", "archive")


@dataclass(frozen=True)
class Problem:
    name: str
    features: dict
    rule: object
    choices: tuple = ()

    def row(self, rng):
        def draw(kind):
            if kind == "int":
                return rng.randrange(40)
            if kind == "text":
                return rng.choice(self.choices or WORDS)
            return rng.sample(WORDS, rng.randrange(len(WORDS) + 1))
        return {name: draw(kind) for name, kind in self.features.items()}

    def task(self):
        rng = Random(26001)
        rows = [self.row(rng) for _ in range(14)]
        base = rows[0]
        for key in self.features:
            rows.extend({**base, key: self.row(rng)[key]} for _ in range(2))
        return {"features": self.features, "choices": list(self.choices),
                "examples": [[r, self.rule(r)] for r in rows]}

    def grade(self, program, seed):
        if program is None:
            return False
        constructor.validate(program, self.features, self.choices)
        rng = Random(seed)
        return all(constructor.evaluate(program, row) == self.rule(row)
                   for row in (self.row(rng) for _ in range(64)))


PRIMARY = {
    "history": Problem("signed-gross-movement", domains.FEATURES["history"],
                       lambda r: abs(r["balance_after"] - r["balance_before"])),
    "proof": Problem("original-paper-one-checker-load", domains.FEATURES["proof"],
                     lambda r: int(r["partition"] == "paper1"), tuple(domains.CHOICES["proof"])),
}


def numeric(name, fields, rule):
    return Problem(name, dict.fromkeys(fields, "int"), rule)


BOOTSTRAP = (
    numeric("balance-adjustments", ("after", "before", "epoch"), lambda r: r["after"] - r["before"]),
    numeric("witness-turnover", ("current", "prior", "period"), lambda r: abs(r["current"] - r["prior"])),
)
TRANSFER = (
    Problem("proof-input-membership", {"partition": "text", "reported": "list", "index": "int"},
            lambda r: int(r["partition"] == "machine"), PARTS),
    Problem("verification-obligation-count", {"dependencies": "list", "phase": "text", "height": "int"},
            lambda r: len(r["dependencies"]), PARTS),
)
CALIBRATION = (
    (
        numeric("replica-event-discrepancy", ("peer", "observer", "unconfirmed"),
                lambda r: abs(r["peer"] - r["observer"])),
        numeric("catalogue-delta", ("old", "new", "bytes_sent"), lambda r: r["new"] - r["old"]),
    ),
    (
        numeric("checkpoint-accounting", ("fresh", "initial", "reserve", "unrelated"),
                lambda r: r["fresh"] - r["initial"]),
        Problem("independent-proof-coverage", {"family": "text", "parts": "list", "task": "int"},
                lambda r: int(r["family"] == "papers2to4"), PARTS),
        Problem("verifier-obligations", {"proofs": "list", "round": "int", "age": "int"},
                lambda r: len(r["proofs"])),
    ),
)
FRESH = (
    (
        numeric("cold-recovery-gap", ("canonical_count", "recovered_count", "retries", "instances"),
                lambda r: abs(r["canonical_count"] - r["recovered_count"])),
        numeric("reconciled-retention", ("recorded", "initial", "operator", "total"),
                lambda r: r["recorded"] - r["initial"]),
        numeric("combined-observer-count", ("old", "current", "peer", "pending"),
                lambda r: r["current"] + r["peer"]),
    ),
    (
        Problem("checker-dispatch-capacity", {"part": "text", "witnesses": "list", "other": "int"},
                lambda r: int(r["part"] == "paper1"), PARTS),
        Problem("archived-evidence-cardinality", {"evidence": "list", "query": "text", "epoch": "int"},
                lambda r: len(r["evidence"]), PARTS),
        Problem("inventory-report-reconciliation", {"a_first": "list", "b_second": "list",
                "epoch": "int", "stage": "text"}, lambda r: len(r["b_second"]) - len(r["a_first"]), PARTS),
    ),
)


def attempt(problem, policy, seed, *, exact=False):
    task = problem.task()
    result = isolated.construct({"task": task, "policy": policy, "exact": exact})
    started = perf_counter_ns()
    result["accepted"] = problem.grade(result["program"], seed)
    result["review_wall_ns"] = perf_counter_ns() - started
    return {"problem": problem.name, **result}


def score(results):
    return (sum(result["accepted"] for result in results), -sum(result["candidates"] for result in results))


def _select(policy, learned, pilot, seed):
    proposed = isolated.construct({"policy": policy, "accepted": [
        result["program"] for result in learned if result["accepted"]
    ]})
    alternatives = []
    for candidate in proposed["proposals"]:
        results = [attempt(p, candidate, seed + i) for i, p in enumerate(pilot)]
        alternatives.append({"policy": candidate, "results": results})
    chosen = max(alternatives, key=lambda arm: score(arm["results"]))["policy"]
    return chosen, {"proposal": proposed, "calibration": alternatives, "development_selection": chosen}


def evolve(seed):
    g0 = {"shapes": [], "contrast": False}
    first = [attempt(p, g0, 1000 + i) for i, p in enumerate(BOOTSTRAP)]
    g1, revision1 = _select(g0, first, CALIBRATION[0], 2000)
    second = [attempt(p, g1, 3000 + i) for i, p in enumerate(TRANSFER)]
    g2, revision2 = _select(g1, second, CALIBRATION[1], 4000)
    policies = {"G0": g0, "G1": g1, "G2": g2, "exact": g0}
    fresh = [{arm: [attempt(p, policy, seed + phase * 100 + i, exact=arm == "exact")
                    for i, p in enumerate(suite)] for arm, policy in policies.items()}
             for phase, suite in enumerate(FRESH)]
    compiled = {domain: attempt(problem, g2, seed + 200 + i) for i, (domain, problem) in enumerate(PRIMARY.items())}
    if any(not result["accepted"] for result in compiled.values()):
        raise ValueError("derived constructor failed to produce an exact original-source measurement")
    return {"training": [first, second], "revisions": [revision1, revision2], "policies": policies,
            "fresh": fresh, "original_source_programs": compiled,
            "successor_policy_improves_over_exact": all(
                score(phase["G2"]) > score(phase["exact"]) and score(phase["G2"]) > score(phase["G1"])
                for phase in fresh),
            "general_autonomous_rsi_established": False}
