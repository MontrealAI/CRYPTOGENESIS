"""Replay the retained inventor and execute a model-authored passive policy."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from time import perf_counter_ns

from cryptogenesis.frontier_adapter import connect
from cryptogenesis.research_storage import retain, retained

from . import fixtures, followup_fixtures
from .review import controls, review
from .study import CAPABILITY, SOURCE, construct, summarize

MONOTONE = {"assumption": "monotone", "search": "exhaustive", "acquisition": "contingent"}
SPECIALIST = {"assumption": "conjunction", "search": "exhaustive", "acquisition": "contingent"}
PROPOSALS = Path(__file__).with_name("successor-nominations.json")


def batch(dossiers, methods, root, label):
    public = [task for task, _ in dossiers]
    start = perf_counter_ns()
    with ThreadPoolExecutor(max_workers=len(methods)) as executor:
        waiting = {name: executor.submit(construct, public, method, nominations, policy=policy)
                   for name, (method, nominations, policy) in methods.items()}
        pending = {name: waiting[name].result() for name in methods}
    identities = {name: resource for name, (_, resource) in pending.items()}
    frozen = retain(root / "records", {"study": label, "constructors": identities})
    start_review = perf_counter_ns()
    arms, data = {}, {}
    for name, (programs, _) in pending.items():
        cases = [review(task, program, blind)
                 for program, (task, blind) in zip(programs, dossiers, strict=True)]
        arms[name] = summarize(cases)
        data[name] = {"programs": programs, "cells": cases}
    report = {"arms": arms, "costs": identities, "freeze_receipt": frozen,
              "controller_wall_ns": perf_counter_ns() - start_review,
              "whole_wall_ns": perf_counter_ns() - start}
    return report, data


def run(frontier_source, previous, out):
    primary, source_seal = fixtures.prepare()
    transfer, transfer_seal = followup_fixtures.prepare()
    old_proposals = json.loads(Path(__file__).with_name("model-nominations.json").read_bytes())
    proposal_bytes = PROPOSALS.read_bytes()
    proposed = json.loads(proposal_bytes)
    prior = json.loads((previous / "qualification.json").read_bytes())
    frontier = connect(frontier_source)
    primary_scope = {**CAPABILITY, "fixture_sha256": source_seal["fixtures_sha256"]}
    selected = frontier.retention.retrieve(previous / "flywheel",
                                           {"schema_version": 1, "conditions": primary_scope}, fixtures.ROOT)
    eligible = [row["record"] for row in selected["records"] if row["id"] == prior["retained_method"]]
    if len(eligible) != 1 or fixtures.serialize(prior["fixture"]) != fixtures.serialize(source_seal):
        raise ValueError("no qualified retained predecessor for the committed source study")
    record, = eligible
    verification = retained(previous / "records", record["verification"]["receipt_sha256"])
    if verification["rows"] != prior["arms"] or verification["production_authority"] is not False:
        raise ValueError("retained predecessor is not bound to the protected measurement")
    predecessor = record["generative_operator"]["program"]["method"]
    if predecessor != "G2":
        raise ValueError("unexpected retained generation")

    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    diag, diag_raw = batch(primary, {
        "exact-monotone": ("policy", old_proposals, MONOTONE),
        "conjunctive-specialist": ("policy", old_proposals, SPECIALIST),
    }, out, "diagnostic-after-primary-outcomes")
    successor = {"structured": {"recipes": proposed["successor"]["recipes"]}}
    direct = {"structured": {"recipes": proposed["direct"]["recipes"]}}
    arms = {
        "retained-G2": (predecessor, successor, None),
        "successor": ("policy", successor, proposed["successor"]["policy"]),
        "direct-frontier": ("policy", direct, proposed["direct"]["policy"]),
        "exact-monotone": ("policy", successor, MONOTONE),
        "conjunctive-specialist": ("policy", successor, SPECIALIST),
    }
    follow, raw = batch(transfer, arms, out, "prospective-distinct-evidence-families")
    by = follow["arms"]
    changes = {
        "successor_more_complete_cells_than_predecessor_without_errors": (
            by["successor"]["complete_cells"] > by["retained-G2"]["complete_cells"]
            and by["successor"]["errors"] == 0),
        "successor_more_complete_cells_than_exact_without_errors": (
            by["successor"]["complete_cells"] > max(by[name]["complete_cells"]
                                                   for name in ("exact-monotone", "conjunctive-specialist"))
            and by["successor"]["errors"] == 0),
        "autonomous_recursive_improvement_established": False,
    }
    contract_controls = controls(next(task for task, _ in transfer if task["profile"] == "delayed"))
    receipt = retain(out / "records", {
        "primary": diag, "transfer": follow, "policy_sha256": fixtures.digest(proposal_bytes),
        "predecessor": prior["retained_method"], "research_disposition": changes,
    })
    scope = {**CAPABILITY, "fixture_sha256": transfer_seal["fixtures_sha256"]}
    failed_transfer = None
    if by["retained-G2"]["errors"]:
        failure_record = {
            "instrument": {"path": str(SOURCE.relative_to(fixtures.ROOT)),
                           "sha256": fixtures.digest(SOURCE.read_bytes())},
            "applicability": {"schema_version": 1, "conditions": scope, "assumptions": [],
                              "uncertainty": "The first fixture seal and the transfer seal describe distinct claims.",
                              "failures": [{"conditions": scope,
                                            "reason": "Definitive verdicts disagreed with protected transfer labels."}]},
            "generative_operator": {"language": "PassiveEvidencePlanner", "program": {"method": "G2"}},
            "provenance": frontier.provenance(),
            "verification": {"status": "failed", "receipt_sha256": receipt},
            "costs": follow["costs"]["retained-G2"]["constructor"], "exposure": [],
            "supersedes": [],
        }
        failed_transfer = frontier.retention.store(out / "flywheel", failure_record)
        reviewed = frontier.retention.retrieve(out / "flywheel", {"schema_version": 1, "conditions": scope},
                                               fixtures.ROOT)
        if not any(row["id"] == failed_transfer for row in reviewed["failures"]):
            raise ValueError("negative transfer record was not enforced during retrieval")
    report = {
        "schema": "cryptogenesis.autogenesis-rsi-transfer.v1",
        "diagnostic_reanalysis": diag, "prospective_transfer": follow,
        "transfer_fixture": transfer_seal, "policy_sha256": fixtures.digest(proposal_bytes),
        "prior_method": prior["retained_method"], "review_receipt": receipt,
        "failed_transfer_record": failed_transfer,
        "policy": {"successor": proposed["successor"]["policy"], "direct": proposed["direct"]["policy"]},
        "hypotheses": changes, "negative_controls": contract_controls, "production_authority": False,
    }
    (out / "qualification.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    (out / "replay.json").write_bytes(fixtures.serialize({"diagnostic": diag_raw, "transfer": raw}))
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--frontier-source", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.frontier_source, args.previous, args.output)
    print(args.output / "qualification.json")


if __name__ == "__main__":
    main()
