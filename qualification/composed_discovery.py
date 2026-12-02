"""Construct complementary defensive probes from a pinned portfolio and advisory inventory."""

from argparse import ArgumentParser
from fractions import Fraction
from functools import cache
from itertools import combinations
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis import composed_review as reviewer
from cryptogenesis.codec import canonical
from cryptogenesis.continuity_program import serialize
from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import read_bounded, retain, retained, sha256

from .defensive_discovery import FaultWorlds


ROOT = Path(__file__).resolve().parents[1]
INSTRUMENT = "qualification/composed_discovery.py"
METHOD = {"maximum_added_probes": 2, "screen": "full-observation-partition", "planner": "exact"}
ORDER = {"open": 0, "unknown": 1, "qualified": 2}
MAX_SEARCH_STATES = 50_000


def split_all(model, groups, probes):
    for probe in probes:
        groups = [side for group in groups for side in model.split(group, probe) if side]
    return groups


def potential(model, probes):
    """Ignore the cost cap to bound the resolved worlds in mixed installed classes."""
    return sum(group.bit_count() for group in split_all(model, model.mixed, probes) if model.pure(group))


def witness(model, probes):
    for mixed in model.mixed:
        for group in split_all(model, [mixed], probes):
            positive, negative = group & model.truth, mixed & ~group & ~model.truth
            if positive and negative:
                return [model._assignment(positive), model._assignment(negative)]
    raise ValueError("composed probes do not distinguish an opposite pair")


def exact_plan(model, probes):
    case = model.case
    choices = (*case.installed, *probes)
    visited = 0

    @cache
    def solve(mask, remaining):
        nonlocal visited
        visited += 1
        if visited > MAX_SEARCH_STATES:
            raise ValueError("compound diagnostic exceeded its exact-state budget")
        size = mask.bit_count()
        if model.pure(mask):
            return ((mask & model.hidden).bit_count(), size, 0), "supported" if mask & model.truth else "refuted"
        score, plan = (0, 0, 0), "needs-evidence"
        for probe in choices:
            if probe.units > remaining:
                continue
            no, yes = model.split(mask, probe)
            if not no or not yes:
                continue
            left, no_plan = solve(no, remaining - probe.units)
            right, yes_plan = solve(yes, remaining - probe.units)
            candidate = (left[0] + right[0], left[1] + right[1],
                         left[2] + right[2] - probe.units * size)
            if candidate > score:
                score, plan = candidate, (probe.name, no_plan, yes_plan)
        return score, plan

    _score, tree = solve(model.full, case.budget)
    return serialize(reviewer.observation_scope(case, probes), tree), visited


def score(row):
    metrics = row["metrics"]
    return metrics["resolved_ambiguous_worlds"], metrics["resolved"], -metrics["evidence_units"]


def measure(model, probes):
    program, states = exact_plan(model, probes)
    return {"program": program, "metrics": reviewer.qualification_metrics(model.case, probes, program),
            "exact_search_states": states}


def scope(frontier):
    paths = (INSTRUMENT, "qualification/defensive_discovery.py")
    sources = {path: sha256(read_bounded(ROOT / path, reviewer.BYTE_LIMIT)) for path in paths}
    return {"source": sha256(canonical({**sources, **reviewer._verifier_identity()})),
            "instrument": sources[INSTRUMENT], "method": sha256(canonical(METHOD)),
            "upstream": sha256(canonical(frontier.provenance()))}


