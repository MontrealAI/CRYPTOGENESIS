"""Qualify modeled dependencies against a pinned public CRYPTOGENESIS archive."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path

from .archive import verify_archive
from .crypto import SUPPORTED_ALGORITHMS
from .ledger import LedgerError
from .node import NodeError


SCHEMA = "cryptogenesis.threat-graph.v1"
SHOR = "assumption:quantum-classical-public-key"
CURVE = "assumption:edwards-discrete-log"
RSA = "assumption:integer-factoring"
MODULE_STRUCTURE = "assumption:structured-module-lattice"
LATTICE = "assumption:module-lattice-signatures"
HASH = "assumption:stateless-hash-signatures"
SIGNER = "implementation:native-signing-service"
VERIFIER = "implementation:native-verifier"
CHECKPOINT = "anchor:operator-supplied-checkpoint"
COMMITMENT = "primitive:dual-history-commitment"
CERTIFIED_HISTORY = "history:certified-prefix"


def node(kind, *requires):
    return {"kind": kind, "requires": sorted(requires)}


FOUNDATIONS = {
    SHOR: node("assumption"),
    CURVE: node("assumption", SHOR),
    RSA: node("assumption", SHOR),
    MODULE_STRUCTURE: node("mathematical-structure"),
    LATTICE: node("assumption", MODULE_STRUCTURE),
    HASH: node("assumption"),
    SIGNER: node("implementation"),
    VERIFIER: node("implementation"),
    CHECKPOINT: node("historical-trust-anchor"),
    COMMITMENT: node("composite-primitive"),
    "primitive:sha384": node("hash-function"),
    "primitive:sha3-384": node("hash-function"),
    CERTIFIED_HISTORY: node("historical-assurance", CHECKPOINT, COMMITMENT, VERIFIER),
}

SIGNATURE_ASSUMPTIONS = {
    "ed25519": CURVE,
    "rsa-pss-3072-sha384": RSA,
    "ml-dsa-65": LATTICE,
    "slh-dsa-sha2-128f": HASH,
}

# In this bounded model, assumption failures count as signing compromise.
# Availability faults remove credentials without introducing signing power.
ASSUMPTION_ATOMS = (SHOR, CURVE, RSA, LATTICE, HASH)


@dataclass(frozen=True)
class Incident:
    compromised: tuple[str, ...] = ()
    unavailable: tuple[str, ...] = ()
    verification_impaired: bool = False
    historical_anchor_impaired: bool = False
    commitments_impaired: bool = False


INCIDENTS = {
    "healthy": Incident(),
    "correlated-classical-compromise": Incident(compromised=(SHOR,)),
    "module-lattice-compromise": Incident(compromised=(LATTICE,)),
    "hash-signature-compromise": Incident(compromised=(HASH,)),
    "classical-plus-module-lattice-compromise": Incident(compromised=(SHOR, LATTICE)),
    "classical-plus-hash-signature-compromise": Incident(compromised=(SHOR, HASH)),
    "module-lattice-unavailable": Incident(unavailable=(LATTICE,)),
    "hash-signature-unavailable": Incident(unavailable=(HASH,)),
    "shared-signing-service-unavailable": Incident(unavailable=(SIGNER,)),
    "shared-verifier-integrity-unknown": Incident(verification_impaired=True),
    "dual-commitment-integrity-unknown": Incident(commitments_impaired=True),
    "checkpoint-trust-lost": Incident(historical_anchor_impaired=True),
}


@dataclass(frozen=True)
class Policy:
    threshold: int
    families: frozenset[str]

    def authorizes(self, families):
        return len(self.families & families) >= self.threshold


def affected(nodes, initial):
    """Propagate loss through conjunctive dependency edges."""
    loss = set(initial)
    while True:
        inherited = {
            name for name, entry in nodes.items()
            if name not in loss and loss.intersection(entry["requires"])
        }
        if not inherited:
            return loss
        loss.update(inherited)


def minimal_fault_sets(atoms, outside_bound):
    """Return all inclusion-minimal abstract sets within the declared universe."""
    found = []
    for size in range(1, len(atoms) + 1):
        for items in combinations(atoms, size):
            case = frozenset(items)
            if not any(prior <= case for prior in found) and outside_bound(case):
                found.append(case)
    return [sorted(case) for case in found]


class ThreatGraph:
    def __init__(self, ledger, account):
        state = ledger.state
        if account not in state["accounts"]:
            raise ValueError("the selected account is absent from the pinned state")
        self.account = account
        self.quorum = ledger.quorum
        self.chain_id, self.tip, self.height = ledger.chain_id, ledger.tip, ledger.height
        self.launch_profile = ledger.genesis.get("launch_profile")
        self.nodes = dict(FOUNDATIONS)
        self.commitment_rule = {"requires_matching": ["primitive:sha384", "primitive:sha3-384"],
                                "binding_loss_modeled_only_if_both_fail": True}
        self.policies = {}
        self.retired = set(state["retired_families"])
        self.authorized_algorithms = frozenset(ledger.active_algorithms)
        if self.authorized_algorithms - SIGNATURE_ASSUMPTIONS.keys():
            raise ValueError("the archive uses an active signature suite outside this model")
        self.account_roles = {}
        self.validator_roles = []
        self.enrollments = {}
        for algorithm in SIGNATURE_ASSUMPTIONS:
            self.nodes[f"algorithm:{algorithm}"] = node("signature-parameter-set", SIGNATURE_ASSUMPTIONS[algorithm])
        for name, entry in sorted(state["accounts"].items()):
            if entry["balance"] == 0 and name != account:
                continue
            spend = self._enroll(f"spend:{name}", entry["policy"])
            recovery = self._enroll(f"recovery:{name}", entry["recovery"]) if "recovery" in entry else None
            self.account_roles[name] = (spend, recovery)
        for name, policy in sorted(state["validators"].items()):
            self.validator_roles.append(self._enroll(f"validator:{name}", policy))
        self.retirement_rules = {}
        for family in sorted(self._families(self.authorized_algorithms)):
            try:
                approval_exclusions = ledger.governance_retired_families(family)
            except LedgerError as error:
                self.retirement_rules[family] = {"native_admissible": False, "reason": str(error)}
            else:
                self.retirement_rules[family] = {
                    "native_admissible": True, "approval_and_certificate_exclusions": approval_exclusions,
                    "post_transition_exclusions": sorted(self.retired | {family}),
                }

    def _enroll(self, role, enrollment):
        algorithms = sorted(enrollment["keys"])
        credential_ids = []
        for algorithm in algorithms:
            key = f"credential:{role}:{algorithm}"
            self.nodes[key] = node("enrolled-credential", f"algorithm:{algorithm}", SIGNER)
            credential_ids.append(key)
        self.policies[role] = Policy(enrollment["threshold"], self._families(algorithms))
        self.enrollments[role] = {"kind": role.split(":", 1)[0], "threshold": enrollment["threshold"],
                                  "policy_version": enrollment["version"], "credentials": credential_ids}
        return role

    @staticmethod
    def _families(algorithms):
        return frozenset(SUPPORTED_ALGORITHMS[algorithm].family for algorithm in algorithms)

    def _affected_families(self, assumptions):
        disturbed = affected(self.nodes, assumptions)
        return self._families(algorithm for algorithm in SIGNATURE_ASSUMPTIONS
                              if f"algorithm:{algorithm}" in disturbed)

    def _evaluate(self, compromised, unavailable, excluded, *, spending_offline=False):
        active = self._families(self.authorized_algorithms) - excluded
        suspect = active & compromised
        trusted = active - suspect - unavailable

        def classify(role):
            policy = self.policies[role]
            online = frozenset() if spending_offline and role == self.account_roles[self.account][0] else trusted
            return {"clean_authorization_available": policy.authorizes(online),
                    "compromise_within_policy_bound": not policy.authorizes(suspect)}

        validator_results = [classify(role) for role in self.validator_roles]
        ready = sum(row["clean_authorization_available"] for row in validator_results)
        captured = sum(not row["compromise_within_policy_bound"] for row in validator_results)
        spend_role, recovery_role = self.account_roles[self.account]
        spend = classify(spend_role)
        recovery = classify(recovery_role) if recovery_role else None
        affected_ownership = 0
        without_owner_path = 0
        for owner_spend, owner_recovery in self.account_roles.values():
            gates = [classify(role) for role in (owner_spend, owner_recovery) if role is not None]
            affected_ownership += not all(gate["compromise_within_policy_bound"] for gate in gates)
            without_owner_path += not any(gate["clean_authorization_available"] for gate in gates)

        quorum_ready = ready >= self.quorum
        return {
            "spend": spend,
            "prepared_recovery": recovery,
            "available_validator_count": ready,
            "validator_governance_within_policy_bound": captured < self.quorum,
            "conditional_honest_quorum_intersection": captured < 2 * self.quorum - len(self.validator_roles),
            "clean_governance_quorum_available": quorum_ready,
            "clean_spend_and_quorum_available": quorum_ready and spend["clean_authorization_available"],
            "clean_prepared_recovery_and_quorum_available": (
                None if recovery is None else quorum_ready and recovery["clean_authorization_available"]
            ),
            "scoped_accounts_outside_ownership_bound": affected_ownership,
            "scoped_accounts_without_a_clean_owner_path": without_owner_path,
        }

    def assess(self, incident, *, spending_offline=False):
        if incident.verification_impaired:
            return {"status": "outside-verified-model", "historical_claim": "verifier-integrity-unknown"}
        if incident.commitments_impaired:
            return {"status": "outside-verified-model", "historical_claim": "commitment-integrity-unknown"}
        compromised = self._affected_families(incident.compromised)
        unavailable = self._affected_families(incident.unavailable)
        if SIGNER in incident.unavailable:
            unavailable = self._families(self.authorized_algorithms)
        current = self._evaluate(compromised, unavailable, self.retired, spending_offline=spending_offline)
        retirement = {}
        for family in sorted(compromised - self.retired):
            if family not in self.retirement_rules:
                continue
            entry = self.retirement_rules[family]
            if not entry["native_admissible"]:
                retirement[family] = entry
                continue
            approvals = self._evaluate(compromised, unavailable, set(entry["approval_and_certificate_exclusions"]),
                                       spending_offline=spending_offline)
            after = self._evaluate(compromised, unavailable, set(entry["post_transition_exclusions"]),
                                   spending_offline=spending_offline)
            retirement[family] = {**entry, "clean_approval_quorum_available": approvals["clean_governance_quorum_available"],
                                  "approval_quorum_within_bound": approvals["validator_governance_within_policy_bound"],
                                  "conditional_certificate_safety": approvals["conditional_honest_quorum_intersection"],
                                  "post_transition": after}
        return {"status": "assessed", "current": current, "one_family_retirement": retirement,
                "historical_claim": ("requires-new-independent-trust" if incident.historical_anchor_impaired
                                     else "signed-prefix-matches-supplied-anchor")}

    def export(self):
        cases = {name: self.assess(incident) for name, incident in INCIDENTS.items()}
        cases["selected-spending-custody-unavailable"] = self.assess(Incident(), spending_offline=True)

        def ownership_outside_bound(case):
            suspect = self._affected_families(case) - self.retired
            return any(self.policies[role].authorizes(suspect) for role in self.account_roles[self.account] if role)

        return {
            "schema": SCHEMA, "chain_id": self.chain_id, "height": self.height, "tip": self.tip,
            "quorum": self.quorum, "launch_profile": self.launch_profile, "nodes": self.nodes, "enrollments": self.enrollments,
            "selected_account": self.account, "scoped_accounts": len(self.account_roles),
            "retired_families": sorted(self.retired), "active_algorithms": sorted(self.authorized_algorithms),
            "commitment_rule": self.commitment_rule,
            "quorum_policies": {purpose: {"threshold": self.quorum, "members": self.validator_roles,
                                          "verification_requires": [COMMITMENT, VERIFIER]}
                                for purpose in ("finality", "governance")},
            "history_verification_requires": [CHECKPOINT, COMMITMENT, VERIFIER],
            "incidents": cases, "native_retirements": self.retirement_rules,
            "abstract_minimal_ownership_compromise_sets": minimal_fault_sets(ASSUMPTION_ATOMS, ownership_outside_bound),
            "unverified_dependencies": ["deployment custody and entropy", "hardware and firmware", "live network and transport",
                                        "administrative domains", "witness independence and checkpoint recency"],
            "scope": [
                "Enrollments are derived from the pinned verified archive. Account coverage is funded accounts plus the selected account.",
                "Incident premises describe abstract signature-family failures. The signing-service outage is a common-mode assumption.",
                "A clean quorum is a necessary signing condition. It assumes healthy transport and compatible durable locks.",
                "Recovery and migration also require an admissible destination and proofs of possession. Retirement rows cover single transitions.",
                "An anchor supplied by the operator establishes archive identity. Its freshness and provenance are external prerequisites.",
            ],
        }


def load_graph(archive, account, chain_id, tip, *, height=None):
    selected = None

    def visit(ledger, _block):
        nonlocal selected
        if ledger.height == height:
            selected = ThreatGraph(ledger, account)

    terminal = verify_archive(archive, expected_chain_id=chain_id, expected_tip=tip,
                              observe_state=visit if height is not None else None)
    if height is None:
        return ThreatGraph(terminal, account)
    if selected is None:
        raise ValueError("the requested height is outside the pinned archive")
    return selected


def archive_arguments(parser):
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--account", default="alice")
    parser.add_argument("--chain-id", required=True, help="independently supplied genesis commitment")
    parser.add_argument("--tip", required=True, help="independently supplied terminal commitment")
    parser.add_argument("--output", type=Path, help="write a new JSON report")


def write_report(report, output):
    rendered = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if output is None:
        print(rendered, end="")
    else:
        output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as stream:
            stream.write(rendered)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    archive_arguments(parser)
    args = parser.parse_args(argv)
    try:
        write_report(load_graph(args.archive, args.account, args.chain_id, args.tip).export(), args.output)
    except (OSError, ValueError, NodeError) as error:
        parser.exit(1, f"threat graph: {error}\n")


if __name__ == "__main__":
    main()
