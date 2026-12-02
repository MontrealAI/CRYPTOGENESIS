"""Discover and construct bounded diagnostics for indistinguishable fault states."""

from argparse import ArgumentParser
from fractions import Fraction
from functools import cache, reduce
from itertools import product
import json
from operator import and_, or_
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis import diagnostic_review as reviewer
from cryptogenesis.codec import canonical
from cryptogenesis.continuity_program import serialize
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256


ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "qualification/defensive_discovery.py"
METHOD = {"method": "partition-by-exact-probe-outcomes", "planner": "exact-conventional"}
NO_AUTHORITY = reviewer.NO_AUTHORITY


class FaultWorlds:
    """Compile fixed probe formulas to bitsets over all latent assignments."""

    def __init__(self, case):
        self.case = case
        assignments = list(product((False, True), repeat=len(case.domains)))
        self.worlds = len(assignments)
        self.full = (1 << self.worlds) - 1
        self.flags = {
            name: sum(1 << i for i, row in enumerate(assignments) if row[index])
            for index, name in enumerate(case.domains)
        }
        self.truth = reduce(and_, (self.formula(routes) for _, routes in case.requirements), self.full)
        self.probes = {item.name: self.formula(item.routes) for item in (*case.installed, *case.available)}
        groups = [self.full]
        for probe in case.installed:
            groups = [side for group in groups for side in self.split(group, probe) if side]
        self.mixed = tuple(group for group in groups if not self.pure(group))
        self.hidden = reduce(or_, self.mixed, 0)

    def formula(self, routes):
        def literal(value):
            if value.startswith("!"):
                return self.full ^ self.flags[value[1:]]
            return self.flags[value]

        return reduce(or_, (reduce(and_, map(literal, route), self.full) for route in routes), 0)

    def split(self, mask, probe):
        yes = mask & self.probes[probe.name]
        return mask ^ yes, yes

    def pure(self, mask):
        return (mask & self.truth) in (0, mask)

    def potential(self, probe):
        return sum(side.bit_count() for group in self.mixed for side in self.split(group, probe) if self.pure(side))

    def witness(self, probe):
        for group in self.mixed:
            no, yes = self.split(group, probe)
            for left, right in ((no & self.truth, yes & ~self.truth), (yes & self.truth, no & ~self.truth)):
                if left and right:
                    return [self._assignment(left), self._assignment(right)]
        raise ValueError("selected diagnostic has no distinguishable ambiguity witness")

    def _assignment(self, mask):
        lowest = mask & -mask
        return {name: bool(lowest & truth) for name, truth in self.flags.items()}


def exact_plan(model, probe):
    case = model.case
    probes = case.installed if probe is None else (*case.installed, probe)
    states = 0

    @cache
    def solve(mask, remaining):
        nonlocal states
        states += 1
        count = mask.bit_count()
        if model.pure(mask):
            return ((mask & model.hidden).bit_count(), count, 0), "supported" if mask & model.truth else "refuted"
        score, plan = (0, 0, 0), "needs-evidence"
        for item in probes:
            false, true = model.split(mask, item)
            if item.units > remaining or not false or not true:
                continue
            low_score, low_plan = solve(false, remaining - item.units)
            high_score, high_plan = solve(true, remaining - item.units)
            result = (low_score[0] + high_score[0], low_score[1] + high_score[1],
                      low_score[2] + high_score[2] - item.units * count)
            if result > score:
                score, plan = result, (item.name, low_plan, high_plan)
        return score, plan

    _, tree = solve(model.full, case.budget)
    return serialize(case.scope(probe), tree), states


def source_scope(frontier):
    instrument = sha256(read_bounded(ROOT / INSTRUMENT, reviewer.BYTE_LIMIT))
    sources = {INSTRUMENT: instrument, **reviewer._verifier_identity()}
    return {"source": sha256(canonical(sources)), "instrument": instrument,
            "method": sha256(canonical(METHOD)), "upstream": sha256(canonical(frontier.provenance()))}


def _result_score(row):
    metrics = row["metrics"]
    return metrics["resolved_ambiguous_worlds"], metrics["resolved"], -metrics["evidence_units"]


