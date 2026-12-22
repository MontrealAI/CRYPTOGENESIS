"""Disposable regression for the controller-side H3 readback barrier."""
import copy
import hashlib
import json
import unittest

from cryptogenesis.codec import canonical
from guarded_h2_round import RUNTIME, SEATS
from payment_provider_stdio import digest
from payment_h4_report_barrier import bind_reports


def h(word):
    return hashlib.sha256(word.encode()).hexdigest()


class TestBarrier(unittest.TestCase):
    def setUp(self):
        self.scope = {"run":h("run"), "decision":h("decision"), "stop":103,
                      "h3_tip":"certified-h3", "devices":{seat:h(seat) for seat in SEATS}}
        self.sp = digest(self.scope)
        self.expected = {}
        self.replies = {}
        for seat in SEATS:
            expected = {"device":h(seat), "package_sha256":h("g"), "review_sha256":h("r"),
                        "identity":h(seat+"identity"), "profile":h("p"),
                        "binding":h(seat+"binding"), "chain":"same-chain",
                        "approval_sha256":h(seat+"approval"), "tip":"certified-h3",
                        "state":h("state"), "stored_floor":h("retained")}
            row = {k:v for k,v in expected.items() if k != "device"}
            row.update(seat=seat, status="verified", authority=False, runtime=RUNTIME,
                       height=3, pending=[], active_round=False,
                       runtime_inventory_verified=True, mount_read_only=True)
            self.expected[seat] = expected
            self.replies[seat] = canonical({"device":h(seat), "report":row}) + b"\n"

    def bind(self, now=102):
        return bind_reports(self.scope, self.sp, self.replies, self.expected, now=now)

    def test_complete_barrier_matches_existing_guest_contract(self):
        evidence, private = self.bind()
        self.assertEqual(evidence, {"scope":self.sp, "seats":{k:json.loads(v) for k,v in self.replies.items()}})
        self.assertEqual(json.loads(private), {"scope":self.sp,"run":self.scope["run"],"reports":digest(evidence)})

    def test_incomplete_swapped_and_expired(self):
        with self.assertRaises(ValueError): self.bind(103)
        a,b = SEATS[:2]
        good = self.replies[a]
        self.replies[a] = self.replies[b]
        with self.assertRaises(ValueError): self.bind()
        del self.replies[a]
        with self.assertRaises(ValueError): self.bind()
        self.replies[a] = good
        self.bind()

    def test_readback_changed_or_not_canonical(self):
        seat = SEATS[0]
        good = self.replies[seat]
        for field,value in (("authority",0),("height",True),("pending",[h("tx")]),
                           ("mount_read_only",False),("tip","other"),("runtime","other"),
                           ("approval_sha256",h("alien")),("identity",h("alien")),
                           ("state",h("alien")),("stored_floor",h("alien"))):
            with self.subTest(field=field):
                stray = json.loads(good)
                stray["report"][field] = value
                self.replies[seat] = canonical(stray)+b"\n"
                with self.assertRaises(ValueError): self.bind()
        for malformed in (good[:-1], good+b"\n", b'{"device":"x",'+good[1:],
                          b"operational output\n"+good):
            self.replies[seat] = malformed
            with self.assertRaises(ValueError): self.bind()

    def test_no_mix_even_if_individual_inputs_match(self):
        seat = SEATS[0]
        for field,value in (("profile",h("other-chain")),
                            ("identity",self.expected[SEATS[1]]["identity"])):
            with self.subTest(field=field):
                saved = copy.deepcopy(self.expected[seat])
                raw = self.replies[seat]
                row = json.loads(raw)
                self.expected[seat][field] = row["report"][field] = value
                self.replies[seat] = canonical(row)+b"\n"
                with self.assertRaises(ValueError): self.bind()
                self.expected[seat],self.replies[seat] = saved,raw
