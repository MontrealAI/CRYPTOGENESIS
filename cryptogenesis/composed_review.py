"""Review a typed compound continuity diagnostic independently of its constructor."""

from __future__ import annotations

from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path

from .codec import canonical, loads
from .continuity_program import _structure, _walk
from .diagnostic_review import BYTE_LIMIT, NO_AUTHORITY, ObservationScope, accepts, evaluate, read_intake
from .research_storage import HEX, read_bounded, retain, retained, sha256


INVENTORY = "cryptogenesis.qualification-inventory.v1"
CANDIDATE = "cryptogenesis.composed-diagnostic.v1"
REVIEW = "cryptogenesis.composed-diagnostic-review.v1"
SIGNALS = {"open", "qualified", "unknown"}


def read_inventory(path, expected, cases):
    """Read an independently pinned index as advisory priority data."""
    raw = read_bounded(path, BYTE_LIMIT)
    if type(expected) is not str or sha256(raw) != expected:
        raise ValueError("qualification inventory differs from its expected pin")
    data = loads(raw)
    if (type(data) is not dict or data.keys() != {"schema", "observations"} or data["schema"] != INVENTORY
            or type(data["observations"]) is not list or len(data["observations"]) > len(cases)):
        raise ValueError("invalid bounded qualification inventory")
    admissible = {case.identity for case in cases}
    observations = {}
    for entry in data["observations"]:
        if (type(entry) is not dict or entry.keys() != {"case", "status", "source_sha256"}
                or type(entry["case"]) is not str or entry["case"] not in admissible or entry["case"] in observations
                or type(entry["status"]) is not str or entry["status"] not in SIGNALS
                or type(entry["source_sha256"]) is not str or HEX.fullmatch(entry["source_sha256"]) is None):
            raise ValueError("qualification inventory contains an unknown, duplicate or malformed observation")
        observations[entry["case"]] = entry
    return observations


def select_probes(case, requested):
    available = {probe.name: probe for probe in case.available}
    if (type(requested) is not list or not 1 <= len(requested) <= 2
            or any(type(name) is not str or name not in available for name in requested)
            or requested != sorted(set(requested))):
        raise ValueError("composition must name one or two distinct admitted probes in canonical order")
    return tuple(available[name] for name in requested)


def observation_scope(case, added):
    checks = tuple((item.name, item.units) for item in (*case.installed, *added))
    identity = sha256(canonical({"case": case.digest, "added_probes": [item.name for item in added]}))
    return ObservationScope(identity, checks)


def _facts(case):
    for values in product((False, True), repeat=len(case.domains)):
        yield dict(zip(case.domains, values, strict=True))


def _observation(probes, facts):
    return {probe.name: evaluate(probe.routes, facts) for probe in probes}


def check_witness(case, added, witness):
    if (type(witness) is not list or len(witness) != 2
            or any(type(item) is not dict or item.keys() != set(case.domains)
                   or any(type(value) is not bool for value in item.values()) for item in witness)):
        raise ValueError("invalid composed diagnostic witness")
    positive, negative = witness
    if (not accepts(case, positive) or accepts(case, negative)
            or _observation(case.installed, positive) != _observation(case.installed, negative)
            or _observation(added, positive) == _observation(added, negative)):
        raise ValueError("witness must show previously indistinguishable opposite judgments")


def qualification_metrics(case, added, program):
    root, nodes, costs = _structure(observation_scope(case, added), program)
    groups, reached = {}, set()
    evidence_units = resolved = worst_path = 0
    for facts in _facts(case):
        truth = accepts(case, facts)
        observations = _observation((*case.installed, *added), facts)
        verdict, _consumed, units, visited = _walk(root, nodes, costs, observations.__getitem__)
        if units > case.budget or (verdict != "needs-evidence" and (verdict == "supported") != truth):
            raise ValueError("the diagnostic exceeded its budget or returned an unsupported verdict")
        key = tuple(observations[item.name] for item in case.installed)
        answers, counts = groups.setdefault(key, (set(), [0, 0]))
        answers.add(truth)
        counts[0] += 1
        counts[1] += verdict != "needs-evidence"
        reached.update(visited)
        evidence_units += units
        resolved += verdict != "needs-evidence"
        worst_path = max(worst_path, units)
    if len(reached) != len(nodes):
        raise ValueError("the diagnostic contains an unreachable operation")
    ambiguous = [counts for answers, counts in groups.values() if len(answers) > 1]
    return {"worlds": 1 << len(case.domains), "ambiguous_worlds": sum(item[0] for item in ambiguous),
            "resolved_ambiguous_worlds": sum(item[1] for item in ambiguous), "resolved": resolved,
            "evidence_units": evidence_units, "max_path_units": worst_path, "program_nodes": len(nodes)}


