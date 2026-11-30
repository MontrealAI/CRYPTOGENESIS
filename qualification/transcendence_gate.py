"""Evaluate the new defense instruments against a disposable certified PQ-only run."""

import argparse
from pathlib import Path

from cryptogenesis.ledger import PQ_ONLY_LAUNCH_PROFILE
from cryptogenesis.policy_foundry import qualify
from cryptogenesis.round_handover import run_model
from cryptogenesis.threat_graph import load_graph, write_report
from cryptogenesis.wallet import read_json


def run(directory, output):
    public = directory / "public"
    fixture = read_json(public / "report.json")
    if fixture.get("schema") != "cryptogenesis.pq-only-launch-evidence.v1" or fixture.get("result") != "passed":
        raise ValueError("supply a completed valueless PQ-only qualification directory")
    compiled = load_graph(public / "ledger.jsonl", "alice", fixture["chain_id"], fixture["tip"])
    if compiled.launch_profile != PQ_ONLY_LAUNCH_PROFILE or compiled.height != fixture["height"]:
        raise ValueError("the qualified archive is not the reported PQ-only fixture")

    graph = compiled.export()
    foundry = qualify(compiled)
    rounds = run_model()
    independent = foundry["design_profiles"]["qualified-independent-reserve-assumed"]
    shared = foundry["design_profiles"]["reserve-shares-lattice-assumption"]
    current = graph["incidents"]
    losses = [current[name] for name in ("module-lattice-compromise", "hash-signature-compromise")]
    checks = {
        "available_with_both_pq_families_after_modeled_classical_compromise": (
            current["correlated-classical-compromise"]["current"]["clean_spend_and_quorum_available"]
        ),
        "one_pq_family_compromise_keeps_ownership_bound_but_halts_clean_authorization": all(
            row["current"]["scoped_accounts_outside_ownership_bound"] == 0
            and not row["current"]["clean_spend_and_quorum_available"] for row in losses
        ),
        "native_pq_only_genesis_blocks_either_pq_retirement": (
            len(graph["native_retirements"]) == 2
            and all(not retirement["native_admissible"] for retirement in graph["native_retirements"].values())
        ),
        "candidate_can_continue_without_restoring_its_loss_margin": (
            independent["one_family_loss_coverage"] and all(
                not result["can_tolerate_each_further_single_family_loss"]
                for result in independent["recovery_after_single_loss"].values()
            )
        ),
        "correlation_rules_out_full_coverage_without_relaxing_safety": (
            not shared["one_family_loss_coverage"] and shared["equivalent_simpler_policy"] == "two-assumption-groups"
        ),
        "shared_signing_outage_requires_halt_and_verifier_unknown_requires_abstention": (
            current["shared-signing-service-unavailable"]["current"]["available_validator_count"] == 0
            and current["shared-verifier-integrity-unknown"]["status"] == "outside-verified-model"
        ),
        "bounded_round_handover_qualification": rounds["passed"],
    }
    report = {"schema": "cryptogenesis.transcendence-first-qualification.v1", "chain_id": compiled.chain_id,
              "tip": compiled.tip, "height": compiled.height, "public_fixture": "disposable PQ-only",
              "nodes": len(graph["nodes"]), "enrollments": len(graph["enrollments"]),
              "incidents": len(current), "checks": checks, "passed": all(checks.values())}
    for name, data in (("threat-graph", graph), ("policy-foundry", foundry),
                       ("round-handover", rounds), ("qualification", report)):
        write_report(data, output / f"{name}.json")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pq-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="write evidence files to a new directory")
    args = parser.parse_args(argv)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = run(args.pq_directory, args.output)
    write_report(result, None)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
