"""Assess capability and custody assumptions against actual certified enrollments."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

from .archive import verify_archive
from .crypto import SUPPORTED_ALGORITHMS
from .sovereign_portfolio import EDWARDS, HASH, LATTICE, POST_QUANTUM, RSA, SHOR

ALL = frozenset(spec.family for spec in SUPPORTED_ALGORITHMS.values())
MODES = ("ledger", "distinct-assumption-groups", "both-enrolled-pq")


@dataclass(frozen=True)
class Fault:
    description: str
    compromised: frozenset = frozenset()
    unavailable: frozenset = frozenset()
    captured: frozenset = frozenset()
    offline: frozenset = frozenset()
    integrity: bool = True


def scenarios(account, validators, quorum):
    spend = ("spend", account)
    validator_roles = [("validator", name) for name in sorted(validators)]
    budget = len(validators) - quorum
    return {
        "normal": Fault("All enrolled signers and validators are available."),
        "curve": Fault("The elliptic-curve family is compromised.", frozenset([EDWARDS])),
        "factoring": Fault("The factoring family is compromised.", frozenset([RSA])),
        "shor": Fault("One capability compromises both classical families.", SHOR),
        "lattice": Fault("Every module-lattice signing credential can be impersonated.", frozenset([LATTICE])),
        "hash-signatures": Fault("Only the hash-signature family can be impersonated.", frozenset([HASH])),
        "shor-plus-lattice": Fault("Correlated classical compromise accompanies lattice compromise.", SHOR | {LATTICE}),
        "shor-plus-hash": Fault("Correlated classical compromise accompanies hash-signature compromise.", SHOR | {HASH}),
        "shor-with-unavailable-lattice": Fault("Both classical families are compromised and lattice signers are offline.",
                                              SHOR, frozenset([LATTICE])),
        "shor-with-unavailable-hash": Fault("Both classical families are compromised and hash signers are offline.",
                                            SHOR, frozenset([HASH])),
        "shared-verification-backend-unsound": Fault("A shared verifier accepts unauthorized signatures. Its soundness assumption fails.",
                                                   integrity=False),
        "shared-signing-backend-down": Fault("All role signers depend on one unavailable signing backend.", unavailable=ALL),
        "shared-keygen-entropy-exposed": Fault("Assume the same source makes every enrolled private key recoverable.", ALL),
        "one-owner-device-exposed": Fault(f"Assume all spending keys of {account} reside on one captured device.",
                                         captured=frozenset([spend])),
        "one-owner-device-lost": Fault(f"All spending keys of {account} are unavailable; separate recovery retains its own keys.",
                                      offline=frozenset([spend])),
        "shor-plus-byzantine-budget": Fault("Classical compromise and the tolerated number of Byzantine validators.",
                                            SHOR, captured=frozenset(validator_roles[:budget])),
        "shor-plus-byzantine-and-partition": Fault("The tolerated Byzantine validators withhold and one more validator is isolated.",
                                                   SHOR, captured=frozenset(validator_roles[:budget]),
                                                   offline=frozenset(validator_roles[budget:budget + 1])),
        "byzantine-budget-exceeded": Fault("One more validator than the quorum-intersection fault limit equivocates.",
                                           captured=frozenset(validator_roles[:budget + 1])),
        "both-commitments-broken": Fault("Both state commitment functions lose binding; identity and history guarantees lapse.",
                                         integrity=False),
    }


def authorize(families, policy, mode):
    threshold = policy["threshold"]
    if len(families) < threshold:
        return False
    if mode == "ledger":
        return True
    if mode == "both-enrolled-pq":
        return POST_QUANTUM <= families
    if mode == "distinct-assumption-groups":
        groups = {"classical-shor" if family in SHOR else family for family in families}
        return len(groups) >= threshold
    raise ValueError("unknown assumption-group rule")


def role_gate(policy, role, retired, fault, mode):
    eligible = {SUPPORTED_ALGORITHMS[algorithm].family for algorithm in policy["keys"]} - retired
    compromised = eligible if role in fault.captured else eligible & fault.compromised
    clean = set() if role in fault.offline else eligible - compromised - fault.unavailable
    return {
        "captured": authorize(compromised, policy, mode),
        "available": authorize(clean, policy, mode),
        "survives_either_additional_pq_outage": all(authorize(clean - {family}, policy, mode) for family in POST_QUANTUM),
    }


def assess(state, quorum, account, fault, mode):
    retired = set(state["retired_families"])
    accounts = state["accounts"]
    validators = {name: role_gate(policy, ("validator", name), retired, fault, mode)
                  for name, policy in state["validators"].items()}
    captured = sorted(name for name, gate in validators.items() if gate["captured"])
    available = sorted(name for name, gate in validators.items() if gate["available"])
    # Two size-q sets have >=2q-n members in common. A compromised member may sign both.
    guaranteed_overlap = len(captured) < 2 * quorum - len(validators)
    honest_quorum = len(available) >= quorum
    account_gates = {}
    for name, entry in accounts.items():
        if name != account and not entry["balance"]:
            continue
        spending = role_gate(entry["policy"], ("spend", name), retired, fault, mode)
        recovery = (role_gate(entry["recovery"], ("recover", name), retired, fault, mode)
                    if "recovery" in entry else None)
        account_gates[name] = {
            "ownership_safe": fault.integrity and not spending["captured"] and not (recovery and recovery["captured"]),
            "honest_spend_authorization": spending["available"],
            "honest_prepared_recovery_authorization": None if recovery is None else recovery["available"],
            "honest_spend_path_survives_either_additional_pq_outage": spending["survives_either_additional_pq_outage"],
        }
    targets = account_gates[account]
    return {
        "selected_account": targets,
        "funded_accounts_outside_ownership_safety": sorted(name for name, gate in account_gates.items()
                                                          if accounts[name]["balance"] and not gate["ownership_safe"]),
        "honest_transaction_authorization_and_quorum": fault.integrity and targets["honest_spend_authorization"] and honest_quorum,
        "honest_governance_approval_quorum": honest_quorum,
        "honest_prepared_recovery_and_quorum": None if targets["honest_prepared_recovery_authorization"] is None
                                               else fault.integrity and targets["honest_prepared_recovery_authorization"] and honest_quorum,
        "consensus_safety_from_honest_intersection": fault.integrity and guaranteed_overlap,
        "adversary_holds_governance_and_certificate_quorum": len(captured) >= quorum,
        "available_validators": available, "captured_validators": captured,
        "qualified_third_pq_reserve": False,
    }


def matrix(ledger, account):
    state = ledger.state
    if account not in state["accounts"]:
        raise ValueError("selected account must exist at each requested certified height")
    faults = scenarios(account, state["validators"], ledger.quorum)
    return {
        "height": ledger.height, "tip": ledger.tip, "retired": state["retired_families"],
        "enrolled_accounts": len(state["accounts"]), "quorum": ledger.quorum, "selected_account": account,
        "scenarios": {name: {"assumption": fault.description,
                             "policies": {mode: assess(state, ledger.quorum, account, fault, mode) for mode in MODES}}
                      for name, fault in faults.items()},
    }


def replay(path, account, heights=(), expected_tip=None):
    requested = set(heights)
    if len(requested) > 32 or any(type(value) is not int or not 0 <= value <= 10000 for value in requested):
        raise ValueError("choose at most 32 distinct supported heights")
    matrices = []
    def visit(ledger, block):
        if ledger.height in requested:
            matrices.append(matrix(ledger, account))
    terminal = verify_archive(path, expected_tip=expected_tip, observe_state=visit)
    if len(matrices) != len(requested):
        raise ValueError("a requested height exceeds the authenticated archive")
    return {
        "schema": "cryptogenesis.portfolio-dependencies.v1", "chain_id": terminal.chain_id,
        "terminal_tip": terminal.tip, "terminal_height": terminal.height,
        "expected_tip_supplied": expected_tip is not None, "evaluations": matrices or [matrix(terminal, account)],
        "assumptions": [
            "The ledger mode uses the current enrollment and recorded threshold. Alternative group rules are hypothetical.",
            "Captured credentials are excluded from honest availability. Offline credentials alone confer no signing power.",
            "Governance and voting use the same enrolled validator keys on this protocol. Each operation still has transition-specific checks.",
            "Quorum availability bounds assume communication, correct code, a common parent, compatible locks and an admissible proposal.",
            "Historical authenticity requires an independently trusted anchor. Witness rotations and inactive account enrollment have separate gates.",
            "Physical custody and shared entropy are explicit hypothetical assignments. Recovery requires an enrolled replacement with valid proofs.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--height", action="append", type=int, default=[])
    parser.add_argument("--account", default="alice")
    parser.add_argument("--expected-tip")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = replay(args.archive, args.account, args.height, args.expected_tip)
    content = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(content)
    else:
        print(content, end="")


if __name__ == "__main__":
    main()