def _verifier_identity():
    from . import codec, continuity_program, continuity_research, diagnostic_review

    paths = (Path(__file__), Path(codec.__file__), Path(continuity_program.__file__),
             Path(continuity_research.__file__), Path(diagnostic_review.__file__))
    return {path.name: sha256(read_bounded(path, BYTE_LIMIT)) for path in paths}


def review(state, intake, intake_pin, inventory, inventory_pin, candidate):
    state = Path(state).resolve()
    if any(Path(path).resolve().is_relative_to(state) for path in (intake, inventory)):
        raise ValueError("reviewer pins must refer to inputs outside candidate state")
    cases = read_intake(intake, intake_pin)
    read_inventory(inventory, inventory_pin, cases)
    artifact = retained(state / "composition-candidates", candidate)
    expected = {"schema", "intake_sha256", "inventory_sha256", "case", "added_probes", "witness", "program",
                *NO_AUTHORITY}
    if (type(artifact) is not dict or artifact.keys() != expected or artifact["schema"] != CANDIDATE
            or artifact["intake_sha256"] != intake_pin or artifact["inventory_sha256"] != inventory_pin
            or any(artifact[key] is not value for key, value in NO_AUTHORITY.items())):
        raise ValueError("candidate changed independently pinned inputs or authority")
    case = next((row for row in cases if row.identity == artifact["case"]), None)
    if case is None:
        raise ValueError("candidate case is outside the reviewed mandate")
    probes = select_probes(case, artifact["added_probes"])
    check_witness(case, probes, artifact["witness"])
    metrics = qualification_metrics(case, probes, artifact["program"])
    if not metrics["resolved_ambiguous_worlds"]:
        raise ValueError("composition shows no improvement on the originally ambiguous worlds")
    result = {"schema": REVIEW, "candidate": candidate, "case": case.identity, "intake_sha256": intake_pin,
              "inventory_sha256": inventory_pin, "added_probes": artifact["added_probes"], "metrics": metrics,
              "verifier": _verifier_identity(), **NO_AUTHORITY}
    return {**result, "review_receipt": retain(state / "composition-reviews", result)}


def run_diagnostic(state, intake, intake_pin, inventory, inventory_pin, candidate, review_receipt, observations):
    """Evaluate reviewed data using only an observed, consistent typed assignment."""
    checked = retained(Path(state) / "composition-reviews", review_receipt)
    renewed = review(state, intake, intake_pin, inventory, inventory_pin, candidate)
    if renewed != {**checked, "review_receipt": review_receipt}:
        raise ValueError("diagnostic does not match its independently retained review")
    case = next(item for item in read_intake(intake, intake_pin) if item.identity == renewed["case"])
    added = select_probes(case, renewed["added_probes"])
    artifact = retained(Path(state) / "composition-candidates", candidate)
    root, nodes, costs = _structure(observation_scope(case, added), artifact["program"])
    if (type(observations) is not dict or observations.keys() - costs.keys()
            or any(type(value) is not bool for value in observations.values())):
        raise ValueError("observations must use admitted Boolean diagnostics")
    allowed = (*case.installed, *added)
    if not any(all(evaluate(probe.routes, facts) is observations[probe.name]
                   for probe in allowed if probe.name in observations) for facts in _facts(case)):
        raise ValueError("observations contradict the independently reviewed diagnostic model")
    try:
        verdict, used, units, _visited = _walk(root, nodes, costs, observations.__getitem__)
    except KeyError as error:
        raise ValueError(f"provide a checked observation for {error.args[0]}") from error
    return {"verdict": verdict, "observations": used, "evidence_units": units,
            "review_receipt": review_receipt, **NO_AUTHORITY}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--intake-sha256", required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-sha256", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--review-receipt")
    parser.add_argument("--observations", type=Path)
    args = parser.parse_args(argv)
    if bool(args.review_receipt) != bool(args.observations):
        parser.error("supply both a review receipt and a typed observation file")
    primary = (args.state, args.intake, args.intake_sha256, args.inventory, args.inventory_sha256, args.candidate)
    try:
        if args.observations:
            observations = loads(read_bounded(args.observations, BYTE_LIMIT))
            result = run_diagnostic(*primary, args.review_receipt, observations)
        else:
            result = review(*primary)
    except (ValueError, OSError) as error:
        parser.exit(1, f"composed diagnostic review: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
