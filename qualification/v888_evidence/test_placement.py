"""Invented schedules and redacted file-format fixtures only."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import unittest

import placement as p

B = 1000
E = B + p.WINDOW
MID = (B+E)//2


def digest(label):
    return sha256(label.encode()).hexdigest()


class Placement(unittest.TestCase):
    def put(self, name, value):
        raw = json.dumps(value).encode()
        h = sha256(raw).hexdigest()
        (self.folder / (name or h+".evidence")).write_bytes(raw)
        return h

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        policy = {key: digest(key) for key in ("genesis", "build", "producer", "reviewer")}
        policy.update(start=B-10, end=E+1000)
        self.plan = dict(schema="sovereign.test.placement.v1", begin=B, end=E,
                         policy=self.put("policy.json", policy), seats={},
                         support={k: self.put(None, [k]) for k in p.SUPPORT})
        for seat in p.SEATS:
            a = MID if seat in {"D", "W3"} else B
            b = MID if seat in {"A", "W1"} else E
            self.plan["seats"][seat] = dict(control=digest(seat), credential=digest("k"+seat),
                consent=True, independent=True, non_aws=True, incremental_cents=0,
                review=self.put(None, [seat]), shifts=[[a, b]])

    def check(self, plan, now=B):
        return p.assess(self.folder, self.put("placement.json", plan), now)[-1]

    def test_handoff(self):
        report = self.check(self.plan)
        self.assertEqual(report["planned_start_ranges"], [[B, B]])
        self.assertEqual((report["authorization"], report["live_qualification"]), ("NONE", "HOLD"))
        self.assertIsNone(self.check(self.plan, B+1)["earliest_planned_start"])

    def test_gaps_and_overlaps(self):
        for late, double in (("D", "B"), ("W3", "W2")):
            plan = deepcopy(self.plan)
            plan["seats"][late]["shifts"][0][0] += 1
            plan["seats"][double]["shifts"].append([MID-1, MID+1])
            report = self.check(plan)
            self.assertIsNone(report["earliest_planned_start"])
            self.assertEqual(report["longest_quorum_seconds"], p.WINDOW//2)

    def test_incomplete(self):
        for name in ("A", "W3", "reviewer", "custody", "observer", "shutdown", "installation"):
            plan = deepcopy(self.plan)
            del plan["seats" if name in p.SEATS else "support"][name]
            report = self.check(plan)
            self.assertIn(name, report["missing"])
            self.assertIsNone(report["earliest_planned_start"])

    def test_unusable_seventh_seat(self):
        for data in self.plan["seats"].values():
            data["shifts"] = [[B, E]]
        self.plan["seats"]["W3"]["shifts"] = [[E, E+1]]
        self.assertIsNone(self.check(self.plan)["earliest_planned_start"])

    def test_reject_unqualified(self):
        for k, v in (("control", digest("W1")), ("credential", digest("kD")),
                     ("review", self.plan["seats"]["C"]["review"]), ("independent", 1),
                     ("consent", False), ("incremental_cents", 1), ("non_aws", False),
                     ("shifts", [[B, B]]), ("shifts", [[True, E]]), ("unexpected", 0)):
            plan = deepcopy(self.plan)
            plan["seats"]["B"][k] = v
            with self.subTest(k=k), self.assertRaises(ValueError):
                self.check(plan)

    def test_missing_or_changed_review(self):
        item = self.folder / (self.plan["seats"]["W3"]["review"]+".evidence")
        item.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.check(self.plan)
        item.unlink()
        with self.assertRaises(ValueError):
            self.check(self.plan)

    def test_compare_to_per_second_oracle(self):
        rng = random.Random(354)
        for _ in range(150):
            shifts = {seat: [sorted(rng.sample(range(44), 2)) for _ in range(4)]
                      for seat in sorted(p.SEATS)}
            def count(seats, t):
                return sum(any(a <= t < b for a, b in shifts[seat]) for seat in seats)
            expected = {t for t in range(5, 38)
                        if count(p.VALIDATORS, t) >= 3 and count(p.WITNESSES, t) >= 2}
            self.assertEqual({t for a, b in p.coverage(shifts, 5, 38) for t in range(a, b)}, expected)
