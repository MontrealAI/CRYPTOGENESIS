from unittest import TestCase
from unittest.mock import Mock
from fresh_h45_locked_exchange import request,response,relay,controller,encode,fingerprint


class Locked(TestCase):
    def setUp(self):
        self.p=dict(plan=dict(run='1'*64,stop=dict(at=9)),decision={},rows={},manifest='',assets={})
        self.pin=fingerprint(encode(self.p))
        self.a,self.b=Mock(),Mock()
        self.a.window.stop=self.b.window.stop=9
        self.raw=request(self.p,self.pin,'2'*64,9)

    def test_forward(self):
        self.a.read.return_value=self.raw
        self.b.read.return_value=response(self.raw)
        relay(self.a,self.b,'1'*64,fingerprint(encode({})))
        self.a.write.assert_called_once_with(response(self.raw))

    def test_replay(self):
        self.a.read.return_value=response(self.raw)
        self.assertRaises(ValueError,controller,self.a,self.p,self.pin)

    def test_wrong_window(self):
        self.a.window.stop=10
        self.assertRaises(ValueError,controller,self.a,self.p,self.pin)
        self.a.write.assert_not_called()

    def test_changed_payload(self):
        self.p['rows']['a']=True
        self.assertRaises(ValueError,controller,self.a,self.p,self.pin)
        self.a.write.assert_not_called()
