"""Check the exact reviewed mathematical statement file and each kernel-reported axiom set."""
import hashlib
import re
import sys
from pathlib import Path

REVIEWED_SOURCE = "eb4d3c3d6abdf352350bc064ddcf9b024ec6afb3c2a72f4dbe05b4d555ea58c9"
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}
PREFIX = "SovereignConstitution."
NAMES = ('intersection_lower', 'intersection_byzantine_bound', 'no_conflicting_quorums', 'four_seat_safety', 'seven_seat_safety', 'vote_count_within_roster', 'no_fifth_old_vote', 'repair_is_minimum', 'no_extra_exceptional_appointments', 'no_repair_from_temporary_absence', 'minimum_does_not_depend_on_exclusion', 'repaired_but_still_no_decision', 'no_decision_without_fresh_votes', 'r318_example', 'allocation_exact', 'founder_exact', 'personal_not_institutional_issuance', 'security_purpose_only', 'purpose_budget_no_overspend', 'allocation_preservation', 'retirement_issuance_conservation', 'burn_never_reopens', 'full_lifetime_ceiling_no_reissue', 'paid_net_from_existing_money_first', 'earned_is_necessary', 'no_repeat_earned_settlement', 'no_settlement_with_hold')

def check(source, log):
    if hashlib.sha256(source).hexdigest() != REVIEWED_SOURCE:
        raise ValueError("Reviewed Lean source changed; theorem review required")
    rows = {}
    for line in log.splitlines():
        if not line.startswith("'" + PREFIX):
            continue
        match = re.fullmatch(r"'SovereignConstitution\.([a-z0-9_]+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])", line)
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
