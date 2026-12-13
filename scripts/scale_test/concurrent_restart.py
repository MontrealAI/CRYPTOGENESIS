"""Offline TEST public restart experiment. Never installed in a voter or controller."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from copy import copy
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from threading import local
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualification.component_consensus import ComponentCrypto
from qualification.unified_rules import StandardNativeLedger
import restart_probe

PIN = "ec5a9ef31f9828c140e655ff4c950cd8f2b2a49f95bb997583f2080b0ffe987d"


class Replies:
    """Futures are scoped to one quorum. Match the entire unmodified tuple."""
    def __init__(self, backend, jobs):
        self.backend = backend
        self.jobs = jobs

    def verify(self, algorithm, public, signature, message):
        key = algorithm, public, signature, message
        task = self.jobs.pop(key, None)
        if task is None:
            return self.backend.verify(*key)
        ok, hits, cpu = task.result()
        self.backend.verification_calls += 1
        self.backend.verification_cache_hits += hits
        self.backend.verification_backend_cpu_ns += cpu
        return ok


def inputs(state, approvals, message):
    members = state["validators"]
    if (type(approvals) is not dict or type(message) is not bytes or
            len(approvals) != 2 * len(members) // 3 + 1 or state["retired_families"] != ["elliptic-curve"]):
        return []
    checks = []
    for role, signatures in approvals.items():
        if role not in members or type(signatures) is not dict:
            return []
        policy = members[role]
        if (set(signatures) != {"ml-dsa-65", "slh-dsa-sha2-128f"} or
                set(signatures) != set(policy["keys"]) or policy["threshold"] != len(signatures)):
            return []
        for name, signature in signatures.items():
            if type(signature) is not str:
                return []
            checks.append((name, policy["keys"][name], signature, message))
    return checks


@contextmanager
def overlap(library, width, counts):
    original = StandardNativeLedger._quorum
    slot = local()

    def execute(key):
        if not hasattr(slot, "crypto"):
            slot.crypto = ComponentCrypto(library)
        c = slot.crypto
        hits, cpu = c.verification_cache_hits, c.verification_backend_cpu_ns
        valid = c.verify(*key)
        return valid, c.verification_cache_hits-hits, c.verification_backend_cpu_ns-cpu

    def quorum(chain, state, approvals, message, **options):
        if (type(chain) is StandardNativeLedger and type(chain.crypto) is ComponentCrypto
                and chain.committee_test and not options.get("governance")
                and options.get("retirement") in (None, ["elliptic-curve"])):
            checks = inputs(state, approvals, message)
            if checks and len(checks) == len(set(checks)):
                # All validation still happens in the original quorum and
                # authorization methods. Only independent provider calls move.
                view = copy(chain)
                jobs = {key: executor.submit(execute, key) for key in checks}
                view.crypto = Replies(chain.crypto, jobs)
                result = original(view, state, approvals, message, **options)
                if jobs:
                    raise ValueError("a submitted verification went unused")
                counts["quorums"] += 1
                counts["signatures"] += len(checks)
                return result
        return original(chain, state, approvals, message, **options)

    with ThreadPoolExecutor(max_workers=width) as executor, patch.object(StandardNativeLedger, "_quorum", quorum):
        yield


def measure(native, width, library):
    raw = (native / "cold-proof-recovery.json").read_bytes()
    if sha256(raw).hexdigest() != PIN or not 1 <= width <= len(os.sched_getaffinity(0)):
        raise ValueError("wrong original checkpoint or unavailable CPUs")
    target = json.loads(raw)["checkpoint"]
    counts = dict(quorums=0, signatures=0)
    with (overlap(library, width, counts) if width > 1 else nullcontext()):
        row = restart_probe.probe(native, "seat-3", library, target)
    if (row["height"] != 500 or row["verification_calls"] != 15054 or row["verification_cache_hits"]
            or (width > 1 and not counts["quorums"])):
        raise ValueError("unexpected installed verifier coverage", counts, row["verification_calls"], row["verification_cache_hits"])
    row.update(width=width, parallel=counts, qualification_credit=False, audit_sha256=PIN,
               source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
               probe_sha256=sha256(Path(restart_probe.__file__).read_bytes()).hexdigest(),
               provider_sha256=sha256(library.read_bytes()).hexdigest())
    return row


if __name__ == "__main__":
    if not sys.flags.isolated or not __debug__:
        raise ValueError("isolated Python required")
    print(json.dumps(measure(Path(sys.argv[1]), int(sys.argv[2]),
                             Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"])), sort_keys=True))