def measure(model, probe):
    program, states = exact_plan(model, probe)
    metrics = reviewer.qualification_metrics(model.case, probe, program)
    return {"program": program, "metrics": metrics, "exact_search_states": states}


def _experiment(model, frontier, scope, *, screened):
    wall, cpu = perf_counter_ns(), process_time_ns()
    case = model.case
    available = {probe.name: probe for probe in case.available}
    bounds = {name: model.potential(probe) for name, probe in available.items()
              if probe.units <= case.budget}
    names = sorted(name for name in bounds if bounds[name] > 0 or not screened)

    def check(spec):
        result = measure(model, available[spec["probe"]])
        return {**result, "accepted": bool(result["metrics"]["resolved_ambiguous_worlds"])}

    index = frontier.evidence_index("finite-diagnostic-experiment")
    experiments = [{"id": name, "priority": bounds[name], "spec": {"case": case.digest, "probe": name},
                    "dependencies": scope} for name in names]
    selection = frontier.successor_select(index, experiments, len(experiments), check)
    rows = {item["id"]: item["result"] for item in selection["outcomes"]}
    if selection["verification_calls"] != len(names) or selection["unresolved"]:
        raise ValueError("diagnostic experiment did not complete its declared call budget")
    useful = [name for name in names if rows[name]["accepted"]]
    winner = max(useful, key=lambda name: _result_score(rows[name]), default=None)
    report = {
        "winner": winner, "verification_calls": selection["verification_calls"], "potential": bounds,
        "skipped_zero_potential": sorted(set(bounds) - set(names)),
        "exact_search_states": sum(item["exact_search_states"] for item in rows.values()),
        "qualification_assignments": sum(item["metrics"]["worlds"] for item in rows.values()),
        "results": {name: {key: value for key, value in row.items() if key != "program"} for name, row in rows.items()},
        "wall_ns": perf_counter_ns() - wall, "cpu_ns": process_time_ns() - cpu,
    }
    return report, rows.get(winner)


def _retained_capability(state, frontier, scope, authority, cases):
    record = retained(state / "diagnostic-capabilities", authority)
    if (type(record) is not dict or record.keys() != {"id", "scope", "review", "workloads", *NO_AUTHORITY}
            or type(record["workloads"]) is not list or any(record[key] is not flag for key, flag in NO_AUTHORITY.items())):
        raise ValueError("invalid scoped diagnostic capability")
    recovered = frontier.retention.retrieve(state / "diagnostic-flywheel", {"schema_version": 1, "conditions": scope}, ROOT)
    entries = [item for item in recovered["records"] if item["id"] == record["id"]]
    if (record["scope"] != scope or len(entries) != 1
            or entries[0]["record"]["generative_operator"]["program"] != METHOD
            or entries[0]["record"]["verification"]["receipt_sha256"] != record["review"]
            or any(case.workload in record["workloads"] for case in cases)):
        raise ValueError("retained diagnostic method is incompatible or overlaps its earlier workload")
    return entries[0]["id"]


