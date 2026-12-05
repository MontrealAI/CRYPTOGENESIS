"""Record and replay continuous, valueless native finality under a pinned stress plan."""

from argparse import ArgumentParser
from hashlib import sha256
from os import fsync
from pathlib import Path
import re
from time import monotonic_ns

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.ledger import LedgerError, _integer, _object
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger


PLAN_FIELDS = {"schema", "source", "chain_id", "min_duration_ns", "max_sample_gap_ns",
               "max_finality_gap_ns", "min_finalized", "max_degraded_samples"}
SAMPLE_FIELDS = {"elapsed_ns", "expected_height", "peers"}
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")
SAMPLE_BYTES = 8192


def exact_sha(value, size=64):
    if type(value) is not str or not re.fullmatch(r"[0-9a-f]{" + str(size) + "}", value):
        raise LedgerError("malformed SHA-identified input")
    return value


def plan_bytes(value):
    _object(value, PLAN_FIELDS, "stress plan")
    if value["schema"] != "sovereign.valueless-stress-observer.v1":
        raise LedgerError("unsupported stress plan")
    exact_sha(value["source"], 40)
    for key in ("min_duration_ns", "max_sample_gap_ns", "max_finality_gap_ns", "min_finalized"):
        _integer(value[key], 1, label=key)
    _integer(value["max_degraded_samples"], label="maximum degraded samples")
    return canonical(value)


