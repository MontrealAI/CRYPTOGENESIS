"""Inactive LIGHT relay for a verified same-height renewal. No signer or grant path.

Caller serializes ordinary publications and holds the existing exclusive lock.
The sender uses the native LockedProjection. The receiver's approval callback
must be independent of the data stream, current, protected and fail closed on
lease loss, STOP or interference. Neither endpoint derives trust from a frame.
"""
import json
from hashlib import sha256
from threading import Lock

from public_view import LockedProjection, cid, encode, need


def decode(raw):
    need(type(raw) is bytes)
    value = json.loads(raw)
    need(encode(value) == raw)
    return value


def single(feed):
    doc = decode(feed)
    need(set(doc) == {"schema", "entries"} and doc["schema"] == "node-native-feed-2")
    entry, = doc["entries"]
    need(set(entry) == {"chain", "height", "tip", "ids", "cid"})
    need(type(entry["height"]) is int and entry["height"] >= 5 and len(entry["ids"]) == 1)
    return entry


def change(old, new):
    """Preserve the entire previous set, including earlier tip revisions."""
    feed, objects = old
    updated, after = new
    prior, entry = single(feed), single(updated)
    need(entry == dict(prior, cid=entry["cid"]) and prior["cid"] != entry["cid"])
    need(objects.items() <= after.items())
    left, right = (decode(after[x["cid"]]) for x in (prior, entry))
    need(right == dict(left, receipts=right["receipts"], checkpoints=right["checkpoints"]))
    names = {entry["cid"], right["receipts"], right["checkpoints"]}
    need(len(names) == 3 and after.keys() - objects.keys() == names)
    delta = {k: after[k] for k in names}
    need(all(0 < len(v) <= 1048576 and cid(v) == k for k, v in delta.items()))
    a, b = (decode(after[x["checkpoints"]])["statement"] for x in (left, right))
    need(a["issued_at"] < b["issued_at"] < a["valid_until"] < b["valid_until"])
    need(b == dict(a, issued_at=b["issued_at"], valid_until=b["valid_until"]))
    need(entry["tip"] == b["block_id"] and entry["height"] == b["height"]
         and entry["chain"] == b["chain_id"])
    return delta


def commitment(feed):
    """Public feed commitment. The CID tree commits to the exact proof bytes."""
    single(feed)
    return sha256(b"LIGHT-read-only-feed-v1\0" + feed).hexdigest()


class Reader:
    """One height per instance. A failed receive requires a fresh verified snapshot."""

    def __init__(self, snapshot, approved):
        self._lock = Lock()
        self._approved = approved
        feed, objects = snapshot
        need(all(cid(v) == k for k, v in objects.items()))
        need(commitment(feed) == approved())
        self._value = feed, dict(objects)

    def snapshot(self):
        with self._lock:
            need(self._value is not None)
            feed, objects = self._value
            need(commitment(feed) == self._approved())
            return feed, dict(objects)

    def receive(self, stream):
        with self._lock:
            old, self._value = self._value, None
            need(old is not None)
            expected = self._approved()
            raw = stream.read(16384)
            need(0 < len(raw) <= 16384)
            header = decode(raw)
            need(set(header) == {"feed", "objects"})
            feed, names = encode(header["feed"]), header["objects"]
            need(commitment(feed) == expected and names == sorted(set(names)) and len(names) == 3)
            changes = {k: stream.read(1048576) for k in names}
            value = feed, {**old[1], **changes}
            need(change(old, value) == changes and self._approved() == expected)
            stream.write(sha256(raw).hexdigest().encode())
            need(self._approved() == expected)
            self._value = value


def _synchronize(publisher, projection, *, deliver=None, observed=None):
    need(type(projection) is LockedProjection and publisher.ready is True)
    need((deliver is None) != (observed is None))
    publisher.window.guard()
    old = encode(dict(schema="node-native-feed-2", entries=[publisher.entry])), publisher.objects
    feed, snapshot = projection.snapshot()
    # Preserve superseded proofs at prior heights that are outside this journal.
    previous = single(old[0])["cid"]
    need(previous in snapshot and old[1][previous] == snapshot[previous])
    need(all(old[1][k] == v for k, v in snapshot.items() if k in old[1]))
    after = {**old[1], **snapshot}
    delta = change(old, (feed, after))
    entry = single(feed)
    need(entry["ids"][0] in publisher.ids)
    publisher.window.guard()
    need(projection.snapshot() == (feed, snapshot))
    if deliver is not None:
        need(deliver(feed, delta) is True)
    else:
        need(observed() == (feed, after))
    publisher.window.guard()
    need(projection.snapshot() == (feed, snapshot))
    need(publisher.objects is old[1] and publisher.entry == single(old[0]))
    publisher.entry, publisher.objects = entry, after
    return commitment(feed)


def publish(publisher, projection, deliver):
    """Keep admission closed during delivery and on failure. Send exactly once."""
    return _synchronize(publisher, projection, deliver=deliver)


def recover_delivery(publisher, projection, observed):
    """Reconcile a lost acknowledgement under the same lock. No repeated send."""
    return _synchronize(publisher, projection, observed=observed)


def install_locked(publisher, receiver, public_view):
    """Resume ordinary H+1 delivery only after both views agree. Caller holds the lock."""
    publisher.window.guard()
    need(type(receiver) is Reader)
    prior = public_view.snapshot()
    feed, objects = receiver.snapshot()
    change(prior, (feed, objects))
    need(single(feed) == publisher.entry and objects == publisher.objects)
    publisher.window.guard()
    need(receiver.snapshot() == (feed, objects) and public_view.snapshot() is prior)
    public_view.value = feed, objects


def original_receipt(port, current, original, anchor, txid):
    """Verify against the exact retained H5 trust point and the renewed native read.

    The caller has authenticated the complete renewal lineage. Never substitute
    the newest head for the original pin. Keep the original and feed immutable.
    """
    need(anchor["height"] == 5 and len(original["seals"]) == 5)
    need(current["profile"] == original["profile"] and current["seals"][:5] == original["seals"])
    need(all(current[k][:4] == original[k][:4] for k in ("checkpoints", "receipts")))
    frozen = dict(current, **{k: original[k] + current[k][5:] for k in ("checkpoints", "receipts")})
    receipt = port.payment_receipt(frozen, anchor, txid)
    # Replay both complete histories, including the actual current H5 proof.
    previous, latest = [port.replay(port.decode_parts(x), False)["rows"] for x in (frozen, current)]
    need(len(latest) == len(previous) and receipt["height"] > 5)
    need(previous[:4] == latest[:4] and previous[5:] == latest[5:])
    need(dict(previous[4], settlements=latest[4]["settlements"]) == latest[4])
    return receipt
