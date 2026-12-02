"""Run Frontier Event 001 and a distinct successor on signed valueless history."""

import argparse
from pathlib import Path

from cryptogenesis import dependency_review, threat_graph
from cryptogenesis.archive import verify_archive
from cryptogenesis.node import NodeError
from cryptogenesis.policy_foundry import qualify
from cryptogenesis.research_storage import retain, retained, sha256
from cryptogenesis.sovereign_portfolio import LATTICE
from cryptogenesis.wallet import read_json


ARTIFACT_COMMIT = "487d55985d80f85f6b749248c513ec43eae38336"
PAPERS = (
    ("structured-lattice asymptotics", "7b71950d47bea41760b3e32908c7f90f470074d2d8e289c5daec01c139559b22"),
    ("search-problem reductions", "98374475fc7853a167716b524bef3ac093ca60a5c93b27e9af8b3974aaa78eb3"),
    ("duality and low-noise equivalence", "e298dbf0ffcf6e514ae50ce96c83328e39e51865a25ec0fcac770d8b5367f29d"),
    ("foundations for classical public-key encryption", "a3722f255c79b4c4e604e0e5ec00971e133239b9bf83c14ed4bf6beb1bb38968"),
)
SOURCES = {
    "cirg": "https://cirg.org/statements/1/",
    "fips_204": "https://csrc.nist.gov/pubs/fips/204/final",
    "anthropic_artifact": f"https://github.com/anthropics/formal-math/tree/{ARTIFACT_COMMIT}/lattices",
    "artifact_commit": ARTIFACT_COMMIT,
    "artifact_tree": "99e0a309c52d080a579c0915974a52f658759209",
    "papers": [{"subject": subject, "sha256": digest} for subject, digest in PAPERS],
    "formalizations": {"lean_version": "4.34.1", "publisher_main_statements": 132,
                       "publisher_detailed_statements": 190, "publisher_machine_model_statements": 63,
                       "independent_replay": "not-run"},
}
SCITT = "https://datatracker.ietf.org/doc/html/draft-ietf-scitt-receipts-mmr-profile-01"


def migration_readiness(current, prepared):
    early = prepared.assess(threat_graph.Incident(), spending_offline=True)["current"]
    later = current.assess(threat_graph.Incident(), spending_offline=True)["current"]
    complete_loss = current.assess(threat_graph.INCIDENTS["module-lattice-compromise"])
    alternatives = qualify(current)["design_profiles"]
    independent = alternatives["qualified-independent-reserve-assumed"]
    shared = alternatives["reserve-shares-lattice-assumption"]
    return {
        "prepared_recovery_checkpoint": {"height": prepared.height, "tip": prepared.tip},
        "spending_custody_unavailable": {
            "prepared_path_and_quorum_available": early["clean_prepared_recovery_and_quorum_available"],
            "spending_path_unavailable": not early["clean_spend_and_quorum_available"],
            "prepared_credentials_consumed_by_certified_migration": later["prepared_recovery"] is None,
        },
        "modeled_module_lattice_loss": {
            "native_retirement_admissible": complete_loss["one_family_retirement"][LATTICE]["native_admissible"],
            "clean_quorum_available": complete_loss["current"]["clean_governance_quorum_available"],
            "all_accounts_within_ownership_bound": complete_loss["current"]["scoped_accounts_outside_ownership_bound"] == 0,
        },
        "future_designs": {
            "scope": "finite synthetic policy model",
            "independent_enrolled_reserve_continues_after_one_loss": independent["one_family_loss_coverage"],
            "can_withstand_a_further_loss_without_replacement": all(
                row["can_tolerate_each_further_single_family_loss"] for row in independent["recovery_after_single_loss"].values()
            ),
            "lattice_correlated_reserve_continues_after_every_single_loss": shared["one_family_loss_coverage"],
            "correlated_design_obstruction": shared["binding_obstruction"],
        },
    }


def rejects_stale_terminal_expectation(archive, chain_id, early_tip):
    try:
        verify_archive(archive, expected_chain_id=chain_id, expected_tip=early_tip)
    except NodeError as error:
        if "trusted final checkpoint" not in str(error):
            raise
        return True
    return False


