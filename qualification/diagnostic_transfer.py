"""Propose and review an advisory diagnostic optimization on a committed fresh intake."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cryptogenesis import diagnostic_review as reviewer
from cryptogenesis.codec import canonical
from cryptogenesis.research_storage import HEX, read_bounded, retain, retained, sha256

from . import defensive_discovery as discovery


PLAN = "cryptogenesis.diagnostic-transfer-plan.v1"
PROPOSAL = "cryptogenesis.diagnostic-transfer-proposal.v1"
REVIEW = "cryptogenesis.diagnostic-transfer-review.v1"
METHOD = "screen-equivalent-binary-partitions-at-least-cost"
BASELINE = "screen-zero-potential"


def _pin(value):
    if type(value) is not str or HEX.fullmatch(value) is None:
        raise ValueError("a lowercase SHA-256 commitment is required")
    return value


def _scope():
    paths = (Path(__file__), Path(discovery.__file__))
    return {**reviewer._verifier_identity(), **{path.name: sha256(read_bounded(path, reviewer.BYTE_LIMIT))
                                               for path in paths}}


def _observable_signature(model):
    """Identify reused observable profiles conservatively, regardless of names."""
    def probe_summary(probe):
        first, second = model.split(model.full, probe)
        return [probe.units, sorted([[side.bit_count(), (side & model.truth).bit_count()]
                                     for side in (first, second)])]

    body = {"worlds": model.worlds, "supported": model.truth.bit_count(), "budget": model.case.budget,
            "installed": sorted(map(probe_summary, model.case.installed)),
            "available": sorted(map(probe_summary, model.case.available))}
    return sha256(canonical(body))


def freeze(state, development, development_sha256, fresh_sha256):
    if _pin(fresh_sha256) == _pin(development_sha256):
        raise ValueError("the fresh intake must have a different commitment")
    cases = reviewer.read_intake(development, development_sha256)
    record = {
        "schema": PLAN, "method": METHOD, "baseline": BASELINE, "scope": _scope(),
        "development_sha256": development_sha256, "fresh_sha256": fresh_sha256,
        "development_cases": sorted(case.identity for case in cases),
        "development_observables": sorted({_observable_signature(discovery.FaultWorlds(case)) for case in cases}),
        **reviewer.NO_AUTHORITY,
    }
    return {**record, "plan_receipt": retain(Path(state) / "diagnostic-transfer-plans", record)}


def _fresh_models(state, plan_receipt, fresh):
    state = Path(state).resolve()
    if Path(fresh).resolve().is_relative_to(state):
        raise ValueError("review intake belongs outside candidate state")
    plan = retained(state / "diagnostic-transfer-plans", _pin(plan_receipt))
    if (not reviewer._fields(plan, "schema", "method", "baseline", "scope", "development_sha256", "fresh_sha256",
                             "development_cases", "development_observables", *reviewer.NO_AUTHORITY)
            or plan["schema"] != PLAN or plan["method"] != METHOD or plan["baseline"] != BASELINE
            or plan["scope"] != _scope() or any(plan[key] is not flag for key, flag in reviewer.NO_AUTHORITY.items())):
        raise ValueError("trial plan differs from the approved advisory method and verifier")
    if any(type(plan[key]) is not list or not 1 <= len(plan[key]) <= 8
           for key in ("development_cases", "development_observables")):
        raise ValueError("invalid retained development scope")
    if not all(reviewer._named(value) for value in plan["development_cases"]):
        raise ValueError("invalid retained development identities")
    for observable in plan["development_observables"]:
        _pin(observable)
    _pin(plan["development_sha256"])
    if plan["development_sha256"] == plan["fresh_sha256"]:
        raise ValueError("the fresh intake must have a different commitment")
    cases = reviewer.read_intake(fresh, plan["fresh_sha256"])
    models = tuple(discovery.FaultWorlds(case) for case in cases)
    seen = set(plan["development_observables"])
    for model in models:
        observable = _observable_signature(model)
        if model.case.identity in plan["development_cases"] or observable in seen:
            raise ValueError("fresh intake reuses a case identity or observable workload profile")
        seen.add(observable)
    return plan, models


def _portfolio(model, *, combined):
    """Each representative is at least as informative and no more costly."""
    probes = sorted((probe for probe in model.case.available
                     if probe.units <= model.case.budget and model.potential(probe)),
                    key=lambda probe: (probe.units, probe.name))
    selected, removed, by_partition = [], {}, {}
    for probe in probes:
        outcomes = model.probes[probe.name]
        partition = min(outcomes, model.full ^ outcomes)
        if combined and partition in by_partition:
            removed[probe.name] = by_partition[partition]
        else:
            selected.append(probe)
            by_partition[partition] = probe.name
    return selected, removed


def _winner(model, selected):
    winner = None
    for probe in selected:
        measured = discovery.measure(model, probe)
        if measured["metrics"]["resolved_ambiguous_worlds"] == 0:
            continue
        choice = {"probe": probe.name, "program": measured["program"], "metrics": measured["metrics"]}
        if winner is None or discovery._result_score(choice) > discovery._result_score(winner):
            winner = choice
    return winner


def propose(state, plan_receipt, fresh):
    plan, models = _fresh_models(state, plan_receipt, fresh)
    cases = []
    for model in models:
        selected, removed = _portfolio(model, combined=True)
        cases.append({"case": model.case.identity, "evaluations": len(selected), "equivalent_probes": removed,
                      "winner": _winner(model, selected)})
    proposal = {"schema": PROPOSAL, "plan": plan_receipt, "fresh_sha256": plan["fresh_sha256"],
                "cases": cases, **reviewer.NO_AUTHORITY}
    return {**proposal, "proposal_receipt": retain(Path(state) / "diagnostic-transfer-proposals", proposal)}


def verify(state, plan_receipt, fresh, proposal_receipt):
    """Recheck all programs and the prior method with the same inputs and budget."""
    plan, models = _fresh_models(state, plan_receipt, fresh)
    root = Path(state)
    proposal = retained(root / "diagnostic-transfer-proposals", _pin(proposal_receipt))
    if (not reviewer._fields(proposal, "schema", "plan", "fresh_sha256", "cases", *reviewer.NO_AUTHORITY)
            or proposal["schema"] != PROPOSAL or proposal["plan"] != plan_receipt
            or proposal["fresh_sha256"] != plan["fresh_sha256"] or type(proposal["cases"]) is not list
            or len(proposal["cases"]) != len(models)
            or any(proposal[key] is not flag for key, flag in reviewer.NO_AUTHORITY.items())):
        raise ValueError("proposal differs from the committed advisory trial")
    scopes = []
    for model, row in zip(models, proposal["cases"], strict=True):
        selected, removed = _portfolio(model, combined=True)
        if (not reviewer._fields(row, "case", "evaluations", "equivalent_probes", "winner")
                or row["case"] != model.case.identity or type(row["evaluations"]) is not int
                or row["evaluations"] != len(selected) or row["equivalent_probes"] != removed):
            raise ValueError("proposal does not match the comparable probe portfolio")
        chosen = row["winner"]
        if chosen is not None:
            if not reviewer._fields(chosen, "probe", "program", "metrics"):
                raise ValueError("proposal contains an invalid diagnostic program")
            probe = next((probe for probe in selected if probe.name == chosen["probe"]), None)
            if probe is None or reviewer.qualification_metrics(model.case, probe, chosen["program"]) != chosen["metrics"]:
                raise ValueError("proposal gives a different independently recomputed diagnostic result")
        baseline, _ = _portfolio(model, combined=False)
        reference = _winner(model, baseline)
        actual_score = discovery._result_score(chosen) if chosen is not None else None
        matched = actual_score == (discovery._result_score(reference) if reference is not None else None)
        scopes.append({"case": model.case.identity, "matched_quality": matched,
                       "baseline_evaluations": len(baseline), "proposed_evaluations": len(selected),
                       "equivalent_probes": removed, "verified_result": chosen})
    baseline_cost = sum(case["baseline_evaluations"] for case in scopes)
    proposed_cost = sum(case["proposed_evaluations"] for case in scopes)
    parity = all(case["matched_quality"] for case in scopes)
    decision = ("reviewed-research-improvement" if proposed_cost < baseline_cost else "no-improvement"
                ) if parity else "failed-parity"
    record = {"schema": REVIEW, "plan": plan_receipt, "proposal": proposal_receipt,
              "fresh_sha256": plan["fresh_sha256"], "cases": scopes, "disposition": decision,
              "baseline_evaluations": baseline_cost, "proposed_evaluations": proposed_cost,
              **reviewer.NO_AUTHORITY}
    return {**record, "review_receipt": retain(root / "diagnostic-transfer-reviews", record)}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commit = commands.add_parser("freeze")
    commit.add_argument("--development", required=True, type=Path)
    commit.add_argument("--development-sha256", required=True)
    commit.add_argument("--fresh-sha256", required=True)
    for name in ("propose", "verify"):
        phase = commands.add_parser(name)
        phase.add_argument("--plan", required=True)
        phase.add_argument("--fresh", required=True, type=Path)
        if name == "verify":
            phase.add_argument("--proposal", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "freeze":
            result = freeze(args.state, args.development, args.development_sha256, args.fresh_sha256)
        elif args.command == "propose":
            result = propose(args.state, args.plan, args.fresh)
        else:
            result = verify(args.state, args.plan, args.fresh, args.proposal)
    except (ValueError, OSError) as error:
        parser.exit(1, f"diagnostic transfer: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
