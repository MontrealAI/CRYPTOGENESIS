"""Disposable physical-interface tests using native TEST signatures without a board."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock

from cryptogenesis import codec, wallet_sdk
from qualification import one_device as one


class OneDeviceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chain, _, keys = one._fixture()
        cls.request = wallet_sdk.prepare(cls.chain, "transfer", "alice", {"to": "bob", "amount": 25})["request"]
        cls.frames = one.transfer_frames(cls.request)
        cls.response = one.respond(cls.chain, "alice", cls.frames,
                                   confirm=lambda display: display["request_id"],
                                   device=one._simulator(cls.chain.crypto, keys["alice"]))

    def test_round_trip_and_reordered_frames(self):
        info = one.inspect(self.chain, "alice", self.frames * 2)
        self.assertEqual(info["maximum_debit_atoms"], 27)
        self.assertEqual(info["recipient"], wallet_sdk.address(self.chain.chain_id, "bob"))
        self.assertFalse(one.capabilities()["physical_qualification"])
        self.assertGreater(len(self.response), 1)
        self.assertLessEqual(max(map(len, self.response)), one.FRAME_LIMIT)
        result = one.verify(self.chain, "alice", self.request, reversed(self.response))
        self.assertEqual(set(result["envelope"]["signatures"]), set(one.ALGORITHMS))
        self.assertEqual(self.chain.height, 0)

    def test_refuse_incomplete_mixed_corrupt_and_excess_frames(self):
        head = self.response[0]
        broken = head[:-1] + bytes([head[-1] ^ 1])
        cases = ((), (head[:one.HEADER.size],), self.response[:-1], (broken, *self.response[1:]),
                 (broken, *self.response), (*self.frames, *self.response), self.response * 3,
                 (head + b"!",""))
        for frames in cases:
            with self.assertRaises(ValueError):
                one.verify(self.chain, "alice", self.request, frames)

    def test_cancel_wrong_owner_stale_and_host_labels(self):
        device = Mock()
        for confirmation in (None, "yes", "not-a-review"):
            with self.assertRaises(ValueError):
                one.respond(self.chain, "alice", self.frames, confirm=lambda _: confirmation, device=device)
        with self.assertRaises(ValueError):
            one.inspect(self.chain, "bob", self.frames)
        for request in ({**self.request, "amount_label": 24},
                        {**self.request, "anchor": {**self.request["anchor"], "height": 2}}):
            with self.assertRaises(ValueError):
                one.respond(self.chain, "alice", one.transfer_frames(request), confirm=Mock(), device=device)
        device.assert_not_called()

    def test_noncanonical_and_oversize(self):
        raw = codec.canonical(self.request) + b" "
        frames = one._frames(one.REQUEST, raw, sha256(raw).digest())
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            one.inspect(self.chain, "alice", frames)
        with self.assertRaises(ValueError):
            one.transfer_frames({"input": "x" * 8200})

    def test_wired_roundtrip_and_truncated_delivery(self):
        class ShortReads(BytesIO):
            def read(self, n):
                return super().read(min(7, n))

        wire = ShortReads()
        one.write_frames(wire, self.response)
        wire.seek(0)
        result = one.verify(self.chain, "alice", self.request, one.read_frames(wire))
        self.assertEqual(result["envelope"]["body"], self.request["transaction"])
        interrupted = BytesIO(wire.getvalue()[:-1])
        with self.assertRaisesRegex(OSError, "unknown"):
            one.verify(self.chain, "alice", self.request, one.read_frames(interrupted))
        with self.assertRaises(ValueError):
            list(one.read_frames(BytesIO(b"\xff\xff")))

    def test_missing_family_receipt_and_substitution(self):
        fragments, pin = one._receive(self.response, one.RESPONSE)
        for changed in (fragments[:1], list(reversed(fragments)),
                        [fragments[0], {**fragments[1], "receipt": fragments[0]["receipt"]}]):
            with self.assertRaises(ValueError):
                one.verify(self.chain, "alice", self.request, one._frames(one.RESPONSE, codec.canonical(changed), pin))
        changed = deepcopy(self.request)
        changed["transaction"]["payload"]["amount"] = 24
        with self.assertRaises(ValueError):
            one.verify(self.chain, "alice", changed, self.response)

    def test_continuity_and_full_native_readback(self):
        result = one.rehearse()
        self.assertEqual(result["balances_atoms"], {"alice": 73, "bob": 25, "fees": 2})
        self.assertEqual(result["receipt"]["state"], "verified")
        self.assertTrue(result["one_family_unavailable"]["shared_provider"])
        self.assertTrue(result["one_family_unavailable"]["hold_required"])
        self.assertFalse(result["production_authorized"])