def run(directory, output):
    public = directory / "public"
    fixture = read_json(public / "report.json")
    if fixture.get("schema") != "cryptogenesis.pq-only-launch-evidence.v1" or fixture.get("result") != "passed":
        raise ValueError("supply a completed valueless PQ-only qualification directory")
    archive = public / "ledger.jsonl"
    chain_id, tip = fixture["chain_id"], fixture["tip"]
    current = threat_graph.load_graph(archive, "alice", chain_id, tip)
    prepared = threat_graph.load_graph(archive, "alice", chain_id, tip, height=4)
    readiness = migration_readiness(current, prepared)
    recovery = readiness["spending_custody_unavailable"]
    loss = readiness["modeled_module_lattice_loss"]

    store = output / "retained"
    instrument = {"schema": "cryptogenesis.dependency-review-instrument.v1",
                  "module": dependency_review.__name__,
                  "source_sha256": sha256(Path(dependency_review.__file__).read_bytes()),
                  "graph_source_sha256": sha256(Path(threat_graph.__file__).read_bytes()),
                  "authority": "advisory"}
    primary_scope = dependency_review.scope(current, (threat_graph.MODULE_STRUCTURE,))
    method_receipt = retain(store, instrument)
    event = {
        "schema": "cryptogenesis.frontier-event-assessment.v1", "id": "frontier-event-001", "sources": SOURCES,
        "dependency": threat_graph.MODULE_STRUCTURE, "impact": primary_scope,
        "risk_classification": "asymptotic-structured-lattice-research-watch",
        "production_action": "retain-approved-defenses", "migration_readiness": readiness,
        "instrument_receipt": method_receipt,
    }
    event_receipt = retain(store, event)
    if retained(store, method_receipt) != instrument:
        raise ValueError("the retained instrument identity failed verification")
    successor_scope = dependency_review.scope(current, (threat_graph.CHECKPOINT,))
    # The independently stated, source-specific checklist has the same inputs.
    conventional = {"enrollments_for_review": [], "active_signature_suites_for_review": [],
                    "historical_assurance_for_review": True}
    stale_tip_rejected = rejects_stale_terminal_expectation(archive, chain_id, prepared.tip)
    successor = {
        "id": "scitt-mmr-checkpoint-assurance", "source": SCITT, "source_status": "active-internet-draft",
        "dependency": threat_graph.CHECKPOINT, "impact": successor_scope,
        "conventional_direct_review": conventional, "decisions_agree": successor_scope == conventional,
        "comparison_metric": "agreement about affected signing enrollments and historical assurance",
        "incumbent_rejects_nonterminal_pin": stale_tip_rejected,
        "decision": "retain-independent-witness-pinning-and-evaluate-transparency-as-complement",
        "retained_parent_event": event_receipt, "retained_instrument": method_receipt,
        "tested": "source-to-dependency routing and incumbent exact terminal trust",
        "implementation_advantage": "not-demonstrated",
    }
    checks = {
        "lattice_signal_routes_to_the_deployed_lattice_suite": (
            primary_scope["active_signature_suites_for_review"] == ["ml-dsa-65"]
            and not primary_scope["historical_assurance_for_review"]
        ),
        "prepared_recovery_matches_certified_migration_history": all(value is True for value in recovery.values()),
        "complete_modeled_lattice_loss_has_no_clean_native_migration": (
            not loss["native_retirement_admissible"] and not loss["clean_quorum_available"]
            and loss["all_accounts_within_ownership_bound"]
        ),
        "retained_routing_on_distinct_successor_matches_conventional_review": (
            successor["decisions_agree"] and not successor_scope["enrollments_for_review"]
        ),
        "existing_verifier_checks_the_trusted_terminal_commitment": stale_tip_rejected,
    }
    report = {
        "schema": "cryptogenesis.frontier-event-campaign.v1",
        "archive": {"chain_id": chain_id, "tip": tip, "height": current.height, "scope": "disposable PQ-only"},
        "anticipate": SOURCES, "invent": {"instrument": instrument, "policies": readiness["future_designs"]},
        "verify": {"checks": checks, "migration_readiness": readiness},
        "evolve": {"decision": event["production_action"], "event_receipt": event_receipt, "lattice_impact": primary_scope},
        "compound": {"successor": successor, "successor_receipt": retain(store, successor)},
        "passed": all(checks.values()),
    }
    threat_graph.write_report(report, output / "campaign.json")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pq-directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    result = run(args.pq_directory, args.output)
    threat_graph.write_report(result, None)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
