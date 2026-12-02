"""Fixed verification missions for a read-only public research worker."""

from pathlib import Path

from . import historical_compat, regenesis_model, sovereign_portfolio
from .crypto import OpenSSLCrypto
from .research_storage import read_bounded, sha256


MANIFEST_SHA256 = "6f22d05cdcfdf519db2ccaa6fe85e1cfd7ee7bbec86df9610dcd6581e0dd6af7"
OBJECTIVE_MISSIONS = {
    "independent-third-pq-family": "portfolio-bounds",
    "recover-after-pq-family-loss": "portfolio-bounds",
    "verification-provider-continuity": "historical-replay",
    "independent-witness-operation": "witness-bounds",
}


def historical_replay(fixtures):
    manifest = read_bounded(fixtures / "manifest.json", historical_compat.MAX_REPORT)
    if sha256(manifest) != MANIFEST_SHA256:
        raise ValueError("historical fixture manifest differs from the reviewed pin")
    provider = OpenSSLCrypto().version
    result = historical_compat.verify_pack(fixtures)
    return {
        "manifest_sha256": MANIFEST_SHA256,
        "signature_provider": provider,
        "scope": "pinned public GENESIS and REGENESIS histories on this verifier",
        "verification": result,
        "passed": result["status"] == "passed" and result["archive_count"] == 5 and result["certified_blocks"] == 39,
    }


def witness_bounds():
    """Compare an intersection boundary with recovery from shared administration."""
    two_of_three = regenesis_model.quorum_bound(3, 2, 1)
    three_of_four = regenesis_model.quorum_bound(4, 3, 1)
    independent = ("operator-a", "operator-b", "operator-c")
    shared = ("operator-a",) * 3
    remains = {name: min(sum(domain != lost for domain in domains) for lost in domains)
               for name, domains in (("independent", independent), ("shared", shared))}
    checks = {
        "two_of_three_may_share_only_a_faulty_witness": two_of_three["minimum_honest_intersection"] == 0,
        "three_of_four_has_an_honest_intersection_with_one_fault": three_of_four["safety_bound_met"],
        "identical_thresholds_differ_in_domain_loss_availability": remains["independent"] >= 2 and remains["shared"] < 2,
    }
    return {
        "scope": "finite quorum and administrative-domain controls with illustrative assignments",
        "quorum_cases": [two_of_three, three_of_four], "minimum_available_after_one_domain_loss": remains,
        "receipt_format_compatibility_verified": False, "operator_independence_verified": False,
        "checks": checks, "passed": all(checks.values()),
    }


def run_selected(objectives, fixtures):
    selected = {}
    for objective, result in sorted(objectives.items()):
        if result["review_status"] == "reopened":
            selected.setdefault(OBJECTIVE_MISSIONS[objective], []).append(objective)
    actions = {
        "portfolio-bounds": (sovereign_portfolio.run, ()),
        "historical-replay": (historical_replay, (fixtures,)),
        "witness-bounds": (witness_bounds, ()),
    }
    results = {}
    for mission, objectives in selected.items():
        task, arguments = actions[mission]
        try:
            evidence = task(*arguments)
        except (OSError, ValueError) as error:
            results[mission] = {
                "status": "blocked", "objectives": objectives, "failure": type(error).__name__,
                "reason": "The pinned public inputs or local verifier could not be accepted.",
            }
        else:
            results[mission] = {
                "status": "passed" if evidence["passed"] else "control-failed",
                "objectives": objectives, "evidence": evidence,
            }
    return results


def evaluator_identity():
    modules = (Path(__file__), Path(historical_compat.__file__), Path(regenesis_model.__file__),
               Path(sovereign_portfolio.__file__))
    return {source.name: sha256(read_bounded(source, 128 * 1024)) for source in modules}
