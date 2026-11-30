"""Qualify a fixed-roster round-handover rule in an offline finite model."""

from argparse import ArgumentParser
from dataclasses import dataclass
from itertools import combinations
import json
from pathlib import Path

from .regenesis_model import quorum_bound
from .wallet import write_json


VALUES = ("A", "B")
NO_LOCK = (-1, "")
ROUNDS = 3
PROFILES = ((4, 3, 1), (7, 5, 2))


@dataclass(frozen=True)
class _State:
    # One authenticated prevote quorum at most per round; empty means none.
    proofs: tuple[str, ...]
    locks: tuple[tuple[int, str], ...]
    finalizable: frozenset[str] = frozenset()


def _may_prevote(lock, value, prior_proofs):
    locked_round, locked_value = lock
    return not locked_value or locked_value == value or value in prior_proofs[locked_round:]


def _advance(state, quorum, faults):
    round_number = len(state.proofs)
    yield _State(state.proofs + ("",), state.locks, state.finalizable)
    for value in VALUES:
        eligible = sum(_may_prevote(lock, value, state.proofs) for lock in state.locks)
        if eligible + faults < quorum:
            continue
        proofs = state.proofs + (value,)
        # Delivery of a current-round proposal and its quorum proof can reach
        # any subset of honest signers, independently of who sent the prevotes.
        # A precommit persists the new lock before it counts toward finality.
        for count in range(len(state.locks) + 1):
            finalizable = state.finalizable | {value} if count + faults >= quorum else state.finalizable
            for recipients in combinations(range(len(state.locks)), count):
                locks = ((round_number, value) if index in recipients else lock
                         for index, lock in enumerate(state.locks))
                # Within this fixed roster all honest signers have the same
                # rules. Renaming them preserves future eligibility and counts.
                yield _State(proofs, tuple(sorted(locks)), finalizable)


def _split_recovery(state, quorum):
    """Compare rules with all honest validators online and no faulty support."""
    latest_value = next(value for value in reversed(state.proofs) if value)
    candidate_can_finalize = sum(
        _may_prevote(lock, latest_value, state.proofs) for lock in state.locks
    ) >= quorum
    # Give the immutable-lock baseline its strongest choice of either valid value.
    incumbent_can_finalize = any(
        sum(lock[1] in ("", value) for lock in state.locks) >= quorum for value in VALUES
    )
    return candidate_can_finalize, incumbent_can_finalize


def _profile(size, quorum, faults):
    intersection = quorum_bound(size, quorum, faults)["minimum_honest_intersection"]
    if intersection < 1:
        raise ValueError("one quorum per round requires an honest intersection")
    states = {_State((), (NO_LOCK,) * (size - faults))}
    by_round = []
    recovery = {"split_lock_states": 0, "round_handover_recovers": 0, "fixed_locks_recover": 0,
                "round_handover_only": 0}
    for number in range(ROUNDS):
        states = {successor for state in states for successor in _advance(state, quorum, faults)}
        by_round.append({"round": number, "states": len(states), "conflicting_finality_states": sum(
            len(state.finalizable) > 1 for state in states
        )})
        for state in states:
            locked_values = {value for _, value in state.locks if value}
            if state.finalizable or len(locked_values) != len(VALUES):
                continue
            proposed, incumbent = _split_recovery(state, quorum)
            recovery["split_lock_states"] += 1
            recovery["round_handover_recovers"] += proposed
            recovery["fixed_locks_recover"] += incumbent
            recovery["round_handover_only"] += proposed and not incumbent
    return {"validators": size, "quorum": quorum, "faults": faults,
            "minimum_honest_quorum_intersection": intersection, "rounds": by_round,
            "stable_round_recovery": recovery}


def run_model():
    """Enumerate the declared model, recording safety and availability separately."""
    profiles = [_profile(size, quorum, faults) for size, quorum, fault_bound in PROFILES
                for faults in range(fault_bound + 1)]
    recoveries = [profile["stable_round_recovery"] for profile in profiles]
    checks = {
        "no_conflicting_finality_within_round_bound": all(
            result["conflicting_finality_states"] == 0
            for profile in profiles for result in profile["rounds"]
        ),
        "every_modeled_split_recovers_with_disclosed_latest_proof": all(
            recovery["split_lock_states"] == recovery["round_handover_recovers"] for recovery in recoveries
        ),
        "strict_gain_over_fixed_locks_at_each_declared_fault_bound": all(
            profile["stable_round_recovery"]["round_handover_only"] > 0
            for profile in profiles
            if (profile["validators"], profile["quorum"], profile["faults"]) in PROFILES
        ),
    }
    return {
        "format": "cryptogenesis.round-handover-model.v1",
        "round_bound": ROUNDS,
        "value_count": len(VALUES),
        "assumptions": [
            "One height and parent, two valid values and one fixed quorum and roster.",
            "An honest signer emits at most one prevote per round and preserves its monotone round and lock.",
            "A current-round authenticated prevote quorum authorizes precommit and sets the lock.",
            "Faulty identities may give or withhold support. Honest identity authentication is a premise.",
            "Recovery requires a stable proposer, delivery of the latest proof and all honest signers online.",
        ],
        "profiles": profiles,
        "checks": checks,
        "passed": all(checks.values()),
    }


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    report = run_model()
    if args.output is not None:
        write_json(args.output, report, replace=True)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
