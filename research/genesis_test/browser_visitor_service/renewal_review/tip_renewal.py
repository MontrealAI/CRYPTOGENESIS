"""Offline current-tip proof replacement for the disposable LIGHT H6/H7 fixture.

No signer service, wire protocol, production publication or activation changes.
The verifier takes an already signed bundle and independently retained pins.
Only the lab adapter below creates a new checkpoint, with disposable identities.
"""
import sys
import time

import lab_ledger as f


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def verify_extension(payload, checkpoint, *, floor, current, now, stop):
    """Return a new public history after full replay on both sides of the change."""
    need(type(now) is int and type(stop) is int and now < stop, "STOP")
    need(type(current["height"]) is int and current["height"] in (6, 7) and
         floor["height"] == 5 and current["chain"] == floor["chain"] and
         current["pin"] == floor["pin"], "unexpected reader pins")
    need(set(payload) == {"profile", "seals", "receipts", "checkpoints"}, "public parts")
    data = f.port.decode_parts(payload)
    before = f.port.Reader(data, current)
    need(before.rows[4]["receipt"]["block_hash"] == floor["tip"] and
         f.port.digest(data["checkpoints"][4]) == floor["head"], "changed H5 floor")
    head = before.current
    policy, pin = data["policy"], floor["pin"]
    f.history.require_dual_family_witnesses(policy)
    previous = before.last
    need(policy["witness_threshold"] == 2 and len(policy["witnesses"]) == 3 and
         len(previous["approvals"]) == len(checkpoint["approvals"]) == 2, "witness scope")
    old, new = previous["statement"], checkpoint["statement"]
    need(old["issued_at"] < new["issued_at"] <= now < old["valid_until"], "discontinuous issuance")
    need(new["valid_until"] > max(stop, old["valid_until"]), "lease must extend beyond STOP")
    # Reader checks old signatures at their actual issuance. Verify new signatures
    # against that retained anchor and the current clock, before creating a proof.
    anchor, keys = f.history.authenticate(policy, pin, checkpoint, backend=f.c,
        previous=before.anchor, at_unix=now, minimum_height=head.height)
    need(anchor == dict(before.anchor, issued_at=new["issued_at"]), "changed history")
    block = data["seals"][-1]["native_block"]
    f.history._observes_history(keys, anchor)(head, block)
    txid, = before.rows[-1]["ids"]
    packet = f.port.submission.browser_settlement(head, checkpoint, lambda h: block["body"],
                                                  txid, head.height, at_unix=now)
    proof = [dict(packet=packet, certificate=block["certificate"])]
    candidate = dict(payload, checkpoints=[*payload["checkpoints"][:-1], f.wire(checkpoint)],
                     receipts=[*payload["receipts"][:-1], f.wire(proof)])
    after = f.port.Reader(f.port.decode_parts(candidate), dict(current, head=f.port.digest(checkpoint)))
    original, renewed = before.rows[-1], after.rows[-1]
    need(before.rows[:-1] == after.rows[:-1] and
         original["settlements"] != renewed["settlements"] and
         dict(original, settlements=renewed["settlements"]) == renewed and
         after.current.state_commitment() == head.state_commitment() and
         all(len(r["validators"]) == 4 and len(r["certificate"]) >= 3 and
             sum(a[0] for a in r["accounts"].values()) == 10000 for r in after.rows),
         "changed certified history")
    return candidate, dict(height=head.height, txid=txid,
                           prior_digest=original["settlements"][0], digest=renewed["settlements"][0])


def renew_fixture(lab, channel, *, exercise=False):
    """Replace only the disposable fixture snapshot while the test driver is idle.

    The real PublicView.receive remains strictly append-only. A disposable
    receiver verifies and durably commits before the view is switched.
    """
    from feed_lab import Channel
    need(type(lab) is f.Lab and type(channel) is Channel and channel.lab is lab, "fixture only")
    with lab._lock:
        pub, publisher = channel.pub, channel.publisher
        need(channel.open and publisher.ready and lab.head.height in (6, 7), "fixture status")
        window = channel.window
        stop = window.stop
        floor, current = dict(lab.floor), lab.reader_pins()
        original = channel.fetch()
        need(original == lab.payload(), "unexpected published history")
        source = channel.view.snapshot()
        feed, objects = source
        entry = publisher.entry
        need(pub.parse(feed) == dict(schema="node-native-feed-2", entries=[entry]) and
             objects == publisher.objects, "unexpected feed")
        old = lab._checkpoints[-1]["statement"]
        deadline = time.monotonic() + 3
        while window.guard() <= old["issued_at"]:
            need(time.monotonic() < deadline, "clock stalled")
            time.sleep(.05)
        need(channel.open and window.guard() < old["valid_until"] and window.stop == stop, "window")
        cp = lab._checkpoint()
        result, report = verify_extension(original, cp, floor=floor, current=current,
                                           now=window.guard(), stop=stop)
        need(entry["chain"] == current["chain"] and entry["height"] == report["height"] and
             entry["tip"] == current["tip"] and entry["ids"] == [report["txid"]], "feed identity")
        chunk = pub.parse(objects[entry["cid"]])
        staged = dict(objects)
        for part in ("checkpoints", "receipts"):
            raw = result[part][-1].encode()
            need(objects[chunk[part]] == original[part][-1].encode() and len(raw) <= 1048576,
                 "tip object")
            chunk[part] = pub.raw_cid(raw)
            staged[chunk[part]] = raw
        raw = pub.encode(chunk)
        new = pub.raw_cid(raw)
        staged[new] = raw
        updated = dict(entry, cid=new)
        next_feed = pub.encode(dict(schema="node-native-feed-2", entries=[updated]))
        need(len(staged) == len(objects) + 3 and channel.view.snapshot() is source and
             publisher.entry == entry and lab.reader_pins() == current and lab.floor == floor and
             channel.open and window.stop == stop and window.guard() < old["valid_until"], "stale fixture")
        from renewal_pipe import deliver
        from hashlib import sha256
        control = dict(floor=floor, current=current, parent=entry["cid"],
                       checkpoint=sha256(f.wire(cp).encode()).hexdigest(), stop=stop)
        delta = {k:v for k,v in staged.items() if k not in objects}
        restored_feed, restored, ack = deliver(pub, channel.directory, control, original,
                                                next_feed, delta, exercise=exercise)
        need(channel.view.snapshot() is source and publisher.entry == entry and
             lab.reader_pins() == current and lab.floor == floor and channel.open and
             window.stop == stop and window.guard() < old["valid_until"], "stale recovery")
        updated, = pub.parse(restored_feed)["entries"]
        restored_chunk = pub.parse(restored[updated["cid"]])
        cp = pub.parse(restored[restored_chunk["checkpoints"]])
        lab._receipts[-1] = f.port.loads(restored[restored_chunk["receipts"]].decode())
        lab._checkpoints[-1] = cp
        publisher.entry, publisher.objects = updated, {**objects, **restored}
        channel.view.value = (restored_feed, publisher.objects)
        need(channel.fetch() == result == lab.payload(), "published history")
        print("PASS independent durable publication", report["height"],
              "acknowledged" if ack else "recovered after lost acknowledgement", flush=True,
              file=sys.stderr)
        return dict(report, old=entry["cid"], new=new)
