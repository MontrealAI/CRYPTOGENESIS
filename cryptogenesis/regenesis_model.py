"""Enumerate quorum and portfolio bounds for the REGENESIS release profile."""

from argparse import ArgumentParser
from itertools import combinations
import json
from pathlib import Path

GENESIS = frozenset(("elliptic-curve", "lattice", "hash-based"))
RESERVE = "integer-factorization"


def subsets(items, count):
    return tuple(map(frozenset, combinations(sorted(items), count)))


def quorum_bound(size, quorum, fault_budget):
    population = frozenset(range(size))
    quorums = subsets(population, quorum)
    conforming = subsets(population, fault_budget)
    pairs = [(left, right) for left in quorums for right in quorums]
    minimum = min(len((left & right) - faulty) for left, right in pairs for faulty in conforming)
    outside = next(
        ({"left": sorted(left), "right": sorted(right), "faulty": sorted(faulty)}
         for left, right in pairs
         for faulty in subsets(population, fault_budget + 1)
         if not (left & right) - faulty),
        None,
    )
    return {
        "validators": size, "quorum": quorum, "fault_budget": fault_budget,
        "minimum_honest_intersection": minimum, "enumerations": len(pairs) * len(conforming),
        "outside_bound_witness": outside,
        "safety_bound_met": minimum >= 1 and outside is not None,
    }


def portfolio(eligible):
    return {
        "eligible": sorted(eligible),
        "authorization_threshold": 2,
        "authorized_pairs": [sorted(pair) for pair in subsets(eligible, 2)],
        "family_loss_availability": [
            {"lost": family, "still_available": len(eligible - {family}) >= 2}
            for family in sorted(eligible)
        ],
        "single_classical_family_reaches_threshold": any(
            len(fault & eligible) >= 2 for fault in subsets(eligible, 1)
        ),
    }


def run():
    quorum = [quorum_bound(4, 3, 1), quorum_bound(7, 5, 2)]
    degraded = GENESIS - {"elliptic-curve"}
    regenerated = degraded | {RESERVE}
    shared_quantum = frozenset(("elliptic-curve", RESERVE))
    rejected_mix = GENESIS | {RESERVE}
    phases = {
        "genesis": portfolio(GENESIS),
        "after_edwards_retirement": portfolio(degraded),
        "after_classical_reserve_enrollment": portfolio(regenerated),
        "after_lattice_retirement": portfolio(regenerated - {"lattice"}),
        "after_hash_family_retirement": portfolio(regenerated - {"hash-based"}),
    }
    checks = {
        "quorums_intersect_in_honest_validator_at_published_bounds": all(
            item["safety_bound_met"] for item in quorum
        ),
        "one_classical_family_cannot_authorize_in_any_phase": not any(
            item["single_classical_family_reaches_threshold"] for item in phases.values()
        ),
        "pre_enrollment_two_of_two_lose_availability_after_one_more_loss": not any(
            item["still_available"] for item in phases["after_edwards_retirement"]["family_loss_availability"]
        ),
        "after_enrollment_every_single_family_loss_keeps_two": all(
            item["still_available"]
            for item in phases["after_classical_reserve_enrollment"]["family_loss_availability"]
        ),
        "edwards_plus_rsa_would_violate_shared_quantum_failure_bound":
            len(shared_quantum & rejected_mix) == 2 and len(shared_quantum & regenerated) == 1,
    }
    return {
        "scope": "finite set model, signature unforgeability and durable validator vote locks are premises",
        "quorum": quorum, "portfolios": phases, "checks": checks,
        "passed": all(checks.values()),
        "boundaries": [
            "Quorum intersection establishes safety only with honest non-equivocation. It establishes no liveness.",
            "A portfolio calculation does not qualify an algorithm against quantum or common-mode failure.",
            "The shared-quantum witness couples Ed25519 and RSA when both are eligible.",
            "A compromised hash, entropy source, signer software, host, or key store can cross family boundaries.",
        ],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run()
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
