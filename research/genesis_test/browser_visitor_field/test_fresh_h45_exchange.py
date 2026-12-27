"""Channel framing checks only. No keys, network, signatures or activation."""
import unittest
from fresh_h45_exchange import RemoteOwner,parse,encode,sha256,digest

RUN="a"*64
AUTH="b"*64
STOP=200

def reply(raw,deadline):
    return encode(dict(context=parse(raw)["context"],request=sha256(raw).hexdigest(),result={"offline":True}))

class TestCourier(unittest.TestCase):
    def remote(self,channel=reply,now=100):
        return RemoteOwner(RUN,AUTH,STOP,channel,lambda:now)

    def test_order(self):
        r=self.remote()
        r.renewal(RUN,STOP)
        g={"body":{},"proof":{}}
        r.owner_sponsor(g,digest(g),STOP)
        self.assertRaises(ValueError,r.owner_witness,5,{},RUN,STOP)
        for height in (4,5):
            self.assertTrue(r.owner_witness(height,{},RUN,STOP)["offline"])
        self.assertRaises(ValueError,r.renewal,RUN,STOP)

    def test_challenge_and_retry(self):
        def wrong(raw,t):
            result=parse(reply(raw,t))
            result["context"]["challenge"]="c"*64
            return encode(result)
        r=self.remote(wrong)
        self.assertRaises(ValueError,r.renewal,RUN,STOP)
        r.exchange=reply
        self.assertRaises(ValueError,r.renewal,RUN,STOP)

    def test_expiry_and_cross_run(self):
        self.assertRaises(ValueError,self.remote(now=STOP).renewal,RUN,STOP)
        self.assertRaises(ValueError,self.remote().renewal,AUTH,STOP)
        self.assertRaises(ValueError,self.remote().renewal,RUN,STOP+1)
