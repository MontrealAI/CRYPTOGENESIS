"""Independently replay a proposed diagnostic on a pinned finite fault model."""

from argparse import ArgumentParser
from dataclasses import dataclass
from itertools import product
import json
from pathlib import Path

from .codec import canonical, loads
from .continuity_program import _structure, _walk
from .continuity_research import NAME, TASK_SCHEMA, Task
from .research_storage import HEX, read_bounded, retain, retained, sha256


INTAKE = "cryptogenesis.diagnostic-intake.v1"
CANDIDATE = "cryptogenesis.diagnostic-candidate.v1"
REVIEW = "cryptogenesis.diagnostic-review.v1"
BYTE_LIMIT = 65536
NO_AUTHORITY = {"approval_authority": False, "production_authority": False}


def _fields(value, *expected):
    return type(value) is dict and value.keys() == set(expected)


def _named(value):
    return type(value) is str and NAME.fullmatch(value)


@dataclass(frozen=True)
class Probe:
    name: str
    units: int
    routes: tuple


@dataclass(frozen=True)
class ObservationScope:
    sha256: str
    checks: tuple


@dataclass(frozen=True)
class Case:
    identity: str
    workload: str
    digest: str
    domains: tuple
    requirements: tuple
    budget: int
    installed: tuple
    available: tuple

    @classmethod
    def read(cls, raw):
        if not _fields(raw, "id", "domains", "requirements", "budget", "installed", "available"):
            raise ValueError("invalid diagnostic case shape")
        domains = raw["domains"]
        if (type(domains) is not list or not 1 <= len(domains) <= 9
                or not all(map(_named, domains)) or len(set(domains)) != len(domains)):
            raise ValueError("diagnostic cases require one to nine distinct failure domains")
        definition = {
            "schema": TASK_SCHEMA, "id": raw["id"], "budget": raw["budget"],
            "checks": [{"id": name, "units": 1} for name in domains],
            "requirements": raw["requirements"],
        }
        task = Task.read(definition)
        installed = cls._probes(definition, raw["installed"])
        available = cls._probes(definition, raw["available"])
        names = [probe.name for probe in (*installed, *available)]
        if len(names) != len(set(names)):
            raise ValueError("each diagnostic probe needs a distinct identity")
        workload = {key: raw[key] for key in raw if key != "id"}
        return cls(task.identity, sha256(canonical(workload)), sha256(canonical(raw)), tuple(domains),
                   task.requirements, task.budget, installed, available)

    @staticmethod
    def _probes(definition, entries):
        if type(entries) is not list or not 1 <= len(entries) <= 8:
            raise ValueError("the diagnostic probe count must be between one and eight")
        probes = []
        for item in entries:
            if (not _fields(item, "id", "units", "routes")
                    or type(item["units"]) is not int or not 1 <= item["units"] <= 24):
                raise ValueError("malformed diagnostic probe")
            task = Task.read({**definition, "requirements": [{"id": item["id"], "routes": item["routes"]}]})
            probes.append(Probe(item["id"], item["units"], task.requirements[0][1]))
        return tuple(probes)

    def scope(self, probe=None):
        names = self.installed if probe is None else (*self.installed, probe)
        digest = sha256(canonical({"case": self.digest, "probes": [item.name for item in names]}))
        return ObservationScope(digest, tuple((item.name, item.units) for item in names))


def read_intake(path, expected):
    if type(expected) is not str or HEX.fullmatch(expected) is None:
        raise ValueError("an independent lowercase SHA-256 intake pin is required")
    source = read_bounded(path, BYTE_LIMIT)
    if sha256(source) != expected:
        raise ValueError("diagnostic intake differs from its expected pin")
    data = loads(source)
    if (not _fields(data, "schema", "cases") or data["schema"] != INTAKE
            or type(data["cases"]) is not list or not 1 <= len(data["cases"]) <= 8):
        raise ValueError("invalid bounded diagnostic intake")
    cases = tuple(map(Case.read, data["cases"]))
    if len({item.identity for item in cases}) != len(cases) or len({item.workload for item in cases}) != len(cases):
        raise ValueError("diagnostic intake repeats a case or workload")
    return cases


def evaluate(routes, facts):
    return any(all(facts[term.removeprefix("!")] is (not term.startswith("!")) for term in path) for path in routes)


def accepts(case, facts):
    return all(evaluate(routes, facts) for _, routes in case.requirements)


def qualification_metrics(case, probe, program):
    """Enumerate assignments independently of the constructor's bitsets."""
    root, nodes, costs = _structure(case.scope(probe), program)
    probes = case.installed if probe is None else (*case.installed, probe)
    grouped, reached = {}, set()
    total = resolved = hidden_resolved = 0
    for bits in product((False, True), repeat=len(case.domains)):
        facts = dict(zip(case.domains, bits, strict=True))
        answer = accepts(case, facts)
        values = {check.name: evaluate(check.routes, facts) for check in probes}
        signature = tuple(values[check.name] for check in case.installed)
        verdict, _observations, units, visited = _walk(root, nodes, costs, values.__getitem__)
        if units > case.budget or (verdict != "needs-evidence" and (verdict == "supported") != answer):
            raise ValueError("diagnostic exceeds the budget or makes an unsupported judgment")
        reached.update(visited)
        answers, counters = grouped.setdefault(signature, (set(), [0, 0]))
        answers.add(answer)
        counters[0] += 1
        counters[1] += verdict != "needs-evidence"
        resolved += verdict != "needs-evidence"
        total += units
    if len(reached) != len(nodes):
        raise ValueError("diagnostic program includes unreachable operations")
    hidden = [counters for answers, counters in grouped.values() if len(answers) == 2]
    for _, successes in hidden:
        hidden_resolved += successes
    return {"worlds": 1 << len(case.domains), "ambiguous_worlds": sum(count for count, _ in hidden),
            "resolved_ambiguous_worlds": hidden_resolved, "resolved": resolved, "evidence_units": total,
            "program_nodes": len(nodes)}


