"""Offline cost envelope. Never assume an unknown rate or expense is zero."""
from fractions import Fraction as F
import json
import sys

# Each line is one non-overlapping expense in the same operator-chosen minor unit.
LINES = (
    "compute", "storage_and_replicas", "bandwidth_and_relays", "power",
    "hardware_amortization", "custody_and_fencing", "support_and_review",
    "recovery_and_retries", "downtime_and_delay", "financing", "other",
)


def quote(expenses, useful):
    """Fully loaded ratio for a matched interval and a defined outside boundary."""
    if type(useful) is not int or useful < 0 or set(expenses) != set(LINES):
        raise ValueError("useful operation count or expense inventory")
    if not all(x is None or type(x) is int and x >= 0 for x in expenses.values()):
        raise ValueError("expected nonnegative integer minor units or null")
    observed = sum(x for x in expenses.values() if x is not None)
    missing = sorted(k for k, v in expenses.items() if v is None)
    return {
        "useful": useful, "known_subtotal": observed, "missing": missing,
        "per_useful_exact": str(F(observed, useful)) if useful and not missing else None,
    }


def loads():
    """Capacity sensitivity for a queue of matched, independent, ready instructions."""
    rows = []
    for demand in (0, 1, 9, 10, 12, 64, 576, 1_000_000):
        rows.append({"instructions": demand, "one_each": demand,
                     "nine_each": (demand+8)//9, "sixty_four_each": (demand+63)//64})
    return rows


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("repeated expense or input")
    return result


if __name__ == "__main__":
    data = json.load(sys.stdin, object_pairs_hook=unique)
    print(json.dumps(quote(data["expenses"], data["useful"]), sort_keys=True))