def experiment(model, frontier, conditions, *, width, screened):
    wall, cpu = perf_counter_ns(), process_time_ns()
    affordable = sorted((item for item in model.case.available if item.units <= model.case.budget),
                        key=lambda item: item.name)
    options = {"/".join(item.name for item in group): group for size in range(1, width + 1)
               for group in combinations(affordable, size)}
    # The exhaustive arm shares the exact recurrence and avoids the screening work.
    bounds = {name: potential(model, group) for name, group in options.items()} if screened else {}
    checked = [name for name in options if not screened or bounds[name]]
    index = frontier.evidence_index("composed-continuity")
    specs = [{"id": name, "priority": bounds.get(name, 0), "spec": {"case": model.case.digest, "option": name},
              "dependencies": conditions} for name in checked]

    def evaluate(spec):
        result = measure(model, options[spec["option"]])
        return {**result, "accepted": bool(result["metrics"]["resolved_ambiguous_worlds"])}

    selected = frontier.successor_select(index, specs, len(specs), evaluate)
    rows = {entry["id"]: entry["result"] for entry in selected["outcomes"]}
    if selected["verification_calls"] != len(specs) or selected["unresolved"] or rows.keys() != set(checked):
        raise ValueError("compound diagnostic did not complete its admitted exact controls")
    eligible = [name for name in checked if rows[name]["accepted"]]
    # Both exact arms prefer fewer added checks and break remaining ties identically.
    eligible.sort(key=lambda name: (len(options[name]), name))
    winner = max(eligible, key=lambda name: score(rows[name]), default=None)
    summary = {"winner": winner.split("/") if winner else None, "option_count": len(options),
               "screen_calls": len(bounds), "discarded_by_bound": sorted(set(options) - set(checked)),
               "verification_calls": selected["verification_calls"],
               "exact_search_states": sum(row["exact_search_states"] for row in rows.values()),
               "qualification_assignments": sum(row["metrics"]["worlds"] for row in rows.values()),
               "wall_ns": perf_counter_ns() - wall, "cpu_ns": process_time_ns() - cpu}
    return summary, rows[winner] if winner else None


def inputs(intake, pin, inventory, inventory_pin):
    cases = reviewer.read_intake(intake, pin)
    items = reviewer.read_inventory(inventory, inventory_pin, cases)
    models = [(FaultWorlds(case), items.get(case.identity)) for case in cases]
    return sorted(models, key=lambda row: (ORDER[row[1]["status"]] if row[1] else ORDER["unknown"],
                                          -Fraction(row[0].hidden.bit_count(), row[0].worlds),
                                          row[0].case.identity))


def _inherited(state, frontier, conditions, receipt, models):
    stamp = retained(state / "composition-capabilities", receipt)
    if (type(stamp) is not dict or stamp.keys() != {"id", "scope", "review", "workloads", *reviewer.NO_AUTHORITY}
            or stamp["scope"] != conditions or type(stamp["workloads"]) is not list
            or any(stamp[key] is not flag for key, flag in reviewer.NO_AUTHORITY.items())
            or any(model.case.workload in stamp["workloads"] for model, _item in models)):
        raise ValueError("retained capability differs from its scope or overlaps earlier work")
    output = frontier.retention.retrieve(state / "composition-flywheel",
                                         {"schema_version": 1, "conditions": conditions}, ROOT)
    records = [item["record"] for item in output["records"] if item["id"] == stamp["id"]]
    if (len(records) != 1 or records[0]["generative_operator"]["program"] != METHOD
            or records[0]["verification"]["receipt_sha256"] != stamp["review"]):
        raise ValueError("the retained diagnostic capability lacks an applicable independent receipt")
    return stamp["id"]


