"""Deterministic Unix-second slots and conservative live signer clock checks."""

import time

from .ledger import LedgerError, _integer, _object


FIELD = "certified_time"
MAX_UTC = 253_402_300_799
NS_PER_SECOND = 1_000_000_000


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
    return ledger.prepare_block(transactions, timestamp=timestamp)


def preview_at_head(ledger, transactions):
    """Check pending intents without letting a transient clock fault erase them."""
    if not ledger.requires_certified_time:
        return ledger.prepare_block(transactions)
    return ledger.prepare_block(transactions, timestamp=ledger._state[FIELD]["timestamp"])


def check_vote(ledger, body, clock):
    if ledger.requires_certified_time:
        policy = ledger.genesis[FIELD]
        check_local(policy, body["timestamp"], clock.observe(policy["max_clock_error"]))
