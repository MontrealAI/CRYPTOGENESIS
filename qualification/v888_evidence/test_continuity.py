"""Ephemeral signing identities. No records or authority survive these tests."""
from copy import deepcopy
import hashlib
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from continuity import GATE, LINKS, WINDOW, read_window
from inventory import NETWORK, REQUIRED
from verify_reviews import message


class Window(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.revision = dict(genesis="1"*64, build="2"*64)
        self.keys = {r: Ed25519PrivateKey.generate() for r in ("producer", "reviewer")}
        self.now = WINDOW+500
        policy = dict(self.revision, start=1, end=self.now+500)
        policy.update({k: v.public_key().public_bytes_raw().hex() for k, v in self.keys.items()})
        self.policy = self.put("policy", policy)
        self.files = {gate: self.put(gate+".artifact", ["fixture", gate]) for gate in REQUIRED - {GATE}}
        tips = [f"{i:096x}:{i+1:096x}" for i in range(1,4)]
        self.segments = []
        for i in range(2):
            raw = f"synthetic event {i}".encode()
            digest = hashlib.sha256(raw).hexdigest()
            (self.root/(digest+".observation")).write_bytes(raw)
            self.segments.append(dict(begin=10+i*WINDOW//2, end=10+(i+1)*WINDOW//2,
                from_height=i, to_height=i+1, from_tip=tips[i], to_tip=tips[i+1],
                exclusive_signer=True, mac_offline=True, ubuntu_offline=True, outage_seconds=0,
                incremental_cents=0, renewals=1, observation=digest))

    def put(self, name, obj):
        raw = json.dumps(obj).encode()
        (self.root/name).write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def check(self, segments, *, issued=None, **overrides):
        base = dict(self.revision, network=NETWORK)
        packet = dict(self.revision, schema="sovereign.test.observed-window.v1",
                      links={k:self.files[k] for k in LINKS}, intervals=segments)
        packet.update(overrides)
        self.files[GATE] = self.put(GATE+".artifact", packet)
        records = {}
        for gate in sorted(REQUIRED):
            row = dict(base, gate=gate, artifact=self.files[gate], environment="live-test", result="pass")
            envelope = dict(issued=(issued or {}).get(gate, self.now-1), expires=self.now+100, report=self.put(gate+".report", [gate]))
            claim = dict(row, policy=self.policy, **envelope)
            for role, key in self.keys.items():
                envelope[role] = key.sign(message(dict(claim, role=role))).hex()
            row["review"] = self.put(gate+".review.json", envelope)
            records[gate] = self.put(gate+".json", row)
        pin = self.put("inventory.json", dict(base, records=records))
        return read_window(self.root, pin, self.root/"policy", self.policy, self.now)

    def test_complete_remains_hold(self):
        record = self.check(self.segments)
        self.assertEqual((record["declared_seconds"], record["live_qualification"],
                          record["authorization"]), (WINDOW, "HOLD", "NONE"))

    def test_signed_tip_reused_after_height_advance(self):
        # A -> B -> A cannot describe three distinct certified heights.
        self.segments[-1]["to_tip"] = self.segments[0]["from_tip"]
        with self.assertRaises(ValueError):
            self.check(self.segments)

    def test_stationary_tip_permitted_across_intervals(self):
        # A -> B -> B -> B remains consistent at the same height.
        stationary = self.segments[-1]
        stationary.update(to_height=stationary["from_height"], to_tip=stationary["from_tip"])
        raw = b"third observation"
        digest = hashlib.sha256(raw).hexdigest()
        (self.root/(digest+".observation")).write_bytes(raw)
        self.segments.append(dict(stationary, begin=stationary["end"], end=stationary["end"]+1,
                                  observation=digest, renewals=0))
        self.assertEqual(self.check(self.segments)["declared_seconds"], WINDOW+1)

    def test_signed_empty_observation(self):
        digest = hashlib.sha256(b"").hexdigest()
        (self.root/(digest+".observation")).write_bytes(b"")
        self.segments[0]["observation"] = digest
        with self.assertRaises(ValueError):
            self.check(self.segments)

    def test_signed_but_invalid(self):
        end = self.segments[1]
        changes = dict(begin=end["begin"]+1, end=end["end"]-1, from_tip="1"*96+":"+"2"*96,
                       renewals=0, ubuntu_offline=False, mac_offline=False, exclusive_signer=False,
                       incremental_cents=1, outage_seconds=1, observation=self.segments[0]["observation"],
                       from_height=True, to_height=0)
        for name, value in changes.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                segments = deepcopy(self.segments)
                segments[-1][name] = value
                self.check(segments)
        for change in ({"links": {}}, {"genesis": "3"*64}, {"build": "4"*64}):
            with self.assertRaises(ValueError):
                self.check(self.segments, **change)

    def test_observation_changed(self):
        key = self.segments[0]["observation"]
        (self.root/(key+".observation")).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.check(self.segments)

    def test_trial_reports_must_include_end(self):
        end = self.segments[-1]["end"]
        for gate in LINKS:
            with self.subTest(gate=gate), self.assertRaises(ValueError):
                self.check(self.segments, issued={gate:end-1})
        # Preregistration outside the seven trial cases may precede data collection.
        record = self.check(self.segments, issued={"productivity.baseline": 5, LINKS[0]: end})
        self.assertEqual(record["authorization"], "NONE")
