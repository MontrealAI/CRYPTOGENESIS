"""Enumerate capability-based safety and trusted signing availability."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path

from .regenesis_model import quorum_bound

EDWARDS = "elliptic-curve"
RSA = "integer-factorization"
LATTICE = "lattice"
HASH = "hash-based"
POST_QUANTUM = frozenset((LATTICE, HASH))
SHOR = frozenset((EDWARDS, RSA))


def evaluate(families, threshold, compromised=(), unavailable=()):
    """Separate cryptographic capture from operational failure in one policy."""
    active = frozenset(families)
    if not 1 <= threshold <= len(active):
        raise ValueError("threshold must fit the eligible policy")
    abusive = active.intersection(compromised)
    trusted = active.difference(abusive, unavailable)
    return {
        "eligible_families": sorted(active),
        "threshold": threshold,
        "compromised_eligible": sorted(abusive),
        "unavailable_eligible": sorted(active.intersection(unavailable)),
        "trusted_available": sorted(trusted),
        "threshold_compromised": len(abusive) >= threshold,
        "trusted_threshold_available": len(trusted) >= threshold,
        "remaining_loss_margin": max(0, len(trusted) - threshold),
    }


def run():
    genesis = POST_QUANTUM | {EDWARDS}
    restored_classical = POST_QUANTUM | {RSA}
    rows = {
        "genesis_shor": evaluate(genesis, 2, SHOR),
        "classical_reserve_shor": evaluate(restored_classical, 2, SHOR),
        "both_classical_families_wrongly_eligible": evaluate(genesis | {RSA}, 2, SHOR),
        "two_post_quantum_families": evaluate(POST_QUANTUM, 2, SHOR),
        "three_of_three_with_shor_exposure": evaluate(restored_classical, 3, SHOR),
        "hypothetical_independent_pq_reserve": evaluate(POST_QUANTUM | {"qualified-pq-reserve"}, 2, SHOR, [LATTICE]),
    }
    for disabled in sorted(POST_QUANTUM):
        survivor = POST_QUANTUM - {disabled}
        rows[f"shor_plus_{disabled}_unavailability"] = evaluate(restored_classical, 2, SHOR, [disabled])
        rows[f"after_rsa_retirement_plus_{disabled}_unavailability"] = evaluate(POST_QUANTUM, 2, SHOR, [disabled])
        rows[f"after_prior_{disabled}_retirement"] = evaluate(survivor | {RSA}, 2, SHOR)
        rows[f"remaining_pq_cryptographic_break_after_prior_{disabled}_retirement"] = evaluate(
            survivor | {RSA}, 2, SHOR | survivor,
        )
        rows[f"pq_cryptographic_break_while_rsa_eligible_{disabled}"] = evaluate(
            restored_classical, 2, SHOR | {disabled},
        )

    scenarios = [(capability, subset) for capability in (SHOR, frozenset())
                 for count in range(len(POST_QUANTUM) + 1) for subset in combinations(sorted(POST_QUANTUM), count)]
    counts = [evaluate(restored_classical, 2, capability, unavailable) for capability, unavailable in scenarios]
    quorums = [quorum_bound(4, 3, 1), quorum_bound(7, 5, 2)]
    checks = {
        "one_shor_class_capability_reaches_two_only_when_both_classical_families_are_eligible": (
            rows["both_classical_families_wrongly_eligible"]["threshold_compromised"]
            and all(not row["threshold_compromised"] for row in counts)
            and not rows["genesis_shor"]["threshold_compromised"]
        ),
        "two_intact_pq_families_keep_the_threshold_and_have_zero_remaining_loss_margin": all(
            rows[key]["trusted_threshold_available"] and rows[key]["remaining_loss_margin"] == 0
            for key in ("genesis_shor", "classical_reserve_shor", "two_post_quantum_families")
        ),
        "pq_unavailability_after_shor_loses_liveness_without_authorizing_a_threshold": all(
            not rows[f"shor_plus_{family}_unavailability"]["trusted_threshold_available"]
            and not rows[f"shor_plus_{family}_unavailability"]["threshold_compromised"]
            and not rows[f"after_rsa_retirement_plus_{family}_unavailability"]["trusted_threshold_available"]
            for family in POST_QUANTUM
        ),
        "pq_break_before_rsa_retirement_crosses_the_claimed_safety_boundary": all(
            rows[f"pq_cryptographic_break_while_rsa_eligible_{family}"]["threshold_compromised"]
            and rows[f"remaining_pq_cryptographic_break_after_prior_{family}_retirement"]["threshold_compromised"]
            for family in POST_QUANTUM
        ),
        "quorum_intersection_is_conditional_on_honest_durable_locks": all(
            row["safety_bound_met"] for row in quorums
        ),
    }
    return {
        "schema": "cryptogenesis.sovereign-portfolio.v1",
        "scope": "bounded capability and availability model; no cryptanalysis or cryptographic qualification",
        "capability": {"shor_class": sorted(SHOR), "intact_pq": sorted(POST_QUANTUM)},
        "portfolio_scenarios": rows, "availability_enumerations": len(counts),
        "quorum_bounds": quorums, "checks": checks, "passed": all(checks.values()),
        "qualified_additional_post_quantum_family": False,
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    result = run()
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
