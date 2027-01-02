"""Check the exact reviewed mathematical statement file and each kernel-reported axiom set."""
import hashlib
import re
import sys
from pathlib import Path

REVIEWED_SOURCE = "27f43a035ca9acd1e40ff596c316a17aedc9a3eb65fa26d30bdf6fdf4b73ef07"
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
PREFIX = "SovereignV6."
NAMES = ('accepted_next_height', 'accepted_preserves_origin_supply_history', 'stale_predecessor_refused', 'altered_checkpoint_refused', 'old_activation_refused', 'no_authorization_bypass', 'unqualified_policy_refused', 'no_unqualified_resource', 'exact_fee_partition', 'payer_debit_exact', 'fee_only_conservation', 'payment_fee_conservation', 'outage_not_settlement', 'exhaustion_rolls_back', 'revert_rolls_back', 'checked_prefix_within_native_integer')

def check(source, log):
    if hashlib.sha256(source).hexdigest() != REVIEWED_SOURCE:
        raise ValueError("Reviewed Lean source changed; theorem review required")
    rows = {}
    for line in log.splitlines():
        if not line.startswith("'" + PREFIX):
            continue
        match = re.fullmatch(r"'SovereignV6\.([a-z_]+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])", line)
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
