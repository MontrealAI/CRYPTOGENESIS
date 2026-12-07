"""Exhaustively check a bounded founding and continuing authority specification."""

from argparse import ArgumentParser
from collections import Counter, deque
from dataclasses import dataclass, replace
import json


# The integer clock is an abstract, independently witnessed order. An approval
# beginning at zero is valid at 0 and 1. The runner also explores 2 and 3.
EXPIRY = 2
CLOCK_LIMIT = 3
BLOCKS = ("first-a", "first-b")
CONTEXTS = ("exact-v2", "legacy-v1", "other-chain", "changed-constitution")


@dataclass(frozen=True)
class FirstCertificate:
    block: str
    certified_at: int


@dataclass(frozen=True)
class Founding:
    first: FirstCertificate
    observed_at: int


@dataclass(frozen=True)
class Startup:
    identity: int
    release: int
    checkpoint: int
    proof: str


@dataclass(frozen=True)
class State:
    now: int = 0
    founder_present: bool = True
    authority_quorum: bool = True
    consensus_quorum: bool = True
    approved: bool = False
    pending: FirstCertificate | None = None
    founding: Founding | None = None
    active_identity: int = 0
    active_release: int = 0
    checkpoint: int = 0
    exclusive: bool = True
    credential_valid: bool = True
    online: bool = False
    payment_certified: bool = False


def approve(state, context):
    if (context == "exact-v2" and state.now < EXPIRY and state.founder_present
            and state.authority_quorum and not state.approved):
        return replace(state, approved=True)
    return state


def certify_first(state, block):
    if (state.approved and state.now < EXPIRY and state.consensus_quorum
            and state.pending is None and state.founding is None):
        return replace(state, pending=FirstCertificate(block, state.now))
    return state


def witness_first(state, block):
    if (state.pending is not None and state.pending.block == block and state.founding is None
            and state.authority_quorum and state.pending.certified_at <= state.now < EXPIRY):
        return replace(state, founding=Founding(state.pending, state.now), checkpoint=1)
    return state


def startup(state, request):
    if (state.founding is None or request.proof != state.founding.first.block
            or request.identity != state.active_identity or request.release != state.active_release
            or request.checkpoint != state.checkpoint or not state.credential_valid
            or not state.exclusive or not state.consensus_quorum):
        return state
    return replace(state, online=True)


def certify_payment(state, payment):
    if (payment == "authorized" and state.online and state.consensus_quorum
            and not state.payment_certified):
        return replace(state, payment_certified=True, checkpoint=state.checkpoint + 1)
    return state


def evolve(state, authority_change):
    if not (state.online and state.consensus_quorum):
        return state
    # The action denotes a verified transition under current governance. The
    # abstract peer closes its session and has to pass startup at the new floor.
    if authority_change == "replace-validator" and state.active_identity == 0:
        return replace(state, active_identity=1, checkpoint=state.checkpoint + 1, online=False,
                       credential_valid=False, exclusive=False)
    if authority_change == "promote-release" and state.active_release == 0:
        return replace(state, active_release=1, checkpoint=state.checkpoint + 1, online=False)
    return state


def transitions(state):
    if state.now < CLOCK_LIMIT:
        yield "advance-clock", replace(state, now=state.now + 1)
    if state.founder_present:
        yield "founder-offline", replace(state, founder_present=False)
    if state.authority_quorum:
        yield "founding-witnesses-offline", replace(state, authority_quorum=False)
    if state.consensus_quorum:
        yield "lose-consensus-quorum", replace(state, consensus_quorum=False, online=False)
    elif state.exclusive:
        yield "restore-consensus-quorum", replace(state, consensus_quorum=True)
    if state.online:
        yield "crash", replace(state, online=False)
    if state.exclusive:
        yield "lose-exclusive-custody", replace(state, exclusive=False, online=False)
    elif state.founding is not None:
        # Stands for verified fencing and restoration of the original journal
        # or installation of the certified replacement identity's journal.
        yield "verify-fence-and-journal", replace(state, exclusive=True)
    if state.credential_valid:
        yield "expire-operational-credential", replace(state, credential_valid=False, online=False)
    elif state.founding is not None and state.consensus_quorum and state.exclusive:
        yield "enroll-current-credential", replace(state, credential_valid=True)
    for context in CONTEXTS:
        yield f"approve:{context}", approve(state, context)
    for block in BLOCKS:
        yield f"certify:{block}", certify_first(state, block)
        yield f"witness:{block}", witness_first(state, block)
    current = Startup(state.active_identity, state.active_release, state.checkpoint,
                      state.founding.first.block if state.founding is not None else BLOCKS[0])
    yield "restart:current", startup(state, current)
    yield "restart:forged-receipt", startup(state, replace(current, proof="forged"))
    yield "restart:wrong-identity", startup(state, replace(current, identity=1 - current.identity))
    yield "restart:wrong-release", startup(state, replace(current, release=1 - current.release))
    yield "restart:stale-checkpoint", startup(state, replace(current, checkpoint=current.checkpoint - 1))
    for payment in ("authorized", "unapproved-expenditure", "new-issuance"):
        yield f"payment:{payment}", certify_payment(state, payment)
    for name in ("replace-validator", "promote-release"):
        yield name, evolve(state, name)


