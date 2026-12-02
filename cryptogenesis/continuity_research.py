"""Plan bounded defensive evidence checks for explicit continuity requirements."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from functools import cache
from itertools import product
import json
from pathlib import Path
import re

from .codec import canonical, loads
from .research_storage import read_bounded, sha256


TASK_SCHEMA = "cryptogenesis.continuity-question.v1"
CERTIFICATE_SCHEMA = "cryptogenesis.continuity-judgment.v1"
ARMS = ("direct", "specialist", "unchanged", "adaptive", "ablated")
NAME = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")


def _name(value):
    return type(value) is str and NAME.fullmatch(value) is not None


def _keys(value, names):
    return type(value) is dict and set(value) == set(names)


@dataclass(frozen=True)
class Task:
    """Every named requirement needs one route whose literals all hold."""

    identity: str
    sha256: str
    checks: tuple[tuple[str, int], ...]
    requirements: tuple[tuple[str, tuple[tuple[str, ...], ...]], ...]
    budget: int

    @classmethod
    def read(cls, value):
        if (not _keys(value, ("schema", "id", "checks", "requirements", "budget"))
                or value["schema"] != TASK_SCHEMA or not _name(value["id"])
                or type(value["budget"]) is not int or not 0 <= value["budget"] <= 64):
            raise ValueError("invalid continuity task header")
        checks, names = [], set()
        if type(value["checks"]) is not list or not 1 <= len(value["checks"]) <= 10:
            raise ValueError("continuity tasks require 1–10 evidence checks")
        for check in value["checks"]:
            if (not _keys(check, ("id", "units")) or not _name(check["id"]) or check["id"] in names
                    or type(check["units"]) is not int or not 1 <= check["units"] <= 24):
                raise ValueError("invalid or duplicate evidence check")
            names.add(check["id"])
            checks.append((check["id"], check["units"]))
        requirements, seen = [], set()
        if type(value["requirements"]) is not list or not 1 <= len(value["requirements"]) <= 8:
            raise ValueError("continuity tasks require 1–8 explicit requirements")
        for requirement in value["requirements"]:
            if (not _keys(requirement, ("id", "routes")) or not _name(requirement["id"])
                    or requirement["id"] in seen or type(requirement["routes"]) is not list
                    or not 1 <= len(requirement["routes"]) <= 32):
                raise ValueError("invalid or duplicate continuity requirement")
            seen.add(requirement["id"])
            routes = []
            for route in requirement["routes"]:
                if type(route) is not list or not 1 <= len(route) <= len(names):
                    raise ValueError("invalid route length")
                used = set()
                for literal in route:
                    if type(literal) is not str:
                        raise ValueError("route literals must identify evidence checks")
                    name = literal.removeprefix("!")
                    if name not in names or name in used:
                        raise ValueError("unknown, repeated, or contradictory route literal")
                    used.add(name)
                routes.append(tuple(route))
            requirements.append((requirement["id"], tuple(routes)))
        return cls(value["id"], sha256(canonical(value)), tuple(checks), tuple(requirements), value["budget"])


def validate_observations(task, observations):
    if type(observations) is not dict or any(type(value) is not bool for value in observations.values()):
        raise ValueError("evidence observations must map check IDs to booleans")
    costs = dict(task.checks)
    if observations.keys() - costs.keys():
        raise ValueError("observation is outside the task scope")
    spent = sum(costs[name] for name in observations)
    if spent > task.budget:
        raise ValueError("observations exceed the task budget")
    return spent


class Worlds:
    """A bitset over all Boolean assignments bounds the finite uncertainty."""

    def __init__(self, task):
        self.task = task
        self.ids = tuple(name for name, _units in task.checks)
        self.costs = dict(task.checks)
        self.universe = (1 << (1 << len(self.ids))) - 1
        self.true = {
            name: sum(1 << world for world in range(1 << len(self.ids)) if world & (1 << index))
            for index, name in enumerate(self.ids)
        }
        self.qualifying = self.universe
        for _requirement, routes in task.requirements:
            alternatives = 0
            for route in routes:
                combined = self.universe
                for literal in route:
                    name = literal.removeprefix("!")
                    combined &= self.true[name] ^ (self.universe if literal.startswith("!") else 0)
                alternatives |= combined
            self.qualifying &= alternatives
        self.literal_counts = Counter(literal.removeprefix("!") for _, routes in task.requirements
                                      for route in routes for literal in route)

    def observed(self, observations):
        worlds = self.universe
        for name, value in observations.items():
            worlds &= self.true[name] ^ (0 if value else self.universe)
        return worlds

    def verdict(self, worlds):
        supporting = worlds & self.qualifying
        if not supporting:
            return "refuted"
        if supporting == worlds:
            return "supported"
        return "needs-evidence"

    def split(self, worlds, name):
        present = worlds & self.true[name]
        return present, worlds ^ present

    def ambiguity_pairs(self, worlds):
        positive = (worlds & self.qualifying).bit_count()
        return positive * (worlds.bit_count() - positive)

    def inspect(self, worlds, remaining, arm):
        affordable = [
            name for name in self.ids
            if self.costs[name] <= remaining and all(self.split(worlds, name))
        ]
        if arm in ("unchanged", "ablated"):
            return affordable
        if arm == "direct":
            return sorted(
                affordable,
                key=lambda name: -Fraction(self.literal_counts[name], self.costs[name]),
            )
        if arm == "adaptive":
            pairs = self.ambiguity_pairs(worlds)

            def information(name):
                unresolved = sum(self.ambiguity_pairs(branch) for branch in self.split(worlds, name))
                return -Fraction(pairs - unresolved, self.costs[name])

            return sorted(affordable, key=information)
        if arm == "specialist":
            return self._specialist(worlds, remaining, affordable)
        raise ValueError("unrecognized continuity research method")

    def _specialist(self, worlds, remaining, choices):
        """Optimize solved assignments, then total evidence units, at the same cap."""

        @cache
        def best(state, budget):
            if self.verdict(state) != "needs-evidence":
                return state.bit_count(), 0
            value = (0, 0)
            for name in self.ids:
                first, second = self.split(state, name)
                if self.costs[name] <= budget and first and second:
                    value = max(value, split_value(state, budget, name))
            return value

        def split_value(state, budget, name):
            cost = self.costs[name]
            left, right = self.split(state, name)
            left_count, left_units = best(left, budget - cost)
            right_count, right_units = best(right, budget - cost)
            return left_count + right_count, left_units + right_units - cost * state.bit_count()

        ranked = sorted(choices, key=lambda name: split_value(worlds, remaining, name), reverse=True)
        return ranked if ranked and split_value(worlds, remaining, ranked[0])[0] else []


def make_judgment(task, model, observations):
    spent = validate_observations(task, observations)
    return {
        "schema": CERTIFICATE_SCHEMA, "task_sha256": task.sha256,
        "observations": observations.copy(), "units": spent,
        "verdict": model.verdict(model.observed(observations)),
    }


def _supports(task, assignment):
    return all(
        any(all(assignment[literal.removeprefix("!")] != literal.startswith("!") for literal in route)
            for route in routes)
        for _requirement, routes in task.requirements
    )


def verify_judgment(task, certificate, observe):
    """Independently enumerate assignments and recheck each observed source."""
    if (not _keys(certificate, ("schema", "task_sha256", "observations", "units", "verdict"))
            or certificate["schema"] != CERTIFICATE_SCHEMA or certificate["task_sha256"] != task.sha256
            or type(certificate["units"]) is not int):
        raise ValueError("judgment scope or format differs")
    observations = certificate["observations"]
    if validate_observations(task, observations) != certificate["units"]:
        raise ValueError("judgment misstates evidence cost")
    if any(observe(name) is not value for name, value in observations.items()):
        raise ValueError("judgment contains an unsupported observation")
    missing = [name for name, _units in task.checks if name not in observations]
    values = {
        _supports(task, {**observations, **dict(zip(missing, branch))})
        for branch in product((False, True), repeat=len(missing))
    }
    verdict = {frozenset({True}): "supported", frozenset({False}): "refuted"}.get(frozenset(values), "needs-evidence")
    if certificate["verdict"] != verdict:
        raise ValueError("judgment exceeds the verified evidence")
    return verdict


def recommend(task, observations):
    spent = validate_observations(task, observations)
    model = Worlds(task)
    worlds = model.observed(observations)
    verdict = model.verdict(worlds)
    choices = model.inspect(worlds, task.budget - spent, "adaptive") if verdict == "needs-evidence" else []
    return {"judgment": make_judgment(task, model, observations), "next_check": choices[0] if choices else None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args(argv)
    task = Task.read(loads(read_bounded(args.task, 65536)))
    observations = loads(read_bounded(args.observations, 8192)) if args.observations else {}
    print(json.dumps(recommend(task, observations), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