def discover(state, intake, pin, inventory, inventory_pin, frontier, *, arm, inherited=None):
    if arm not in ("screened", "exact", "single") or inherited and arm != "screened":
        raise ValueError("invalid composition arm or inherited mechanism")
    wall, cpu = perf_counter_ns(), process_time_ns()
    conditions = scope(frontier)
    models = inputs(intake, pin, inventory, inventory_pin)
    authority = (_inherited(state, frontier, conditions, inherited, models) if inherited else None)
    considered = []
    qualification = {"schema": "cryptogenesis.composition-search.v1", "arm": arm, "scope": conditions,
                     "intake_sha256": pin, "inventory_sha256": inventory_pin, "inherited": authority,
                     "frontier": frontier.provenance(), "considered": considered, **reviewer.NO_AUTHORITY}

    for model, item in models:
        case = model.case
        synopsis = {"case": case.identity, "advisory_inventory": item, "worlds": model.worlds,
                    "ambiguous_worlds": model.hidden.bit_count()}
        considered.append(synopsis)
        if not model.hidden:
            continue
        report, result = experiment(model, frontier, conditions, width=1 if arm == "single" else 2,
                                    screened=arm == "screened")
        synopsis["search"] = report
        if result is None:
            continue
        added = reviewer.select_probes(case, report["winner"])
        artifact = {"schema": reviewer.CANDIDATE, "intake_sha256": pin, "inventory_sha256": inventory_pin,
                    "case": case.identity, "added_probes": report["winner"], "witness": witness(model, added),
                    "program": result["program"], **reviewer.NO_AUTHORITY}
        candidate = retain(state / "composition-candidates", artifact)
        graph = frontier.graph({
            "objective": "Identify an unresolved continuity judgment and construct jointly informative observations",
            "workshop": {"uncertainty": "Can distinct admitted checks jointly identify a latent continuity fault?",
                         "routes": [probe.name for probe in case.available],
                         "sources": [{"title": "Pinned mandate and advisory public evidence inventory"}],
                         "case_ids": [case.identity]},
            "artifacts": {"diagnostic-program": {"sha256": candidate}},
            "verification": {"checks": [{"passed": True}]}, "spec": {"inherited_capability": authority},
        }, {"status": "awaiting-independent-review"}, [])
        for node in graph["nodes"]:
            node["title"] = node["title"].replace(" · ", " | ")
        qualification.update(status="quarantined", candidate=candidate, selected=case.identity,
                             metrics=result["metrics"], graph=retain(state / "composition-graphs", graph))
        break
    else:
        qualification["status"] = "no-qualified-diagnostic"
    qualification["end_to_end"] = {"cpu_ns": process_time_ns() - cpu, "wall_ns": perf_counter_ns() - wall}
    return qualification


def retain_method(state, intake, pin, inventory, inventory_pin, frontier, candidate, receipt):
    checked = retained(state / "composition-reviews", receipt)
    fresh = reviewer.review(state, intake, pin, inventory, inventory_pin, candidate)
    if fresh != {**checked, "review_receipt": receipt}:
        raise ValueError("the independently retained review differs from this composed diagnostic")
    conditions = scope(frontier)
    identifier = frontier.retention.store(state / "composition-flywheel", {
        "instrument": {"path": INSTRUMENT, "sha256": conditions["instrument"]},
        "applicability": {"schema_version": 1, "conditions": conditions,
                          "assumptions": ["The reviewed finite model defines deterministic read-only observations."],
                          "uncertainty": "Every new mandate and output requires independent review.", "failures": []},
        "generative_operator": {"language": "finite-compound-diagnostic", "program": METHOD},
        "provenance": {"upstream": frontier.provenance()},
        "verification": {"status": "verified-in-scope", "receipt_sha256": receipt},
        "costs": {"authority": "advisory"}, "exposure": [], "supersedes": [],
    })
    stamp = {"id": identifier, "scope": conditions, "review": receipt,
             "workloads": [case.workload for case in reviewer.read_intake(intake, pin)], **reviewer.NO_AUTHORITY}
    return {**stamp, "capability_receipt": retain(state / "composition-capabilities", stamp)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--intake", type=Path, required=True)
    parser.add_argument("--intake-sha256", required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--inventory-sha256", required=True)
    parser.add_argument("--frontier-source", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("discover")
    build.add_argument("--arm", choices=("screened", "exact", "single"), default="screened")
    build.add_argument("--inherited-capability")
    keep = commands.add_parser("retain")
    keep.add_argument("--candidate", required=True)
    keep.add_argument("--review", required=True)
    args = parser.parse_args(argv)
    if args.command == "discover" and args.inherited_capability and args.arm != "screened":
        parser.error("the retained mechanism belongs to the screened construction arm")
    try:
        source = connect(args.frontier_source)
        common = (args.state, args.intake, args.intake_sha256, args.inventory, args.inventory_sha256, source)
        if args.command == "discover":
            output = discover(*common, arm=args.arm, inherited=args.inherited_capability)
        else:
            output = retain_method(*common, args.candidate, args.review)
    except (ValueError, OSError) as error:
        parser.exit(1, f"composed discovery: {error}\n")
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
