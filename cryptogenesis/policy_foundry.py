"""Synthesize and compare defensive policies for a finite reserve-enrollment model."""

from __future__ import annotations

import argparse
from itertools import combinations

from .ledger import PQ_ONLY_LAUNCH_PROFILE
from .node import NodeError
from .sovereign_portfolio import HASH, LATTICE
from .threat_graph import INCIDENTS, archive_arguments, load_graph, write_report


RESERVE = "hypothetical-independent-reserve"
FLOOR = 2


def evaluate(clauses, compromised, available):
    return {
        "safe_under_incident": not any(term <= compromised for term in clauses),
        "authorized_clean_combination_available": any(term <= available for term in clauses),
    }


def threshold_terms(families, threshold):
    return tuple(frozenset(items) for items in combinations(sorted(families), threshold))


def synthesize(families, threshold, threats):
    """Return the most permissive monotone policy meeting the modeled safety floor.

    A term contained in an admitted compromise set is unsafe. Larger safe
    terms remain available where a smaller term cannot meet that rule.
    """
    terms = []
    for size in range(threshold, len(families) + 1):
        for term in threshold_terms(families, size):
            if any(term <= compromised for compromised in threats):
                continue
            if not any(known <= term for known in terms):
                terms.append(term)
    return tuple(terms)


def describe(clauses, families, cases):
    return {
        "minimum_authorized_combinations": [sorted(term) for term in clauses],
        "incident_results": {name: evaluate(clauses, compromised, families - compromised - unavailable)
                             for name, compromised, unavailable in cases},
    }


def reserve_profile(*, shared_assumption):
    families = frozenset((LATTICE, HASH, RESERVE))
    no_fault = frozenset()
    single_failures = [(f"loss:{family}", frozenset({family}), no_fault) for family in sorted(families)]
    shared_failure = ("shared-lattice-and-reserve-assumption", frozenset({LATTICE, RESERVE}), no_fault)
    cases = [("healthy", no_fault, no_fault), *single_failures]
    if shared_assumption:
        cases.append(shared_failure)
    threats = tuple(compromised for _, compromised, _ in cases)
    simple = threshold_terms(families, FLOOR)
    distinct_groups = tuple(term for term in simple if not shared_assumption or term != shared_failure[1])
    inferred = synthesize(families, FLOOR, threats)
    comparators = {"flat-two-of-three": simple, "two-assumption-groups": distinct_groups, "all-three": (families,)}
    rows = {name: describe(terms, families, cases) for name, terms in comparators.items()}
    rows["synthesized"] = describe(inferred, families, cases)
    one_loss_ok = all(evaluate(inferred, failed, families - failed) == {
        "safe_under_incident": True, "authorized_clean_combination_available": True,
    } for _, failed, _ in single_failures)
    continued = {}
    for _, failed, _ in single_failures:
        survivors = families - failed
        reduced = tuple(term for term in inferred if term <= survivors)
        continued[next(iter(failed))] = {
            "remaining_clean_families": sorted(survivors), "model_authorization_available": bool(reduced),
            "can_tolerate_each_further_single_family_loss": bool(reduced) and all(
                any(term <= survivors - {another} for term in reduced) for another in survivors
            ),
        }
    return {
        "admitted_safety_assumptions": [sorted(case) for case in threats if case],
        "comparators": rows, "one_family_loss_coverage": one_loss_ok,
        "recovery_after_single_loss": continued,
        "shared_signing_service_outage": evaluate(inferred, no_fault, no_fault),
        "binding_obstruction": (
            {"loss_requiring_this_combination": HASH, "required_surviving_combination": sorted(shared_failure[1]),
             "same_combination_excluded_by": shared_failure[0]} if shared_assumption else None
        ),
        "equivalent_simpler_policy": "two-assumption-groups" if inferred == distinct_groups else None,
    }


def qualify(graph):
    names = ("healthy", "correlated-classical-compromise", "module-lattice-compromise", "hash-signature-compromise",
             "shared-signing-service-unavailable", "shared-verifier-integrity-unknown")
    actual = {name: graph.assess(INCIDENTS[name]) for name in names}
    exact_pair = graph.launch_profile == PQ_ONLY_LAUNCH_PROFILE
    return {
        "schema": "cryptogenesis.policy-foundry.v1", "chain_id": graph.chain_id, "tip": graph.tip,
        "height": graph.height, "decision": "retain-certified-policy",
        "actual_certified_enrollments": actual, "native_retirements": graph.retirement_rules,
        "actual_pq_pair_profile_applicable": exact_pair,
        "deployment_candidate": None,
        "design_profiles": {
            "qualified-independent-reserve-assumed": reserve_profile(shared_assumption=False),
            "reserve-shares-lattice-assumption": reserve_profile(shared_assumption=True),
        },
        "migration": {
            "authorized_by_report": False,
            "available_in_current_pq_only_genesis": False if exact_pair else None,
            "necessary_conditions": [
                "An independently qualified reserve and a separate valueless protocol profile that permits it.",
                "Authenticated reserve enrollment for every affected spending, recovery and validator policy before an incident.",
                "An authorized activation and migration path with new-key possession proofs and compatible durable finality.",
                "A separate replacement and reenrollment step to restore defense redundancy after losing a family.",
            ],
            "additional_role_enrollments_in_scoped_pq_pair_model": len(graph.enrollments) if exact_pair else None,
        },
        "scope": [
            "Design comparisons use synthetic credentials, a fixed two-family floor, and a matched incident universe per profile.",
            "Qualified-independent is a premise for a hypothetical reserve, not evidence about any candidate algorithm.",
            "The foundry produces availability and authority bounds. It does not sign, admit a reserve, or change consensus.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    archive_arguments(parser)
    args = parser.parse_args(argv)
    try:
        write_report(qualify(load_graph(args.archive, args.account, args.chain_id, args.tip)), args.output)
    except (OSError, ValueError, NodeError) as error:
        parser.exit(1, f"policy foundry: {error}\n")


if __name__ == "__main__":
    main()
