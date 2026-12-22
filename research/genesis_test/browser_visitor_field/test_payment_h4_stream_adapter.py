"""Offline subprocess transport tests. Never invoke SSH, a provider, or a chain."""
import sys
import time
from unittest import TestCase
from unittest.mock import patch
import payment_h4_stream_adapter as stream

def child(source):
    return [sys.executable,"-IB","-c",source]

class TestFieldStream(TestCase):
    def setUp(self):
        stop=int(time.time())+12
        self.pin="e"*64
        self.inputs={"plan":{"stop":{"at":stop}},
                     "packet":dict(wire=b"wire",wire_pin=self.pin,bootstrap_pin="b",run="r",seat="seat-a",
                                   decision="d",scope="s",barrier_pin="bar")}
    @patch("payment_h4_active_delivery.active",return_value=({},{"guest_config":{"frame_bytes":8192}}))
    @patch("payment_h4_stream_adapter.claim_active_source_argv")
    def test_no_read_ahead_into_first_native_frame(self,claim,active):
        claim.return_value=child("import sys; assert sys.stdin.buffer.read(4)==b'wire'; "
            "sys.stdout.buffer.write("+repr(b"H4 INPUTS STAGED "+self.pin.encode()+b"\n")+"); "
            "sys.stdout.buffer.write(b'\\x00\\x00\\x00\\x02{}'); "
            "sys.stdout.buffer.flush(); assert sys.stdin.buffer.read()==b''")
        frames,disconnect=stream.open_claimed_active_stream("disp",**self.inputs)
        self.assertEqual(frames.read(),{})
        disconnect()
        with self.assertRaises(ValueError): disconnect()
        claim.assert_called_once()
        active.assert_called_once()

    @patch("payment_h4_active_delivery.active",return_value=({},{"guest_config":{"frame_bytes":8192}}))
    @patch("payment_h4_stream_adapter.claim_active_source_argv")
    def test_wrong_start_marker_closes_local_process(self,claim,active):
        claim.return_value=child("import sys; sys.stdin.buffer.read(4); print('WRONG',flush=True)")
        with self.assertRaises(ValueError):
            stream.open_claimed_active_stream("disp",**self.inputs)
        claim.assert_called_once()

    @patch("payment_h4_stream_adapter.claim_observed_argv")
    def test_exact_ack_and_zero_exit_are_both_required(self,claim):
        prefix="import sys; assert sys.stdin.buffer.read()==b'marker'; print('H4 OBSERVATION STAGED "+self.pin+"')"
        claim.return_value=(child(prefix),b"marker",self.pin)
        self.assertEqual(stream.send_claimed_observation("disp",**self.inputs),
                         "H4 OBSERVATION STAGED "+self.pin)
        for tail in ("; sys.exit(2)","; print('EXTRA')"):
            claim.return_value=(child(prefix+tail),b"marker",self.pin)
            with self.subTest(tail=tail),self.assertRaises(ValueError):
                stream.send_claimed_observation("disp",**self.inputs)

    @patch("payment_h4_stream_adapter.claim_observed_argv")
    def test_expired_never_claims_or_spawns(self,claim):
        self.inputs["plan"]["stop"]["at"]=int(time.time())-1
        with self.assertRaises(ValueError): stream.send_claimed_observation("disp",**self.inputs)
        claim.assert_not_called()
