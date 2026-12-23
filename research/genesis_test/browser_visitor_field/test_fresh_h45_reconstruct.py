from unittest import TestCase
from fresh_h45_reconstruct import rebuild,sri,encode,fingerprint


def sample(head):
    floor=dict(head=head,height=3)
    js=b' const PROFILE = '+encode(dict(floor=floor,guidedEndsAt=88,guidedWallet=True,
        visitorReturn=None,readMode='private-single-test'))+b'\n'
    assets={str(k):b'data' for k in range(19)}
    assets.update({'verify.js':js,'index.html':b'en '+sri(js),'fr.html':b'fr '+sri(js)})
    raw=encode(dict(files={k:fingerprint(v) for k,v in assets.items()},
                    guidedEndsAt=88,profile=dict(walletFloor=floor)))
    return raw,dict(gateway_build=fingerprint(raw),stop=dict(at=88)),assets


class Reconstruction(TestCase):
    def test_two_languages(self):
        a,b='a'*64,'b'*64
        self.assertEqual(rebuild(*sample(a),a,b),sample(b)[0])

    def test_every_file(self):
        a,b='a'*64,'b'*64
        raw,plan,files=sample(a)
        for k in files:
            self.assertRaises(ValueError,rebuild,raw,plan,{**files,k:b'changed'},a,b)
        self.assertRaises(ValueError,rebuild,raw,plan,files,b,a)