def _check_witness(case, probe, witness):
    if (type(witness) is not list or len(witness) != 2
            or any(not _fields(facts, *case.domains) or any(type(flag) is not bool for flag in facts.values())
                   for facts in witness)):
        raise ValueError("invalid paired ambiguity witness")
    left, right = witness
    if (accepts(case, left) == accepts(case, right)
            or any(evaluate(check.routes, left) != evaluate(check.routes, right) for check in case.installed)
            or evaluate(probe.routes, left) == evaluate(probe.routes, right)):
        raise ValueError("the new diagnostic must distinguish a genuinely ambiguous pair")


def _verifier_identity():
    from . import codec, continuity_program, continuity_research

    return {path.name: sha256(read_bounded(path, BYTE_LIMIT))
            for path in (Path(__file__), Path(codec.__file__), Path(continuity_program.__file__),
                         Path(continuity_research.__file__))}


def review(state, intake, intake_pin, receipt):
    root = Path(state).resolve()
    if Path(intake).resolve().is_relative_to(root):
        raise ValueError("independent diagnostic intake belongs outside the candidate state")
    cases = read_intake(intake, intake_pin)
    artifact = retained(root / "diagnostic-candidates", receipt)
    if (not _fields(artifact, "schema", "intake_sha256", "case", "probe", "witness", "program", *NO_AUTHORITY)
            or artifact["schema"] != CANDIDATE or artifact["intake_sha256"] != intake_pin
            or any(artifact[key] is not flag for key, flag in NO_AUTHORITY.items())):
        raise ValueError("candidate is outside the pinned diagnostic intake")
    case = next((model for model in cases if model.identity == artifact["case"]), None)
    if case is None:
        raise ValueError("candidate refers to a case outside the intake")
    probe = next((item for item in case.available if item.name == artifact["probe"]), None)
    if probe is None:
        raise ValueError("candidate refers to a diagnostic outside the intake")
    _check_witness(case, probe, artifact["witness"])
    metrics = qualification_metrics(case, probe, artifact["program"])
    if metrics["resolved_ambiguous_worlds"] == 0:
        raise ValueError("candidate fails to diagnose any formerly ambiguous world")
    report = {"schema": REVIEW, "intake_sha256": intake_pin, "candidate_receipt": receipt,
              "case": case.identity, "probe": probe.name, "metrics": metrics,
              "verifier": _verifier_identity(), **NO_AUTHORITY}
    return {**report, "review_receipt": retain(root / "diagnostic-reviews", report)}


def run_diagnostic(state, intake, intake_pin, candidate_receipt, review_receipt, observations):
    """Recheck the artifact and evaluate it on admitted read-only observations."""
    root = Path(state)
    checked = retained(root / "diagnostic-reviews", review_receipt)
    report = review(root, intake, intake_pin, candidate_receipt)
    if report["review_receipt"] != review_receipt or report != {**checked, "review_receipt": review_receipt}:
        raise ValueError("retained review does not match this diagnostic")
    case = next(model for model in read_intake(intake, intake_pin) if model.identity == report["case"])
    probe = next(item for item in case.available if item.name == report["probe"])
    artifact = retained(root / "diagnostic-candidates", candidate_receipt)
    start, nodes, costs = _structure(case.scope(probe), artifact["program"])
    if (type(observations) is not dict or observations.keys() - costs.keys()
            or any(type(value) is not bool for value in observations.values())):
        raise ValueError("observations must belong to the independently reviewed diagnostic")
    approved = {item.name: item for item in (*case.installed, probe)}
    for bits in product((False, True), repeat=len(case.domains)):
        facts = dict(zip(case.domains, bits, strict=True))
        if all(evaluate(approved[name].routes, facts) is value for name, value in observations.items()):
            break
    else:
        raise ValueError("observations contradict the reviewed diagnostic model")
    try:
        verdict, used, units, _visited = _walk(start, nodes, costs, observations.__getitem__)
    except KeyError as error:
        raise ValueError(f"provide a checked observation for {error.args[0]}") from error
    return {"verdict": verdict, "observations": used, "evidence_units": units,
            "review_receipt": review_receipt, **NO_AUTHORITY}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--intake-sha256", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--observations", type=Path)
    parser.add_argument("--review-receipt")
    args = parser.parse_args(argv)
    if bool(args.observations) != bool(args.review_receipt):
        parser.error("supply both observations and the independently retained review receipt")
    try:
        primary = (args.state, args.intake, args.intake_sha256, args.candidate)
        if args.observations:
            observations = loads(read_bounded(args.observations, BYTE_LIMIT))
            result = run_diagnostic(*primary, args.review_receipt, observations)
        else:
            result = review(*primary)
    except (ValueError, OSError) as error:
        parser.exit(1, f"diagnostic review: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
