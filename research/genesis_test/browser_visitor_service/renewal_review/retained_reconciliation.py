"""Read-only incident reconciliation for Community TEST 00001. Never authorizes signing."""
import hashlib
import json

STOP = 1798565100
START = 1798219500
LAST = "01eec962ae2a4433d03ee31dbbdbca871aee52e60ca9cf0bc6826b62f28b4b10"
SCOPE = "815d895bbc14e2651fa2a6bb8c549d2fbdb3a094c911742e2d3d697a61e27d81"
OWNER = ("bff273e82ebf460a8ae2a73807a29f8aa57c3c7a1ed544b6d63adef5cb8cf170",
         "84043cb1ba8967c806e20c17689dbe8ce2f3be351fc18a50a5572e34450f3995",
         "4c6fa26ef559af7ea269435a671476f1f9ae79d9cc4a27257d2fe3f4069d14a7")


def pin(x, suffix=b""):
    raw = json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw + suffix).hexdigest()


def need(ok):
    if not ok:
        raise ValueError("H5 recovery hold")


def reconcile(checkpoint, acks, completed, publication, now, stop):
    need(type(stop) is int and stop == STOP and type(now) is int and START <= now < stop)
    return historical_match(checkpoint, acks, completed, publication, now)


def historical_match(checkpoint, acks, completed, publication, now):
    """Authenticate an expired record, even after STOP. No lease selection."""
    need(type(now) is int and START <= now)
    need(pin(checkpoint) == LAST and publication["checkpoint"] == LAST)
    need(type(acks) is dict and type(completed) is dict)
    stmt = checkpoint["statement"]
    need(stmt["height"] == 5 and stmt["valid_until"] <= now)
    need(set(acks) == {"seat-a", "seat-b", "seat-c", "seat-d"} and pin(acks) == pin(completed))
    need(len({r["identity"] for r in acks.values()}) == 4)
    run = acks["seat-a"]["run"]
    rows = {}
    for seat, r in acks.items():
        need(r["seat"] == seat and r["run"] == run and r["stop"] == START + 5*3200 + 3300)
        need(r["checkpoint"] == LAST and type(r["height"]) is int and r["height"] == 5)
        need(r.get("pending", []) == [] and r.get("active_round", False) is False)
        need(r["tip"] == stmt["block_id"] and r["state"] == stmt["state_root"])
        rows[seat] = dict(seat=seat, identity=r["identity"], height=5, pending=[],
            tip=r["tip"], state=r["state"],
            runtime="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984",
            profile="b3d925ebc9b688b29359b250f4c5a019e4bb9d8821b0fe84193b8505f5572b2d")
    report = dict(run=run, stop=acks["seat-a"]["stop"], height=5, checkpoint=LAST,
                  tip=stmt["block_id"], state=stmt["state_root"], rows=rows)
    hashes = (pin(dict(report=report, checkpoint=checkpoint, seal=None), b"\n"),
              pin(dict(scope=SCOPE, kind="window", slot=run, ref=SCOPE)),
              pin(dict(scope=SCOPE, kind="renew", slot=run, ref=pin(stmt))))
    need(hashes == OWNER)
    return dict(historical_match=True, height=5, expired=True, stop=STOP, signing=False)
