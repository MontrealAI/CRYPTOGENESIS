"""No real keys, authority, AWS or private evidence are used here."""
import json
import unittest
from unittest.mock import patch

import payment_h4_courier_inputs as courier
from payment_h4_controller import h


def pin(s):
    return h(s.encode())


class TestCourier(unittest.TestCase):
    def test_separate_owner_and_guest_status_formats(self):
        auth = {"not_before":100,"stop":120,"run_id":pin("run")}
        req = {"txid":pin("untrusted request")}
        seal = b"disposable fixture"
        ident = pin("independently observed")
        with patch.object(courier,"verified_h4_for_witness",return_value=None) as native:
            files,guest = courier.witnessed_request_inputs(
                "funded",auth,pin("authority"),pin("guest-scope"),ident,req,seal,101)
        native.assert_called_once_with("funded",seal,req,auth["run_id"],ident,courier.H3)
        self.assertEqual(json.loads(files["observed-payment.json"]),
            {"authority":pin("authority"),"run_id":auth["run_id"],"payment_id":ident})
        self.assertEqual(json.loads(guest),
            {"run":auth["run_id"],"scope":pin("guest-scope"),"payment_id":ident})
        self.assertEqual(files["seal-4.json"],seal)

    def test_native_refusal_and_stop_never_emit_a_packet(self):
        auth = {"not_before":100,"stop":120,"run_id":pin("run")}
        args = ("funded",auth,pin("authority"),pin("scope"),pin("id"),{} ,b"malformed")
        with patch.object(courier,"verified_h4_for_witness",side_effect=ValueError("invalid proof")) as native:
            with self.assertRaises(ValueError):
                courier.witnessed_request_inputs(*args,120)
            native.assert_not_called()
            with self.assertRaises(ValueError):
                courier.witnessed_request_inputs(*args,119)
            native.assert_called_once()

    def test_malformed_renewal_never_reaches_native_verifier(self):
        auth = {"not_before":100,"stop":120}
        with patch.object(courier,"verified_h3_renewal") as native:
            for raw in (b"{}", b'{"schema":"x","statement":{},"approvals":[]}', b"x"):
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    courier.validate_renewal({},auth,raw,None,119)
            native.assert_not_called()
