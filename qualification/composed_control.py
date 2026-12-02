"""Adapt a blinded direct-model decision tree to the independent typed reviewer."""

from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns

from cryptogenesis import composed_review as reviewer
from cryptogenesis.codec import loads
from cryptogenesis.continuity_program import VERDICTS, _structure, _walk, serialize
from cryptogenesis.research_storage import read_bounded, retain, sha256


def _tree(item, available):
    if type(item) is str and item in VERDICTS:
        return item
    if (type(item) is not dict or item.keys() != {"check", "false", "true"} or type(item["check"]) is not str
            or item["check"] not in available):
        raise ValueError("blinded control uses an unapproved or repeated operation")
    check = item["check"]
    remaining = available - {check}
    return check, _tree(item["false"], remaining), _tree(item["true"], remaining)


def _witness(case, probes):
    worlds = [dict(zip(case.domains, bits, strict=True)) for bits in product((False, True), repeat=len(case.domains))]
    groups = {}
    for facts in worlds:
        observed = tuple(reviewer.evaluate(item.routes, facts) for item in case.installed)
        additional = tuple(reviewer.evaluate(item.routes, facts) for item in probes)
        answer = reviewer.accepts(case, facts)
        answers = groups.setdefault(observed, {})
        for other_answer, other_observations in answers:
            if answer is not other_answer and additional != other_observations:
                other = answers[other_answer, other_observations]
                return [facts, other] if answer else [other, facts]
        answers[answer, additional] = facts
    raise ValueError("blinded selection has no pair of oppositely judged worlds it can distinguish")


def _verdicts(case, probes, program):
    root, nodes, costs = _structure(reviewer.observation_scope(case, probes), program)
    counts = dict.fromkeys(sorted(VERDICTS), 0)
    for bits in product((False, True), repeat=len(case.domains)):
        facts = dict(zip(case.domains, bits, strict=True))
        values = {probe.name: reviewer.evaluate(probe.routes, facts) for probe in (*case.installed, *probes)}
        verdict = _walk(root, nodes, costs, values.__getitem__)[0]
        counts[verdict] += 1
    return counts


def qualify(intake, pin, inventory, inventory_pin, submission):
    started, cpu = perf_counter_ns(), process_time_ns()
    raw = read_bounded(submission, reviewer.BYTE_LIMIT)
    answer = loads(raw)
    cases = reviewer.read_intake(intake, pin)
    reviewer.read_inventory(inventory, inventory_pin, cases)
    if type(answer) is not dict or answer.keys() != {"case", "probes", "tree"}:
        raise ValueError("invalid blinded control schema")
    case = next((item for item in cases if item.identity == answer["case"]), None)
    if case is None:
        raise ValueError("blinded control chose an unapproved case")
    probes = reviewer.select_probes(case, answer["probes"])
    scope = reviewer.observation_scope(case, probes)
    program = serialize(scope, _tree(answer["tree"], set(dict(scope.checks))))
    candidate = {"schema": reviewer.CANDIDATE, "intake_sha256": pin, "inventory_sha256": inventory_pin,
                 "case": case.identity, "added_probes": answer["probes"], "witness": _witness(case, probes),
                 "program": program, **reviewer.NO_AUTHORITY}
    with TemporaryDirectory(prefix="composed-direct-review-") as directory:
        state = Path(directory)
        identifier = retain(state / "composition-candidates", candidate)
        review = reviewer.review(state, intake, pin, inventory, inventory_pin, identifier)
    verdicts = _verdicts(case, probes, program)
    return {"submission_sha256": sha256(raw), "review": review, "artifact": candidate, "verdicts": verdicts,
            "verification_cost": {"wall_ns": perf_counter_ns() - started, "cpu_ns": process_time_ns() - cpu},
            "cost_scope": "This measures independent adaptation and review. Model, human, and submitted solver costs "
                          "are outside this phase."}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--intake-pin", required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-pin", required=True)
    parser.add_argument("--submission", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = qualify(args.intake, args.intake_pin, args.inventory, args.inventory_pin, args.submission)
    except (ValueError, OSError) as error:
        parser.exit(1, f"composed control: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
