"""Synthetic chronology and signed-bundle wiring. Never a field record."""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from continuity import GATE, LINKS, WINDOW
import native_window as native
import placement
import test_continuity


def checkpoint(t, expires, height, issued=None):
    return {"verified_at": t, "checkpoint": {"statement":
            {"issued_at": t if issued is None else issued, "valid_until": expires, "height": height}}}


class Timeline(unittest.TestCase):
    def setUp(self):
        self.records = [checkpoint(9, 20, 1), checkpoint(20, 33, 4), checkpoint(30, 40, 7)]
        self.spans = [dict(begin=10, end=30, renewals=1, from_height=1, to_height=4),
                      dict(begin=30, end=40, renewals=1, from_height=4, to_height=7)]

    def test_half_open(self):
        self.assertEqual(native.chronology(self.records, self.spans, 40), 2)

    def test_entry_checkpoint_cannot_exceed_observed_tip(self):
        self.records[0] = checkpoint(9, 20, 2)
        with self.assertRaises(ValueError):
            native.chronology(self.records, self.spans, 40)
        # An observer may already be ahead of a previously checked anchor.
        self.spans[0]["from_height"] = 3
        self.assertEqual(native.chronology(self.records, self.spans, 40), 2)

    def test_entry_does_not_count_as_renewal(self):
        self.records[0] = checkpoint(10, 20, 1)
        self.assertEqual(native.chronology(self.records, self.spans, 40), 2)

    def test_bad_windows(self):
        r = self.records
        for records in (r[1:], [checkpoint(9, 19, 1), *r[1:]],
                        [r[0], checkpoint(20, 29, 4), r[2]],
                        [*r[:2], checkpoint(30, 39, 7)],
                        [*r[:2], checkpoint(30, 41, 7, issued=20)],
                        [*r[:2], checkpoint(30, 41, 8)],
                        [*r, checkpoint(41, 51, 7)], [r[0], r[2], r[1]]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                native.chronology(records, self.spans, 40)
        with self.assertRaises(ValueError):
            native.chronology(r, self.spans, 39)
        self.spans[0]["renewals"], self.spans[1]["renewals"] = 0, 2
        with self.assertRaises(ValueError):
            native.chronology(r, self.spans, 40)

    def test_allocation_reconstruction(self):
        values = {"founder": 52200000, "frontier-reserve": 500000000, "ecosystem": 150000000,
                  "network-security": 200000000, "treasury": 97800000}
        doc = dict(founder_authority=dict(allocation_accounts={k:k for k in values}),
                   accounts={k:dict(balance=v*10**9) for k, v in values.items()})
        native.opening(doc)
        doc["accounts"]["treasury"]["balance"] -= 1
        doc["accounts"]["founder"]["balance"] += 1
        with self.assertRaises(ValueError):
            native.opening(doc)


class Bindings(unittest.TestCase):
    def setUp(self):
        f = test_continuity.Window()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.f = f
        self.root = f.root
        (self.root/"policy.json").write_bytes((self.root/"policy").read_bytes())

        def file(label):
            raw = label.encode()
            h = sha256(raw).hexdigest()
            (self.root/(h+".evidence")).write_bytes(raw)
            return h

        seats = {s: dict(control=file("admin"+s), credential=file("public"+s), review=file("seat"+s),
                         shifts=[[10, WINDOW+10]], non_aws=True, consent=True, independent=True,
                         incremental_cents=0) for s in placement.SEATS}
        plan = dict(schema="sovereign.test.placement.v1", policy=f.policy,
                    begin=10, end=WINDOW+10, seats=seats, support={k:file(k) for k in placement.SUPPORT})
        self.p = f.put("placement.json", plan)
        (self.root/"retained").mkdir()
        self.origin = "3"*96+":"+"4"*96
        self.proof = dict(schema="sovereign.test.custody-observations.v1", placement=self.p,
                          origin=self.origin, archive=f.put("archive.jsonl", ["stub"]),
                          trust=f.put("retained/trust.json", ["trust"]),
                          handovers=dict(validators=[], witnesses=[dict(position=2,
                              credentials=["5"*64, "6"*64, "7"*64], review=file("handover"))]),
                          sources={k:file("proof"+k) for k in native.SOURCES})
        self.audit = dict(genesis=f.revision["genesis"], native_renewals=2, retained_checkpoints=3,
                          policy_transitions=1, rehearsal=False,
                          changes=dict(validators=[], witnesses=[dict(position=2,
                              credentials=["5"*64, "6"*64, "7"*64])]),
                          validators={seats[s]["credential"] for s in placement.VALIDATORS},
                          witnesses={seats[s]["credential"] for s in placement.WITNESSES})

    def bundle(self):
        self.f.files[native.CUSTODY] = self.f.put(native.CUSTODY+".artifact", self.proof)
        self.f.check(self.f.segments)
        self.inventory = sha256((self.root/"inventory.json").read_bytes()).hexdigest()

    def check(self, partial=False, **changes):
        with patch.object(native, "replay", return_value=dict(self.audit, **changes)):
            return native.check(self.root, self.inventory, self.f.policy, self.p, self.origin,
                                self.f.now, partial=partial)

    def test_partial_cannot_satisfy_full_check(self):
        self.bundle()
        data = json.loads((self.root / "inventory.json").read_bytes())
        data["records"] = {k: data["records"][k] for k in (GATE, *LINKS)}
        self.inventory = self.f.put("inventory.json", data)
        result = self.check(partial=True)
        self.assertEqual(len(result["missing"]), 22)
        self.assertEqual(result["live_qualification"], "HOLD")
        with self.assertRaises(ValueError):
            self.check()
        del data["records"][LINKS[-1]]
        self.inventory = self.f.put("inventory.json", data)
        with self.assertRaises(ValueError):
            self.check(partial=True)

    def test_cross_bindings(self):
        self.bundle()
        result = self.check()
        self.assertIsNone(result["verified_live_hours"])
        self.assertEqual((result["live_qualification"], result["authorization"]), ("HOLD", "NONE"))
        for change in (dict(rehearsal=True), dict(genesis="7"*64), dict(native_renewals=1),
                       dict(witnesses=set()), dict(validators=set())):
            with self.subTest(changes=change), self.assertRaises(ValueError):
                self.check(**change)
        self.proof["placement"] = "a"*64
        self.bundle()
        with self.assertRaises(ValueError):
            self.check()

    def test_full_round_binding_and_no_schema_downgrade(self):
        self.bundle()
        def check(limits):
            return native.check(self.root, self.inventory, self.f.policy, self.p, self.origin,
                                self.f.now, full_limits=limits)
        with self.assertRaises(ValueError):
            check((5000, 10))
        self.proof["schema"] = "sovereign.test.custody-observations.v2"
        self.bundle()
        for wrong in (None, (0, 10), (True, 10), (5000,), (5000, -1)):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                check(wrong)
        with patch.object(native, "replay", return_value=self.audit) as audit:
            self.assertIsNone(check((5000, 10))["verified_live_hours"])
            self.assertEqual(audit.call_args.kwargs["full"],
                             (self.proof["trust"], self.proof["archive"], 5000, 10))
            audit.return_value = dict(self.audit, rehearsal=True)
            with self.assertRaises(ValueError):
                check((5000, 10))

    def test_changed_source(self):
        self.bundle()
        for path in ["archive.jsonl", "retained/trust.json", self.proof["sources"]["mac"]+".evidence"]:
            item = self.root/path
            original = item.read_bytes()
            item.write_bytes(b"changed")
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.check()
            item.write_bytes(original)

    def test_same_record_for_both_computers(self):
        self.proof["sources"]["mac"] = self.proof["sources"]["ubuntu"]
        self.bundle()
        with self.assertRaises(ValueError):
            self.check()

    def test_handover_needs_distinct_review_from_placement(self):
        plan = json.loads((self.root / "placement.json").read_bytes())
        row = self.proof["handovers"]["witnesses"][0]
        for digest in (plan["seats"]["W1"]["review"], plan["support"]["custody"]):
            row["review"] = digest
            self.bundle()
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                self.check()

    def test_handover_missing_or_wrong_epoch(self):
        self.proof["handovers"]["witnesses"][0]["position"] = 3
        self.bundle()
        with self.assertRaises(ValueError):
            self.check()
        self.proof["handovers"]["witnesses"].clear()
        self.bundle()
        with self.assertRaises(ValueError):
            self.check()
