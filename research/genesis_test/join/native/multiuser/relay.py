"""Follow-on transport queue for a team operator. Never signs or votes.

Split message forwarding from publication. Have one reader call notice on each
local browser notice. Use an independent writer for retain(), then published().
Use one polling task for submissions. This module does not choose a ledger.
"""
import hashlib
import json
import threading
from collections import OrderedDict


def frame_id(key, item):
    payload = item["body"] if key == "request" else item
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()


class Forwarder:
    def __init__(self, bootstrap):
        self.chain = bootstrap["chain"]
        self.pin = bootstrap["pin"]
        self.height = bootstrap["height"]
        self.tip_cid = bootstrap["cid"]
        self.lock = threading.Lock()
        self.complete = set()
        self.queue = {}
        self.sent = OrderedDict()
        self.halted = False

    def notice(self, note):
        with self.lock:
            if self.halted or note["chain"] != self.chain or note["pin"] != self.pin:
                return
            h = note["height"]
            if not self.height <= h <= self.height+8:
                return
            prior = self.tip_cid if h == self.height else self.queue.get(h, {}).get("cid")
            if prior and prior != note["cid"]:
                self.halted = True
                raise ValueError("conflicting browser publication")
            if h > self.height:
                self.queue[h] = note

    def next_publication(self):
        with self.lock:
            return None if self.halted else self.queue.get(self.height+1)

    def published(self, note):
        with self.lock:
            if self.halted or self.queue.get(self.height+1) != note:
                raise ValueError("noncontiguous publication")
            self.height += 1
            self.tip_cid = self.queue.pop(self.height)["cid"]
            self.complete.update(note["ids"] + note["requests"])
            for marker in list(self.sent):
                if marker in self.complete:
                    del self.sent[marker]

    def batch(self, messages, now):
        """Authenticated private intake only. Return all eligible envelopes as received."""
        frames = []
        with self.lock:
            if self.halted:
                return frames
            for msg in messages:
                if not isinstance(msg, dict):
                    continue
                key, item, marker = msg.get("key"), msg.get("item"), msg.get("id")
                if key not in ("request", "intent") or not isinstance(marker, str) or marker in self.complete:
                    continue
                if not isinstance(item, dict) or not isinstance(item.get("body"), dict):
                    continue
                if item["body"].get("chain_id") != self.chain or marker != frame_id(key, item):
                    continue
                last, count, h = self.sent.get(marker, (0, 0, 0))
                if count and ((key == "request" and h != self.height) or now-last < 10 or count >= 8):
                    continue
                if not count and len(self.sent) >= 256:
                    continue
                frames.append((key, item))
                self.sent[marker] = now, count+1, self.height
        return frames
