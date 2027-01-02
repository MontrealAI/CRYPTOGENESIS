"""Deterministic Unix-second slots and conservative live signer clock checks."""

import time

from .ledger import LedgerError, _integer, _object


FIELD = "certified_time"
MAX_UTC = 253_402_300_799
NS_PER_SECOND = 1_000_000_000


class AwaitingElapsedSlot(LedgerError):
    """An admitted intent must wait for its first executable slot."""


def config(value):
    _object(value, {"anchor", "max_clock_error", "max_staleness"}, "certified-time policy")
    _integer(value["anchor"], 1, MAX_UTC, "certified-time Unix anchor")
    error = _integer(value["max_clock_error"], 1, 15, "certified-time clock error seconds")
    _integer(value["max_staleness"], 2 * error + 1, 120, "certified-time maximum staleness seconds")
    return value


def body_time(policy, previous_time, timestamp, slot):
    """Validate the consensus transcript only. Historical replay uses no local time."""
    _integer(timestamp, policy["anchor"], MAX_UTC, "block Unix timestamp")
    _integer(slot, 0, MAX_UTC - policy["anchor"], "block time slot")
    if timestamp != policy["anchor"] + slot:
        raise LedgerError("certified timestamp and anchored one-second slot disagree")
    if timestamp < previous_time:
        raise LedgerError("certified timestamp moves backward")
    return timestamp


def check_local(policy, timestamp, local_seconds):
    """Check a new local vote under the declared absolute UTC error bound."""
    _integer(local_seconds, 1, MAX_UTC, "local Unix clock observation")
    _integer(timestamp, policy["anchor"], MAX_UTC, "block Unix timestamp")
    error = policy["max_clock_error"]
    if timestamp > local_seconds - error:
        raise LedgerError("block timestamp exceeds the conservative live clock bound")
    if timestamp < local_seconds + error - policy["max_staleness"]:
        raise LedgerError("block timestamp is too stale to authorize a new live vote")
    return timestamp


class LiveClock:
    """Reject a local clock that moves away from its monotonic baseline during a run."""

    def __init__(self, wall_ns=None, monotonic_ns=None):
        self._wall_ns = wall_ns if wall_ns is not None else time.time_ns
        self._monotonic_ns = monotonic_ns if monotonic_ns is not None else time.monotonic_ns
        self._origin = None
        self._last_monotonic = None

    def observe(self, max_error):
        wall, monotonic = self._wall_ns(), self._monotonic_ns()
        unix = _integer(wall // NS_PER_SECOND, 1, MAX_UTC, "local Unix clock observation")
        if self._origin is None:
            self._origin = (wall, monotonic)
        first_wall, first_monotonic = self._origin
        if ((self._last_monotonic is not None and monotonic < self._last_monotonic)
                or abs((wall - first_wall) - (monotonic - first_monotonic)) > max_error * NS_PER_SECOND):
            raise LedgerError("local UTC clock diverged from the monotonic baseline")
        self._last_monotonic = monotonic
        return unix


def propose(ledger, transactions, clock):
    if not ledger.requires_certified_time:
        return ledger.prepare_block(transactions)
    policy = ledger.genesis[FIELD]
    sample = clock.observe(policy["max_clock_error"])
    timestamp = max(policy["anchor"], ledger._state[FIELD]["timestamp"], sample - policy["max_clock_error"])
    check_local(policy, timestamp, sample)
    if timestamp == policy["anchor"] and timestamp < _preview_timestamp(ledger, transactions):
        raise AwaitingElapsedSlot("Prague intent awaits the first elapsed slot")
    return ledger.prepare_block(transactions, timestamp=timestamp)


def preview_intent_time(ledger, body):
    """Project the earliest execution clock for an enrolled Prague intent."""
    if not ledger.requires_certified_time or body.get("kind") != "compute":
        return None
    from sovereign_compute import prague_resources, prague_state_intent, prague_temporal_intent

    payload = _object(body.get("payload"), label="Compute payload")
    action = payload.get("action")
    if type(action) is not str or action not in prague_resources.ACTIONS:
        return None
    inputs = _object(payload.get("input"), label="Compute input")
    profile = inputs.get("runtime")
    from sovereign_compute import capacity_v6_intent
    if (profile not in (prague_temporal_intent.PROFILE, prague_state_intent.PROFILE, capacity_v6_intent.PROFILE)
            or profile != (ledger.compute_config() or {}).get("evm")):
        return None
    head = ledger._state[FIELD]
    if head["slot"] == 0:
        return head["timestamp"] + 1, 1
    return head["timestamp"], head["slot"]


def _preview_timestamp(ledger, transactions):
    head = ledger._state[FIELD]
    if head.get("slot") != 0:
        return head["timestamp"]
    # Prague messages require their own block. Other previews keep the head time.
    if type(transactions) is list and len(transactions) == 1:
        item = _object(transactions[0], label="transaction envelope")
        body = _object(item.get("body"), label="transaction body")
        projected = preview_intent_time(ledger, body)
        if projected is not None:
            timestamp, _ = projected
            return timestamp
    return head["timestamp"]


def preview_at_head(ledger, transactions):
    """Check pending intents without letting a transient clock fault erase them."""
    if not ledger.requires_certified_time:
        return ledger.prepare_block(transactions)
    return ledger.prepare_block(transactions, timestamp=_preview_timestamp(ledger, transactions))


def check_vote(ledger, body, clock):
    if ledger.requires_certified_time:
        policy = ledger.genesis[FIELD]
        check_local(policy, body["timestamp"], clock.observe(policy["max_clock_error"]))
