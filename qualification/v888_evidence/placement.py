"""Offline capacity planning for the private #354 trial. No operational authority."""
import json
from pathlib import Path
import sys
import time

from continuity import WINDOW
from inventory import pin, require
from verify_reviews import digest_file, read_json, read_policy

VALIDATORS = frozenset("ABCD")
WITNESSES = frozenset(("W1", "W2", "W3"))
SEATS = VALIDATORS | WITNESSES
SUPPORT = frozenset(("installation", "custody", "observer", "reviewer", "shutdown"))


def evidence(folder, digest):
    require(pin(digest))
    path = folder / (digest + ".evidence")
    digest_file(path, digest)
    require(path.stat().st_size > 0)


def coverage(shifts, begin, end):
    """Maximal half-open runs. One vote per seat, even with overlapping shifts."""
    events = {begin: [], end: []}
    for seat, ranges in shifts.items():
        for left, right in ranges:
            a, b = max(begin, left), min(end, right)
            if a < b:
                events.setdefault(a, []).append((seat, 1))
                events.setdefault(b, []).append((seat, -1))
    active = {seat: 0 for seat in SEATS}
    runs = []
    previous = begin
    for instant in sorted(events):
        if (instant > previous and sum(active[v] > 0 for v in VALIDATORS) >= 3
                and sum(active[w] > 0 for w in WITNESSES) >= 2):
            if runs and runs[-1][1] == previous:
                runs[-1][1] = instant
            else:
                runs.append([previous, instant])
        for seat, delta in events[instant]:
            active[seat] += delta
        previous = instant
    return runs


def starts(shifts, runs):
    """Integer UTC start times with quorum throughout and some duty for each seat."""
    choices = [[a, b-WINDOW] for a, b in runs if b-a >= WINDOW]
    for seat in sorted(SEATS):
        # The trial [s,s+WINDOW) intersects [a,b) iff a-WINDOW < s < b.
        spans = []
        for a, b in sorted(shifts.get(seat, [])):
            lo, hi = a-WINDOW+1, b-1
            if spans and lo <= spans[-1][1]+1:
                spans[-1][1] = max(spans[-1][1], hi)
            else:
                spans.append([lo, hi])
        choices = [[max(x, a), min(y, b)] for x, y in choices for a, b in spans
                   if max(x, a) <= min(y, b)]
    return choices


def assess(folder, expected, as_of):
    plan = read_json(folder / "placement.json", expected)
    require(set(plan) == {"schema", "policy", "begin", "end", "seats", "support"})
    require(plan["schema"] == "sovereign.test.placement.v1" and pin(plan["policy"]))
    policy = read_policy(folder / "policy.json", plan["policy"])
    begin, end = plan["begin"], plan["end"]
    require(all(type(t) is int for t in (begin, end, as_of, policy["start"], policy["end"])))
    require(0 <= policy["start"] <= begin < end < policy["end"] and as_of >= 0)
    seats, support = plan["seats"], plan["support"]
    require(type(seats) is dict and seats.keys() <= SEATS)
    require(type(support) is dict and support.keys() <= SUPPORT)
    files = set()
    controls = set()
    credentials = {policy["producer"], policy["reviewer"]}
    shifts = {}

    def bind(receipt):
        evidence(folder, receipt)
        require(receipt not in files)
        files.add(receipt)

    for item in support.values():
        bind(item)
    for seat, row in seats.items():
        require(type(row) is dict and set(row) == {
            "control", "credential", "consent", "independent", "non_aws",
            "incremental_cents", "review", "shifts"})
        require(row["consent"] is True and row["independent"] is True)
        require(type(row["non_aws"]) is bool and (seat not in VALIDATORS or row["non_aws"]))
        require(type(row["incremental_cents"]) is int and row["incremental_cents"] == 0)
        for field, seen in (("control", controls), ("credential", credentials)):
            value = row[field]
            require(pin(value) and value not in seen)
            seen.add(value)
        bind(row["review"])
        periods = row["shifts"]
        require(type(periods) is list and periods)
        for period in periods:
            require(type(period) is list and len(period) == 2 and all(type(t) is int for t in period))
            require(0 <= period[0] < period[1])
        shifts[seat] = periods
    missing = sorted((SEATS - seats.keys()) | (SUPPORT - support.keys()))
    runs = coverage(shifts, max(as_of, begin), end) if as_of < end else []
    # A quorum can be scheduled without a fully enrolled roster. Do not conflate them.
    possible = [] if missing else starts(shifts, runs)
    report = dict(validator_records=len(VALIDATORS & seats.keys()),
                  witness_records=len(WITNESSES & seats.keys()), missing=missing,
                  longest_quorum_seconds=max((b-a for a, b in runs), default=0),
                  earliest_planned_start=possible[0][0] if possible else None,
                  latest_planned_start=possible[-1][1] if possible else None,
                  planned_start_ranges=possible,
                  scope="declared coverage and file integrity only",
                  independent_custody="EXTERNAL REVIEW REQUIRED",
                  authorization="NONE", live_qualification="HOLD")
    return plan, possible, report


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: placement.py DIRECTORY PLACEMENT_SHA256")
    try:
        _, runs, summary = assess(Path(sys.argv[1]), sys.argv[2], int(time.time()))
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        sys.exit("HOLD | invalid placement evidence")
    print(json.dumps(summary))
    sys.exit(0 if runs else 2)