def discover(state, intake, pin, frontier, *, capability=None, compare=False):
    wall, cpu = perf_counter_ns(), process_time_ns()
    models = [FaultWorlds(case) for case in reviewer.read_intake(intake, pin)]
    scope = source_scope(frontier)
    inherited = (_retained_capability(state, frontier, scope, capability, [model.case for model in models])
                 if capability is not None else None)
    ranked = sorted(models, key=lambda model: (-Fraction(model.hidden.bit_count(), model.worlds), model.case.identity))
    evidence, selected = [], None
    for model in ranked:
        case = model.case
        row = {"case": case.identity, "worlds": model.worlds, "ambiguous_worlds": model.hidden.bit_count()}
        evidence.append(row)
        if not model.hidden:
            continue
        report, result = _experiment(model, frontier, scope, screened=True)
        row["experiments"] = report
        if result is not None:
            selected = (model, report, result)
            break
    summary = {"schema": "cryptogenesis.diagnostic-discovery.v1", "intake_sha256": pin,
               "scope": scope, "inherited": inherited, "examined": evidence, **NO_AUTHORITY}
    if selected is None:
        return {**summary, "status": "no-qualified-diagnostic"}
    model, observation, result = selected
    case = model.case
    chosen = next(probe for probe in case.available if probe.name == observation["winner"])
    artifact = {"schema": reviewer.CANDIDATE, "intake_sha256": pin, "case": case.identity, "probe": chosen.name,
                "witness": model.witness(chosen), "program": result["program"], **NO_AUTHORITY}
    receipt = retain(state / "diagnostic-candidates", artifact)
    graph = frontier.graph({
        "objective": "Resolve a continuity judgment with read-only diagnostics",
        "workshop": {"uncertainty": "Can the existing evidence distinguish states with opposite judgments?",
                     "routes": [probe.name for probe in case.available],
                     "sources": [{"title": "Independently pinned defensive scenario portfolio"}], "case_ids": [case.identity]},
        "artifacts": {"diagnostic-program": {"sha256": receipt}},
        "verification": {"checks": [{"passed": True}]}, "spec": {"inherited_capability": inherited},
    }, {"status": "awaiting-independent-review"}, [])
    for node in graph["nodes"]:
        node["title"] = node["title"].replace(" · ", " | ")
    output = {**summary, "status": "quarantined", "candidate_receipt": receipt, "selected_case": case.identity,
              "selected_probe": chosen.name, "metrics": result["metrics"], "frontier": frontier.provenance(),
              "graph_receipt": retain(state / "diagnostic-graphs", graph),
              "end_to_end": {"cpu_ns": process_time_ns() - cpu, "wall_ns": perf_counter_ns() - wall}}
    if compare:
        wall, cpu = perf_counter_ns(), process_time_ns()
        existing = measure(model, None)
        direct = {key: value for key, value in existing.items() if key != "program"}
        output["existing_exact"] = {**direct, "cpu_ns": process_time_ns() - cpu, "wall_ns": perf_counter_ns() - wall}
        conventional, direct_result = _experiment(model, frontier, scope, screened=False)
        output["matched_exact_specialist"] = conventional
        output["matches_exact_specialist"] = (direct_result is not None
                                                and _result_score(result) == _result_score(direct_result))
    return output


def retain_method(state, intake, pin, frontier, candidate_receipt, review_receipt):
    scope = source_scope(frontier)
    checked = retained(state / "diagnostic-reviews", review_receipt)
    result = reviewer.review(state, intake, pin, candidate_receipt)
    if checked != {key: value for key, value in result.items() if key != "review_receipt"}:
        raise ValueError("independently retained review differs from the diagnostic")
    capability = frontier.retention.store(state / "diagnostic-flywheel", {
        "instrument": {"path": INSTRUMENT, "sha256": scope["instrument"]},
        "applicability": {"schema_version": 1, "conditions": scope,
                          "assumptions": ["Probe outcomes are deterministic in the reviewed finite failure model."],
                          "uncertainty": "Every new task needs an independent evidence manifest and review.", "failures": []},
        "generative_operator": {"language": "finite-diagnostic-construction", "program": METHOD},
        "provenance": {"upstream": frontier.provenance()},
        "verification": {"status": "verified-in-scope", "receipt_sha256": review_receipt},
        "costs": {"authority": "advisory"}, "exposure": [], "supersedes": [],
    })
    record = {"id": capability, "scope": scope, "review": review_receipt,
              "workloads": [case.workload for case in reviewer.read_intake(intake, pin)], **NO_AUTHORITY}
    return {"capability_receipt": retain(state / "diagnostic-capabilities", record), **record}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--intake-sha256", required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("discover")
    run.add_argument("--inherited-capability")
    run.add_argument("--compare", action="store_true")
    keep = commands.add_parser("retain")
    keep.add_argument("--candidate", required=True)
    keep.add_argument("--review", required=True)
    args = parser.parse_args(argv)
    try:
        frontier = connect(args.frontier_source)
        if args.command == "discover":
            result = discover(args.state, args.intake, args.intake_sha256, frontier,
                              capability=args.inherited_capability, compare=args.compare)
        else:
            result = retain_method(args.state, args.intake, args.intake_sha256, frontier, args.candidate, args.review)
    except (ValueError, OSError) as error:
        parser.exit(1, f"defensive discovery: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
