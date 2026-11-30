"""Exhaustive checking of a bounded, explicitly abstract security model.

This model treats distinct signature families as independent perfect
authorization mechanisms until a modeled family is completely compromised.
It neither implements cryptography nor proves the ledger implementation.
All retirement sets are assumed already authorized; transition timing,
competing transactions, and governance execution are outside this model.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations


FAMILIES = ("elliptic-curve", "lattice", "hash-based")
VALIDATORS = ("v0", "v1", "v2", "v3")


def _subsets(items):
    ordered = tuple(items)
    return tuple(frozenset(group) for size in range(len(ordered) + 1)
                 for group in combinations(ordered, size))


@dataclass(frozen=True)
class Policy:
    families: frozenset[str]
    threshold: int

    def __post_init__(self):
        if (type(self.families) is not frozenset or not self.families <= frozenset(FAMILIES)
                or not 2 <= len(self.families) <= len(FAMILIES)
                or type(self.threshold) is not int or not 2 <= self.threshold <= len(self.families)):
            raise ValueError("policy is outside the finite model")


def authorization_accepts(policy: Policy, signatures: frozenset[str], retired: frozenset[str]) -> bool:
    """Abstract verifier: registered, valid signatures count by active family.

    A family in `signatures` denotes a valid signature, not arbitrary submitted
    bytes. The caller separately restricts what an owner or attacker can produce.
    Unknown/unregistered signatures reject. Retired signatures contribute zero.
    """
    return signatures <= policy.families and sum(
        family not in retired for family in signatures
    ) >= policy.threshold


def conflicting_quorums_possible(first: frozenset[str], second: frozenset[str],
                                 byzantine: frozenset[str]) -> bool:
    """Two conflicting certificates require all shared voters to equivocate.

    Honest validators are assumed to vote for at most one proposal at a given
    height. A Byzantine validator may vote for both. Authenticated identities
    are distinct; signature forgery and identity cloning are not modeled here.
    """
    return (first & second) <= byzantine


def _check(name, predicate):
    return {"name": name, "predicate": predicate, "evaluated": 0,
            "applicable": 0, "failures": 0, "passed": True, "counterexample": None}


def _observe(check, holds, state, *, applicable=True):
    check["evaluated"] += 1
    if not applicable:
        return
    check["applicable"] += 1
    if not holds:
        check["failures"] += 1
        check["passed"] = False
        if check["counterexample"] is None:
            check["counterexample"] = state


def _case(policy, compromised, retired, lost, attacker_witness, owner_witness):
    return {
        "policy_families": sorted(policy.families), "threshold": policy.threshold,
        "compromised": sorted(compromised), "retired": sorted(retired),
        "lost_owner_keys": sorted(lost),
        "attacker_can_authorize": attacker_witness is not None,
        "owner_can_authorize": owner_witness is not None,
        "attacker_witness": None if attacker_witness is None else sorted(attacker_witness),
        "owner_witness": None if owner_witness is None else sorted(owner_witness),
    }


def run_modelcheck() -> dict:
    """Enumerate every state of the documented finite model, deterministically."""
    family_sets = _subsets(FAMILIES)
    policies = tuple(Policy(group, threshold) for group in family_sets if len(group) >= 2
                     for threshold in range(2, len(group) + 1))
    checks = {
        "attacker_characterization": _check(
            "attacker_characterization", "attacker_can_authorize iff |(P - R) intersect C| >= t"),
        "owner_characterization": _check(
            "owner_characterization", "owner_can_authorize iff |P - R - L| >= t"),
        "single_active_family_rejected": _check(
            "single_active_family_rejected", "|(P - R) intersect C| <= 1 implies not attacker_can_authorize"),
        "retired_families_do_not_help_forgery": _check(
            "retired_families_do_not_help_forgery", "attacker_can_authorize(C, R) == attacker_can_authorize(C - R, R)"),
        "retirement_cannot_increase_forgery": _check(
            "retirement_cannot_increase_forgery", "attacker_can_authorize(C, R) implies attacker_can_authorize(C, empty)"),
        "retirement_cannot_increase_availability": _check(
            "retirement_cannot_increase_availability", "owner_can_authorize(L, R) implies owner_can_authorize(L, empty)"),
        "below_threshold_fails_closed": _check(
            "below_threshold_fails_closed", "|P - R| < t implies neither actor can authorize"),
    }
    controls = {
        "two_active_family_compromises": {
            "name": "two_active_family_compromises",
            "false_claim": "A two-of-three policy survives two complete active-family compromises.",
            "found": False, "counterexample": None,
        },
        "retirement_removes_key_loss_tolerance": {
            "name": "retirement_removes_key_loss_tolerance",
            "false_claim": "Retiring one family preserves the original one-key-loss availability margin.",
            "found": False, "counterexample": None,
        },
        "second_retirement_halts_default_policy": {
            "name": "second_retirement_halts_default_policy",
            "false_claim": "A threshold-two policy remains available after two of three families retire.",
            "found": False, "counterexample": None,
        },
        "threshold_three_retirement_halts": {
            "name": "threshold_three_retirement_halts",
            "false_claim": "A threshold-three policy can keep authorizing after one family retires.",
            "found": False, "counterexample": None,
        },
    }
    states = signature_candidates = 0
    all_families = frozenset(FAMILIES)
    for policy in policies:
        for compromised in family_sets:
            for retired in family_sets:
                for lost in family_sets:
                    states += 1
                    attacker = owner = None
                    attacker_without_retirement = owner_without_retirement = None
                    attacker_without_retired_compromise = None
                    for signatures in family_sets:
                        signature_candidates += 1
                        if authorization_accepts(policy, signatures, retired):
                            if signatures <= compromised and attacker is None:
                                attacker = signatures
                            if signatures <= policy.families - lost and owner is None:
                                owner = signatures
                            if signatures <= compromised - retired and attacker_without_retired_compromise is None:
                                attacker_without_retired_compromise = signatures
                        if authorization_accepts(policy, signatures, frozenset()):
                            if signatures <= compromised and attacker_without_retirement is None:
                                attacker_without_retirement = signatures
                            if signatures <= policy.families - lost and owner_without_retirement is None:
                                owner_without_retirement = signatures
                    active = policy.families - retired
                    forged = attacker is not None
                    available = owner is not None
                    state = _case(policy, compromised, retired, lost, attacker, owner)
                    state.update({
                        "attacker_without_retirement": attacker_without_retirement is not None,
                        "owner_without_retirement": owner_without_retirement is not None,
                        "owner_without_retirement_witness": None if owner_without_retirement is None
                        else sorted(owner_without_retirement),
                    })
                    _observe(checks["attacker_characterization"], forged == (len(active & compromised) >= policy.threshold), state)
                    _observe(checks["owner_characterization"], available == (len(active - lost) >= policy.threshold), state)
                    _observe(checks["single_active_family_rejected"], not forged, state, applicable=len(active & compromised) <= 1)
                    _observe(checks["retired_families_do_not_help_forgery"], forged == (attacker_without_retired_compromise is not None), state)
                    _observe(checks["retirement_cannot_increase_forgery"], attacker_without_retirement is not None, state, applicable=forged)
                    _observe(checks["retirement_cannot_increase_availability"], owner_without_retirement is not None, state, applicable=available)
                    _observe(checks["below_threshold_fails_closed"], not forged and not available, state, applicable=len(active) < policy.threshold)

                    def retain(name, condition):
                        if condition and not controls[name]["found"]:
                            controls[name]["found"] = True
                            controls[name]["counterexample"] = dict(state)

                    retain("two_active_family_compromises", policy.families == all_families and policy.threshold == 2
                           and len(compromised) == 2 and not retired and not lost and forged)
                    retain("retirement_removes_key_loss_tolerance", policy.families == all_families and policy.threshold == 2
                           and compromised == retired and len(retired) == 1 and len(lost) == 1
                           and not retired & lost and not available and owner_without_retirement is not None)
                    retain("second_retirement_halts_default_policy", policy.families == all_families and policy.threshold == 2
                           and compromised == retired and len(retired) == 2 and not lost and not available)
                    retain("threshold_three_retirement_halts", policy.families == all_families and policy.threshold == 3
                           and compromised == retired and len(retired) == 1 and not lost and not available)

    # A narrowly scoped restoration statement: after retiring the one known
    # compromised family from a two-of-three policy, another SINGLE remaining
    # family compromise cannot authorize theft. Availability now needs both.
    restoration = _check("retirement_restores_two_family_forgery_requirement",
                         "P=F,t=2,R={known},C={known,future}: no forgery after retirement; forgery without it")
    default_policy = Policy(all_families, 2)
    for known in FAMILIES:
        for future in FAMILIES:
            if future == known:
                continue
            retired = frozenset({known})
            compromised = frozenset({known, future})
            after = any(authorization_accepts(default_policy, signatures, retired)
                        for signatures in family_sets if signatures <= compromised)
            before = any(authorization_accepts(default_policy, signatures, frozenset())
                         for signatures in family_sets if signatures <= compromised)
            _observe(restoration, not after and before,
                     {"known_compromise": known, "subsequent_compromise": future,
                      "attacker_before_retirement": before, "attacker_after_retirement": after})
    checks[restoration["name"]] = restoration

    quorums = tuple(frozenset(group) for group in combinations(VALIDATORS, 3))
    validator_subsets = _subsets(VALIDATORS)
    honest_intersection = _check("honest_quorum_intersection",
                                "|Q1|=|Q2|=3,|V|=4,|B|<=1 implies |(Q1 intersect Q2) - B|>=1")
    no_conflicting_certificates = _check("no_conflicting_certificates_with_one_byzantine",
                                       "|B|<=1 and honest validators never double-vote implies no two conflicting certificates")
    minimum_honest_intersection = len(VALIDATORS)
    one_byzantine_cases = two_byzantine_cases = two_byzantine_counterexamples = 0
    two_byzantine = {"name": "two_byzantine_validators_can_conflict",
                    "false_claim": "Three-of-four finality is safe with two equivocating Byzantine validators.",
                    "found": False, "counterexample": None}
    for byzantine in validator_subsets:
        if len(byzantine) > 2:
            continue
        for first in quorums:
            for second in quorums:
                intersection = (first & second) - byzantine
                conflict = conflicting_quorums_possible(first, second, byzantine)
                case = {"first_quorum": sorted(first), "second_quorum": sorted(second),
                        "byzantine": sorted(byzantine), "honest_intersection": sorted(intersection),
                        "conflicting_certificates_possible": conflict}
                if len(byzantine) <= 1:
                    one_byzantine_cases += 1
                    minimum_honest_intersection = min(minimum_honest_intersection, len(intersection))
                    _observe(honest_intersection, bool(intersection), case)
                    _observe(no_conflicting_certificates, not conflict, case)
                else:
                    two_byzantine_cases += 1
                    if conflict:
                        two_byzantine_counterexamples += 1
                        if not two_byzantine["found"]:
                            two_byzantine["found"] = True
                            two_byzantine["counterexample"] = case
    checks[honest_intersection["name"]] = honest_intersection
    checks[no_conflicting_certificates["name"]] = no_conflicting_certificates
    controls[two_byzantine["name"]] = two_byzantine
    return {
        "format": "cryptogenesis.abstract-security.v1",
        "scope": "exhaustive finite abstract model; not cryptographic or implementation proof",
        "families": list(FAMILIES), "validators": list(VALIDATORS),
        "counts": {"policies": len(policies), "family_configurations": states,
                   "signature_candidates": signature_candidates,
                   "ordered_quorum_pairs_at_most_one_byzantine": one_byzantine_cases,
                   "ordered_quorum_pairs_exactly_two_byzantine": two_byzantine_cases,
                   "two_byzantine_counterexamples": two_byzantine_counterexamples},
        "minimum_honest_quorum_intersection": minimum_honest_intersection,
        "checks": list(checks.values()),
        "expected_negative_controls": list(controls.values()),
        "all_passed": all(item["passed"] for item in checks.values()) and all(item["found"] for item in controls.values()),
        "assumptions": [
            "Compromise grants perfect forgery for that family; other families remain independent and unforgeable.",
            "A lost owner key removes signing ability but is not assumed known to an attacker.",
            "Retirement is already authorized, affects all verifiers consistently, and never lowers the threshold.",
            "Honest validators authenticate distinct identities and never vote for conflicting proposals at the same height.",
            "Prior ownership theft, full storage rollback, and cloned validator identities are excluded.",
        ],
        "limits": [
            "No cryptographic reductions, algorithm security proofs, or proofs against superintelligence.",
            "No proof that Python, OpenSSL, persistence, transport, or governance implements the abstract model.",
            "No network timing, message schedule, migration race, leader replacement, or liveness verification.",
            "No new algorithm family is invented or validated by retirement or by this enumeration.",
        ],
    }
