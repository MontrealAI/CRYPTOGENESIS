"""Check the exact reviewed mathematical statement file and each kernel-reported axiom set."""
import hashlib
import re
import sys
from pathlib import Path

REVIEWED_SOURCE = "5a09055d9e445a8f36c8ce8784e2b0b3f0c472d6bdb4f32a904ca3f87ef94b04"
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
PREFIX = "SovereignCapacity."
NAMES = (
    "every_resource_counted", "vec_le_trans", "gas_frontier_measured",
    "gas_frontier_remaining", "gas_frontier_block", "ethereum_frontier_cap",
    "gas_frontier_maximal", "native_frontier_unbounded", "native_can_exceed_ethereum",
    "vector_frontier_measured", "vector_frontier_block", "vector_frontier_maximal",
    "aggregate_le", "block_no_overreservation", "weighted_monotone",
    "fee_no_overcharge", "fee_conservation", "exhausting_reservation_refund_zero",
)

def check(source, log):
    if hashlib.sha256(source).hexdigest() != REVIEWED_SOURCE:
        raise ValueError("Reviewed Lean source changed; theorem review required")
    rows = {}
    for line in log.splitlines():
        if not line.startswith("'" + PREFIX):
            continue
        match = re.fullmatch(r"'SovereignCapacity\.([a-z_]+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])", line)
        if not match:
            raise ValueError("Malformed kernel report")
        name, raw = match.groups()
        axioms = set(raw.split(", ")) if raw else set()
        if name in rows or name not in NAMES or not axioms <= ALLOWED:
            raise ValueError("Unexpected theorem, duplicate or non-approved axiom: " + line)
        rows[name] = axioms
    if set(rows) != set(NAMES):
        raise ValueError("Missing reviewed theorem")
    return len(rows)

if __name__ == "__main__":
    source, log = map(Path, sys.argv[1:])
    print(f"{check(source.read_bytes(), log.read_text())}/{len(NAMES)} reviewed kernel declarations and approved axiom sets PASS")
