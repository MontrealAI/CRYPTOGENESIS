"""Reduce four authenticated, closed H3 readbacks to the private attach barrier.

Transport, authorization, freshness, and independent derivation of the expected
rows belong to the caller. In particular never build expected from reports.
This helper does not open streams, write a barrier file or attach a seat.
"""
import json

from cryptogenesis.codec import canonical
from payment_provider_stdio import checked_scope, digest, pin
from guarded_h2_round import SEATS, RUNTIME, ensure

EXPECTED = {"device", "package_sha256", "review_sha256", "identity", "profile",
            "binding", "chain", "approval_sha256", "tip", "state", "stored_floor"}
SAFETY = {"status":"verified", "authority":False, "runtime":RUNTIME, "height":3,
          "pending":[], "active_round":False, "runtime_inventory_verified":True,
          "mount_read_only":True}


def parse_report(raw):
    ensure(type(raw) is bytes and 0 < len(raw) <= 16384 and raw.endswith(b"\n")
           and raw.count(b"\n") == 1, "expected one bounded diagnostic stdout line")
    def unique(pairs):
        keys = dict(pairs)
        ensure(len(keys) == len(pairs), "duplicate diagnostic field")
        return keys
    result = json.loads(raw, object_pairs_hook=unique)
    ensure(type(result) is dict and raw == canonical(result) + b"\n",
           "diagnostic stdout not canonical")
    return result


def bind_reports(scope, scope_pin, replies, expected, *, now):
    """Return (cohort evidence, canonical operator record), not permission."""
    scope = checked_scope(scope, scope_pin)
    ensure(type(now) is int and now < scope["stop"], "private H4 window closed")
    ensure(type(replies) is dict and type(expected) is dict
           and set(replies) == set(expected) == set(SEATS),
           "require exactly four closed, authenticated channels")
    records = {}
    for seat in SEATS:
        want = expected[seat]
        ensure(type(want) is dict and set(want) == EXPECTED
               and want["device"] == scope["devices"][seat]
               and want["tip"] == scope["h3_tip"]
               and all(type(value) is str and value and len(value) <= 256
                       for value in want.values())
               and all(pin(want[key]) for key in
                       ("device", "package_sha256", "review_sha256", "binding",
                        "profile", "approval_sha256", "stored_floor")),
               "incomplete independent seat pins")
        reply = parse_report(replies[seat])
        row = {k:v for k,v in want.items() if k != "device"}
        row.update(SAFETY, seat=seat)
        wanted = {"device":want["device"], "report":row}
        ensure(canonical(wanted) == canonical(reply), "seat readback or original floor changed")
        records[seat] = reply
    for k in ("identity", "binding", "approval_sha256"):
        ensure(len({expected[seat][k] for seat in SEATS}) == 4,
               "original seat identity reused")
    for k in ("package_sha256", "review_sha256", "profile", "chain", "tip",
              "state", "stored_floor"):
        ensure(len({expected[seat][k] for seat in SEATS}) == 1, "mixed original floors")
    evidence = {"scope":scope_pin, "seats":records}
    return evidence, canonical({"scope":scope_pin, "run":scope["run"],
                                "reports":digest(evidence)}) + b"\n"
