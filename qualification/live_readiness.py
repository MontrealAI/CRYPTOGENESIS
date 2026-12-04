"""Observe a valueless, time-governed campaign without writing to its peers."""

from hashlib import sha256
from time import monotonic_ns

from cryptogenesis import certified_time
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, _integer
from qualification.live_admission import SUBMISSION_REQUEST
from qualification.public_commerce import pins
from qualification.unified_network import verify_certified


SCHEMA = "cryptogenesis.valueless-live-readiness.v1"


class ReadinessProbe:
    """Reuse a boot-bound clock and verify every new seal seen by the observer."""

    def __init__(self, verified_parent, trusted_head, approval_stage, *, clock,
                 boot_identity, monotonic_read=monotonic_ns):
        if (trusted_head["chain_id"] != verified_parent.chain_id
                or trusted_head["height"] != verified_parent.height + 1):
            raise LedgerError("readiness requires the verified immediate parent of the retained checkpoint")
        self._parent = verified_parent
        self._head = dict(trusted_head)
        self._stage = dict(approval_stage)
        if (self._stage["hold"] != "approval"
                or self._stage["required_same_boot_elapsed_seconds"] != 86_400):
            raise LedgerError("readiness requires the original one-day approval stage")
        _integer(self._stage["exclusive_cutoff_unix_seconds"], 1, certified_time.MAX_UTC, "approval cutoff")
        _integer(self._stage["eligible_attempt_unix_seconds"],
                 self._stage["exclusive_cutoff_unix_seconds"] + 1, certified_time.MAX_UTC,
                 "approval earliest wall-clock eligibility")
        _integer(self._stage["eligible_attempt_monotonic_ns"], 1, label="approval earliest monotonic eligibility")
        self._clock = clock
        self._boot_identity = boot_identity
        self._monotonic_read = monotonic_read
        self._verified_seals = set()

    def _peer(self, network, identity):
        observed = {"identity": identity, "ready": False}
        try:
            before = network._read_status(identity)
            if before is None:
                raise LedgerError("current process status unavailable")
            observed.update(pid=before["pid"], reported_height=before["height"], reported_tip=before["tip"],
                            durable_height=before["store_height"])
            if (type(before["pid"]) is not int or before["pid"] <= 0 or before["active"] is not True
                    or before["height"] != self._head["height"] or before["tip"] != self._head["tip"]
                    or before["store_height"] != self._head["height"]):
                raise LedgerError("current process and durable signer do not match the exact active checkpoint")
            seal = network.fetch(identity, f"/certified/{self._head['height']}")
            if seal is None:
                raise LedgerError("expected certificate unavailable through live peer transport")
            commitment = sha256(canonical(seal)).hexdigest()
            if commitment not in self._verified_seals:
                if pins(verify_certified(self._parent, seal)) != self._head:
                    raise LedgerError("live peer returned a different certified checkpoint")
                # Keep the cache bounded by the observed roster. Different valid
                # phase evidence can certify the same native commitment.
                if len(self._verified_seals) >= self._parent.validator_count:
                    self._verified_seals.clear()
                self._verified_seals.add(commitment)
            observed["verified_seal_sha256"] = commitment
            intake = network.fetch(identity, "/transfer-intake")
            if type(intake) is not list:
                raise LedgerError("live peer intake status unavailable")
            observed["visible_intake_count"] = len(intake)
            pending = network.root / identity / SUBMISSION_REQUEST
            if intake or pending.exists() or pending.is_symlink():
                raise LedgerError("existing intake requires outcome reconciliation")
            if network._read_status(identity) != before:
                raise LedgerError("peer status changed during readiness observation")
            observed["ready"] = True
        except (OSError, ValueError, KeyError, TypeError) as error:
            observed["reason"] = str(error) if isinstance(error, LedgerError) else type(error).__name__
        return observed

    def _time(self, chain):
        observed = {"clock_ready": False, "temporally_eligible": False}
        try:
            if not chain.requires_certified_time:
                raise LedgerError("certified-time policy is inactive at the retained checkpoint")
            if self._boot_identity() != self._stage["collection_boot_identity_sha256"]:
                raise LedgerError("boot identity differs from original approval collection")
            policy = certified_time.config(chain.genesis["certified_time"])
            unix = self._clock.observe(policy["max_clock_error"])
            mono = self._monotonic_read()
            conservative = max(policy["anchor"], chain.state["certified_time"]["timestamp"],
                               unix - policy["max_clock_error"])
            certified_time.check_local(policy, conservative, unix)
            earliest = self._stage["eligible_attempt_unix_seconds"]
            earliest_mono = self._stage["eligible_attempt_monotonic_ns"]
            cutoff = self._stage["exclusive_cutoff_unix_seconds"]
            observed.update(clock_ready=True, observed_unix_seconds=unix, observed_monotonic_ns=mono,
                            conservative_candidate_unix_seconds=conservative,
                            exclusive_certified_cutoff_unix_seconds=cutoff,
                            earliest_wall_unix_seconds=earliest,
                            earliest_monotonic_ns=earliest_mono,
                            temporally_eligible=unix >= earliest and mono >= earliest_mono and conservative > cutoff)
        except (OSError, ValueError, KeyError, TypeError) as error:
            observed["clock_reason"] = str(error) if isinstance(error, LedgerError) else type(error).__name__
        return observed

    def observe(self, network):
        """Return distinct process, history, transport, clock and eligibility results."""
        start = self._monotonic_read()
        chain = network.ledger
        if pins(chain) != self._head or "financial_authority" in chain.genesis:
            raise LedgerError("readiness requires the exact retained valueless campaign checkpoint")
        roster = sorted(chain.state["validators"])
        peers = [self._peer(network, identity) for identity in roster]
        healthy = [peer for peer in peers if peer["ready"]]
        distinct = len({peer["pid"] for peer in healthy})
        network_ready = distinct == len(roster) and len(healthy) == len(roster)
        time = self._time(chain)
        return {"schema": SCHEMA, "checkpoint": dict(self._head), "peers": peers, "expected_peers": len(roster),
                "distinct_ready_processes": distinct, "required_quorum": chain.quorum,
                "observed_quorum_capacity": distinct >= chain.quorum, "network_ready": network_ready, **time,
                "preconditions_met": network_ready and time["clock_ready"] and time["temporally_eligible"],
                "transport": "mutual_tls" if network.client is not None else "local_loopback",
                "observation_duration_ns": self._monotonic_read() - start,
                "scope": "read-only observer-to-peer readiness on the exact existing certified checkpoint",
                "new_quorum_certificate_observed": False, "submits_economic_operations": False}
