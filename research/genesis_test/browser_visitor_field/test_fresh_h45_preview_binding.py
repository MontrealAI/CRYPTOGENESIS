from unittest import TestCase
from fresh_h45_preview_binding import historical_files,h,digest,canonical


def packet(pin):
    scope=dict(decision=pin,stop=123)
    guest=dict(scope=scope,scope_pin=digest(scope))
    receipt=canonical(dict(decision=pin,scope=digest(scope)))+b'\n'
    boot=dict(guest_config=guest,guest_config_pin=digest(guest),provider=h(receipt))
    return {'bootstrap.json':canonical(boot)+b'\n','provider/stop-readback.json':receipt,'seal':b'fixed'}


class Binding(TestCase):
    def test_recover_exact(self):
        self.assertEqual(historical_files(packet('b'),'a','b'),packet('a'))

    def test_drift(self):
        payload=packet('b')
        payload['provider/stop-readback.json']=packet('c')['provider/stop-readback.json']
        self.assertRaises(ValueError,historical_files,payload,'a','b')