def bounded_read(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise LedgerError("retained file exceeds its byte bound")
    return data


class Observation:
    """Advance only on exact, consecutively authenticated peer certificates."""

    def __init__(self, directory, genesis, plan):
        self.directory = directory
        plan_bytes(plan)
        self.plan = plan
        self.ledger = StandardNativeLedger(genesis, StandardCrypto())
        if self.ledger.chain_id != plan["chain_id"] or "financial_authority" in genesis:
            raise LedgerError("stress observation requires the registered valueless genesis")
        self.roster = frozenset(self.ledger.state["validators"])
        self.sequence = 0
        self.previous = 0
        self.last_finality = 0
        self.max_gap = 0
        self.max_finality_gap = 0
        self.degraded = 0
        self.min_responding = len(self.roster)
        self.proofs = {}

    def observe(self, row):
        _object(row, SAMPLE_FIELDS, "stress observation")
        elapsed = _integer(row["elapsed_ns"], label="elapsed monotonic nanoseconds")
        if (not self.sequence and elapsed != 0) or (self.sequence and elapsed <= self.previous):
            raise LedgerError("stress evidence does not start at zero and progress monotonically")
        height = _integer(row["expected_height"], self.ledger.height + 1, self.ledger.height + 1,
                          "consecutive observed height")
        responses = _object(row["peers"], self.roster, "registered peer observations")
        unique = {exact_sha(ref) for ref in responses.values() if ref is not None}
        verified = []
        for ref in sorted(unique):
            data = bounded_read(self.directory / "seals" / (ref + ".json"), MAX_BYTES)
            if sha256(data).hexdigest() != ref:
                raise LedgerError("observed certificate SHA-256 mismatch")
            if ref not in self.proofs:
                self.proofs[ref] = verify_certified(self.ledger, loads(data))
            verified.append(self.proofs[ref])
        if verified:
            candidate = verified[0]
            if any(chain.tip != candidate.tip or chain.state_commitment() != candidate.state_commitment()
                   for chain in verified[1:]):
                raise LedgerError("observed conflicting certified commitments")
            if candidate.height != height or candidate.state["validators"] != self.ledger.state["validators"]:
                raise LedgerError("certificate represents another height or changes the registered roster")
        self.sequence += 1
        self.max_gap = max(self.max_gap, elapsed - self.previous)
        self.max_finality_gap = max(self.max_finality_gap, elapsed - self.last_finality)
        self.previous = elapsed
        responding = sum(value is not None for value in responses.values())
        # A deliberate height-zero baseline does not request a non-existent certificate.
        if self.sequence > 1:
            self.degraded += int(responding < self.ledger.quorum)
            self.min_responding = min(self.min_responding, responding)
        elif verified:
            raise LedgerError("stress baseline must precede the registered workload")
        if verified:
            self.last_finality = elapsed
            self.ledger = candidate
            self.proofs.clear()

    def verdict(self):
        plan = self.plan
        checks = {
            "duration": self.previous >= plan["min_duration_ns"],
            "sampling_gap": self.max_gap <= plan["max_sample_gap_ns"],
            "finality_gap": self.max_finality_gap <= plan["max_finality_gap_ns"],
            "finalized_blocks": self.ledger.height >= plan["min_finalized"],
            "degraded_samples": self.degraded <= plan["max_degraded_samples"],
        }
        return {"status": "PASS" if all(checks.values()) else "FAIL", "checks": checks,
                "source": plan["source"], "chain_id": self.ledger.chain_id, "tip": self.ledger.tip,
                "root": self.ledger.state_commitment(), "finalized_height": self.ledger.height,
                "samples": self.sequence, "observed_elapsed_ns": self.previous,
                "max_sample_gap_ns": self.max_gap, "max_finality_gap_ns": self.max_finality_gap,
                "degraded_samples": self.degraded, "minimum_peer_responses": self.min_responding,
                "scope": "native finality and observer-reported timing under common administration"}


class Recorder:
    """Write same-boot monotonic observations and content-addressed certificate bytes."""

    def __init__(self, directory, genesis, plan):
        self.observer = Observation(directory, genesis, plan)
        self.directory = directory
        directory.mkdir(mode=0o700)
        (directory / "seals").mkdir(mode=0o700)
        (directory / "plan.json").write_bytes(plan_bytes(plan))
        (directory / "genesis.json").write_bytes(canonical(genesis))
        self.boot = BOOT_ID.read_text()
        self.start = monotonic_ns()
        self._append(dict.fromkeys(self.observer.roster), 0)

    def _append(self, peers, elapsed):
        row = {"elapsed_ns": elapsed, "expected_height": self.observer.ledger.height + 1, "peers": peers}
        self.observer.observe(row)
        with (self.directory / "observations.jsonl").open("ab") as stream:
            stream.write(canonical(row) + b"\n")
            stream.flush()
            fsync(stream.fileno())

    def sample(self, fetch):
        height = self.observer.ledger.height + 1
        responses = {}
        for identity in sorted(self.observer.roster):
            seal = fetch(identity, f"/certified/{height}")
            if seal is None:
                responses[identity] = None
                continue
            data = canonical(seal)
            ref = sha256(data).hexdigest()
            try:
                with (self.directory / "seals" / (ref + ".json")).open("xb") as stream:
                    stream.write(data)
                    stream.flush()
                    fsync(stream.fileno())
            except FileExistsError:
                pass  # Observation hashes the exact existing bytes again before accepting.
            responses[identity] = ref
        if BOOT_ID.read_text() != self.boot:
            raise LedgerError("sampling host changed boot")
        self._append(responses, monotonic_ns() - self.start)
        return self.observer.verdict()


def verify(directory, expected_plan_sha, expected_journal_sha):
    plan_data = bounded_read(directory / "plan.json", SAMPLE_BYTES)
    if sha256(plan_data).hexdigest() != exact_sha(expected_plan_sha):
        raise LedgerError("stress plan differs from its retained SHA-256")
    plan = loads(plan_data)
    observer = Observation(directory, loads(bounded_read(directory / "genesis.json", MAX_BYTES)), plan)
    digest = sha256()
    with (directory / "observations.jsonl").open("rb") as stream:
        while line := stream.readline(SAMPLE_BYTES + 1):
            if len(line) > SAMPLE_BYTES or not line.endswith(b"\n"):
                raise LedgerError("partial or oversized stress journal record")
            digest.update(line)
            observer.observe(loads(line))
    if digest.hexdigest() != exact_sha(expected_journal_sha):
        raise LedgerError("stress journal differs from its retained SHA-256")
    return observer.verdict()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--journal-sha256", required=True)
    args = parser.parse_args()
    try:
        result = verify(args.directory, args.plan_sha256, args.journal_sha256)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    print(canonical(result).decode("ascii"))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
