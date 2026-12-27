"""Offline public projection of a separately pinned LIGHT renewal journal.

Read only. No service, admission, signing or authority to change a checkpoint.
The caller holds the custody lock, supplies an independent current journal pin
and keeps that lock through delivery. A changed height needs a new reviewed base.
"""
from base64 import b32encode
from copy import deepcopy
from hashlib import sha256
import json
from threading import Lock

import light_continuity as journal


def need(condition):
    if not condition:
        raise ValueError("LIGHT renewal projection held")


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def cid(raw):
    return "b" + b32encode(b"\x01\x55\x12\x20" + sha256(raw).digest()).decode().rstrip("=").lower()


def project(payload, summary):
    """Only called on the native verifier's outputs. Recreate the CID closure."""
    n = summary["height"]
    need(summary["signing"] is False and summary["live"] is False)
    names = ("seals", "receipts", "checkpoints")
    need(set(payload) == {"profile", *names} and all(len(payload[k]) == n for k in names))
    objects = {}

    def put(raw):
        need(type(raw) is bytes and 0 < len(raw) <= 1048576)
        key = cid(raw)
        need(objects.setdefault(key, raw) == raw)
        return key

    profile = put(payload["profile"].encode("ascii"))
    previous = None
    for index in range(n):
        parts = {k: put(payload[k][index].encode("ascii")) for k in names}
        chunk = dict(parts, schema="node-native-chunk-1", height=index + 1, profile=profile,
                     previous=previous)
        previous = put(encode(chunk))
    raw = objects[chunk["checkpoints"]]
    need(sha256(raw).hexdigest() == summary["checkpoint"])
    statement = json.loads(raw)["statement"]
    need(statement["height"] == n and json.loads(objects[profile])["chain"] == statement["chain_id"])
    receipt, = json.loads(objects[chunk["receipts"]])
    need(sha256(encode(receipt)).hexdigest() == summary["digest"])
    entry = dict(chain=statement["chain_id"], tip=statement["block_id"], height=n,
                 ids=[summary["txid"]], cid=previous)
    feed = encode(dict(schema="node-native-feed-2", entries=[entry]))
    need(len(feed) <= 16384)
    return feed, objects, entry, chunk, statement


class LockedProjection:
    """Rebuild in private, then publish the verified feed and all prior objects at once."""

    def __init__(self, directory, *, payload, identities, stop, base, scope, guard, current_pin):
        self._args = dict(directory=directory, payload=deepcopy(payload), identities=deepcopy(identities),
                          stop=stop, base=deepcopy(base), scope=scope)
        self._guard, self._pin = guard, current_pin
        self._lock = Lock()
        self._state = None
        self._last = 0
        self._closed = False
        self._seen = None
        self.refresh()

    def _clock(self):
        need(not self._closed)
        self._closed = True
        now = self._guard()
        need(type(now) is int and self._last <= now < self._args["stop"])
        self._last = now
        self._closed = False
        return now

    def _check(self, state):
        need(self._pin() == state["head"])
        need(state["verified_at"] <= self._clock() < state["expires"])

    def refresh(self):
        """Observe only committed records. Any partial or inconsistent read disables this view."""
        with self._lock:
            self._state = None
            self._clock()
            expected = self._pin()
            objects, heads = {}, set()
            prior = None

            def observe(payload, summary):
                nonlocal prior
                feed, snapshot, entry, chunk, statement = project(payload, summary)
                need(summary["renewals"] == len(heads) and summary["head"] not in heads)
                if prior is None:
                    need(summary["head"] == self._args["scope"])
                else:
                    need(entry == dict(prior["entry"], cid=entry["cid"]))
                    need(chunk == dict(prior["chunk"], checkpoints=chunk["checkpoints"],
                                       receipts=chunk["receipts"]))
                    need(summary["prior_digest"] == prior["digest"])
                    new = {entry["cid"], chunk["checkpoints"], chunk["receipts"]}
                    need(len(new) == 3 and snapshot.keys() - objects.keys() == new)
                for key, raw in snapshot.items():
                    need(objects.setdefault(key, raw) == raw)
                heads.add(summary["head"])
                prior = dict(feed=feed, entry=entry, chunk=chunk,
                             expires=min(summary["lease"], statement["valid_until"]),
                             digest=summary["digest"], head=summary["head"],
                             verified_at=summary["verified_at"])

            _, final = journal.recover_locked(**self._args, expected=expected, guard=self._clock,
                                               observe=observe)
            need(prior is not None and prior["head"] == final["head"] == expected)
            need(self._seen is None or self._seen in heads)
            self._check(prior)
            self._seen = expected
            self._state = dict(prior, objects=objects)
            return expected

    def snapshot(self):
        """Return defensive copies compatible with the existing public application."""
        with self._lock:
            state = self._state
            self._state = None
            need(state is not None)
            self._check(state)
            result = state["feed"], dict(state["objects"])
            self._check(state)
            self._state = state
            return result