def safety(before, action, after):
    """Relational properties checked against every enabled and refused operation."""
    if before.founding is not None and before.founding != after.founding:
        raise ValueError("the durable founding certificate changed")
    if before.pending is not None and before.pending != after.pending:
        raise ValueError("the durable first certificate changed")
    if before.founding is None and after.founding is not None:
        event = after.founding
        if not (before.approved and before.authority_quorum and before.pending == event.first
                and 0 <= event.first.certified_at <= event.observed_at == before.now < EXPIRY):
            raise ValueError("founding finalized without matching timely authority and certificate")
    if before.pending is None and after.pending is not None:
        if not (before.approved and before.consensus_quorum and before.now < EXPIRY):
            raise ValueError("an unauthorized or late first certificate was accepted")
    if not before.approved and after.approved:
        if not (action == "approve:exact-v2" and before.founder_present
                and before.authority_quorum and before.now < EXPIRY):
            raise ValueError("an invalid founding approval was accepted")
    if after.online and not (after.founding and after.consensus_quorum and after.credential_valid and after.exclusive):
        raise ValueError("operational startup lacked current authority, custody, or quorum")
    if action.startswith("restart:") and action != "restart:current" and before != after:
        raise ValueError("startup granted authority to a stale or mismatched request")
    if (after.active_identity, after.active_release) != (before.active_identity, before.active_release):
        if not (action in {"replace-validator", "promote-release"} and before.online
                and after.checkpoint > before.checkpoint and not after.online):
            raise ValueError("authority changed without a governed fenced transition")
    if after.checkpoint < before.checkpoint:
        raise ValueError("the operational checkpoint regressed")
    if after.payment_certified and not before.payment_certified:
        if not (action == "payment:authorized" and before.online and before.consensus_quorum and before.founding):
            raise ValueError("settlement advanced without operational authority")


def trace(parents, state):
    actions = []
    while parents[state] is not None:
        state, operation = parents[state]
        actions.append(operation)
    return list(reversed(actions))


def check():
    initial = State()
    parents = {initial: None}
    pending = deque([initial])
    attempts = Counter()
    coverage = {}
    checks = {
        "expired_unused_approval_refused": lambda s, a, t: (
            a == "certify:first-a" and s.approved and s.pending is None and s.now >= EXPIRY
            and s.consensus_quorum and s == t),
        "partial_founding_cannot_be_witnessed_after_expiry": lambda s, a, t: (
            a.startswith("witness:") and s.pending is not None and a == f"witness:{s.pending.block}"
            and s.authority_quorum and s.founding is None and s.now >= EXPIRY and s == t),
        "creator_independent_restart_after_expiry": lambda s, a, t: (
            a == "restart:current" and s.now >= EXPIRY and not s.online and t.online
            and not s.founder_present and not s.authority_quorum),
        "replacement_and_upgrade_can_continue": lambda s, a, t: (
            a == "restart:current" and s.active_identity == s.active_release == 1
            and s.now >= EXPIRY and not s.online and t.online and not s.founder_present
            and not s.authority_quorum),
        "creator_independent_settlement": lambda s, a, t: (
            a == "payment:authorized" and not s.founder_present and not s.authority_quorum
            and s.now >= EXPIRY and not s.payment_certified and t.payment_certified),
        "unfenced_restart_refused": lambda s, a, t: (
            a == "restart:current" and s.founding is not None and not s.exclusive
            and s.consensus_quorum and s.credential_valid and s == t),
        "expired_operational_credential_refused": lambda s, a, t: (
            a == "restart:current" and s.founding is not None and not s.credential_valid
            and s.consensus_quorum and s.exclusive and s == t),
        "retired_identity_refused": lambda s, a, t: (
            a == "restart:wrong-identity" and s.active_identity == 1 and not s.online
            and s.exclusive and s.credential_valid and s.consensus_quorum and s == t),
        "obsolete_software_refused": lambda s, a, t: (
            a == "restart:wrong-release" and s.active_release == 1 and not s.online
            and s.exclusive and s.credential_valid and s.consensus_quorum and s == t),
        "second_first_certificate_refused": lambda s, a, t: (
            a in {f"certify:{block}" for block in BLOCKS} and s.founding is not None
            and a != f"certify:{s.founding.first.block}" and s.now < EXPIRY and s == t),
        "below_quorum_settlement_refused": lambda s, a, t: (
            a == "payment:authorized" and s.founding is not None and not s.consensus_quorum
            and not s.payment_certified and s == t),
        "unapproved_expenditure_refused": lambda s, a, t: (
            a == "payment:unapproved-expenditure" and s.online and not s.payment_certified and s == t),
        "post_genesis_issuance_refused": lambda s, a, t: (
            a == "payment:new-issuance" and s.online and not s.payment_certified and s == t),
    }
    while pending:
        source = pending.popleft()
        for operation, destination in transitions(source):
            attempts[operation] += 1
            try:
                safety(source, operation, destination)
            except ValueError as exc:
                raise ValueError(f"{exc} after {' → '.join(trace(parents, source) + [operation])}") from exc
            for name in checks.keys() - coverage.keys():
                if checks[name](source, operation, destination):
                    coverage[name] = trace(parents, source) + [operation]
            if destination not in parents:
                parents[destination] = (source, operation)
                pending.append(destination)
    if missing := checks.keys() - coverage.keys():
        raise ValueError(f"required scenarios were unreachable: {', '.join(sorted(missing))}")
    return {
        "schema": "sovereign.founding-authority-model.v1",
        "scope": "bounded authority specification against abstract authenticated inputs",
        "states": len(parents),
        "transition_attempts": sum(attempts.values()),
        "safety_violations": 0,
        "scenarios": coverage,
    }


def main():
    ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(check(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
