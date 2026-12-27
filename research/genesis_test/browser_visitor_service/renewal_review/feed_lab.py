"""Exercise the measured publisher, public object store, relay and HTTP handlers.

Disposable process only. The test owns the chain, archive and acceptance
records. It models the controller exchange and frame transport in memory.
"""
from hashlib import sha256
from io import BytesIO
import json
import tarfile
import time
from pathlib import Path
from unittest.mock import patch


PARTS = ("seals", "receipts", "checkpoints")


def need(ok, label):
    if not ok:
        raise AssertionError(label)


def archive(pub, lab, payload, path):
    objects = {}

    def add(raw):
        cid = pub.raw_cid(raw)
        objects["objects/" + cid] = raw
        return cid

    profile = add(payload["profile"].encode())
    previous = None
    for i in range(5):
        chunk = dict(schema="node-native-chunk-1", height=i+1, profile=profile, previous=previous)
        for part in PARTS:
            chunk[part] = add(payload[part][i].encode())
        previous = add(pub.encode(chunk))
    tx, = json.loads(payload["seals"][-1])["native_block"]["body"]["transactions"]
    entry = dict(chain=lab.chain, height=5, tip=lab.head.tip, cid=previous, ids=[pub.transaction_id(tx)])
    objects["feed.json"] = pub.encode(dict(schema="node-native-feed-2", entries=[entry]))
    with tarfile.open(path, mode="x:gz") as output:
        for name, raw in objects.items():
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            output.addfile(info, BytesIO(raw))
    return sha256(path.read_bytes()).hexdigest()


class FixtureWindow:
    def __init__(self):
        self.stop = int(time.time()) + 600

    def guard(self):
        now = int(time.time())
        need(now < self.stop, "disposable STOP")
        return now


class Frames:
    def __init__(self, receiver):
        self.receiver, self.queue = receiver, []

    def write(self, raw):
        self.queue.append(raw)

    def read(self, limit):
        if limit == 64:
            self.receiver.receive(self)
        raw = self.queue.pop(0)
        need(0 < len(raw) <= limit, "frame size")
        return raw


class Channel:
    def __init__(self, pub, lab, original, directory):
        import community_h5_policy as policy
        import community_public_relay as relay
        import public_visitor_application as app
        self.pub, self.lab, self.directory = pub, lab, Path(directory)
        self.window, self.view = FixtureWindow(), pub.PublicView()
        self.open = True
        self.exchanges, self.budget = [], []
        path = self.directory / "history.tar.gz"
        self.original = archive(pub, lab, original, path)
        self.path = path
        # The caller runs this file only in the disposable producer process.
        # Retain production logic and replace only identity/fixture commitments.
        self.identities = dict(CHAIN=policy.pin(lab.chain), TIP=policy.pin(lab.head.tip),
                               ROOT=policy.pin(lab.head.state_commitment()),
                               SPONSOR=policy.pin(lab.head.state["accounts"]["sponsor"]["policy"]),
                               WITNESS=policy.pin(lab._profile["pin"]))
        with patch.object(pub, "ARCHIVE", self.original):
            self.publisher = pub.Publication(path, self.directory, self.window, self.deliver)
        assets = {k: b"unused" for k in app.FRONT}
        profile = dict(mode="community-00001-public-h5-v1", origin="https://fixture.invalid",
                       room="c"*64, chain=lab.chain,
                       assets_sha256=app.digest({k: app.hexsha(v) for k,v in assets.items()}))
        with patch.multiple(policy, **self.identities), patch.object(relay, "CHAIN", self.identities["CHAIN"]):
            visitor = relay.VisitorRelay(lab.chain, verified_head=lambda: lab.head,
                protected=lambda: self.open, exchange=self.exchange, admit_budget=self.admit)
            self.api = app.CommunityVisitorApplication(profile=profile, expected_profile_sha256=app.digest(profile),
                assets=assets, admission=visitor, snapshot=self.snapshot, enabled=True)

    def snapshot(self):
        if self.publisher.ready:
            return self.view.snapshot()
        # Initial read only, before the simulated operator refreshes H5.
        return self.pub.encode(dict(schema="node-native-feed-2", entries=[self.publisher.entry])), self.publisher.objects

    def deliver(self, feed, changes):
        stream = Frames(self.view)
        ok = self.pub.send(stream, feed, changes)
        need(ok and not stream.queue, "publication acknowledgement")
        return True

    def publish(self, seal=None, acceptance=None):
        import community_h5_policy as policy
        with patch.multiple(policy, **self.identities):
            need(self.publisher(self.lab.head, self.lab._checkpoints[-1], seal, acceptance),
                 "publication refused")
        need(self.fetch() == self.lab.payload(), "published objects differ from native proof")

    def admit(self, kind, size):
        self.budget.append((kind, size))
        return len(self.budget) <= 2

    def exchange(self, kind, wire):
        self.exchanges.append((kind, len(wire)))
        lab, pub = self.lab, self.pub
        parent = lab.head.tip
        need(kind in ("grant", "pay"), "unexpected relay lookup")
        ident = lab.grant(json.loads(wire)) if kind == "grant" else lab.pay(wire.decode())
        proof = dict(ids=[ident], checkpoint=lab._checkpoints[-1], receipts=lab._receipts[-1])
        pins = {}
        for seat in pub.SEATS:
            # The four disposable records test publisher agreement only.
            data = pub.encode(dict(proof, seat=seat))
            with (self.directory / f"h{lab.head.height}-{seat}-accepted.json").open("xb") as out:
                out.write(data)
            pins[seat] = sha256(data).hexdigest()
        acceptance = dict(id=ident, acceptance_pins=pins, parent_tip=parent, tip=lab.head.tip, supply=10000)
        self.publish(lab._work.seals[-1], acceptance)
        return pub.encode(self.publisher.lookup(ident))

    def post(self, kind, wire):
        code, _, raw = self.api.handle("POST", "/operations/"+kind, host=self.api.host,
            origin=self.api.origin, media_type="application/json", body=wire.encode())
        need(code == 200, f"HTTP {code} after {kind}")
        reply = json.loads(raw)
        need(reply["status"] == "Finalized", "controller response")
        return reply["id"]

    def fetch(self):
        def get(target):
            code, _, data = self.api.handle("GET", target, host=self.api.host)
            need(code == 200, "missing public object")
            return data

        def block(cid):
            raw = get("/ipfs/"+cid+"?format=raw")
            need(self.pub.raw_cid(raw) == cid, "public content identifier")
            return raw.decode()

        entry, = json.loads(get("/feed/"+self.api.room))["entries"]
        need(entry["height"] == self.lab.head.height and entry["tip"] == self.lab.head.tip, "feed head")
        previous, profile = entry["cid"], None
        payload = {key: [] for key in PARTS}
        for height in range(entry["height"], 0, -1):
            chunk = json.loads(block(previous))
            need(chunk["height"] == height and chunk["schema"] == "node-native-chunk-1" and
                 profile in (None, chunk["profile"]), "chunk continuity")
            previous, profile = chunk["previous"], chunk["profile"]
            for key in PARTS:
                payload[key].insert(0, block(chunk[key]))
        need(previous is None, "initial link")
        return dict(payload, profile=block(profile))

    def close(self):
        need([kind for kind, _ in self.exchanges] == ["grant", "pay"] and self.exchanges == self.budget,
             "extra relay calls")
        need(self.original == sha256(self.path.read_bytes()).hexdigest(), "changed H5 archive")
        self.open = False
        code, _, _ = self.api.handle("GET", "/feed/"+self.api.room, host=self.api.host)
        need(code == 503, "served after STOP")
