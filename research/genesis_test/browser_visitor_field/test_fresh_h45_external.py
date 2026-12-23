import unittest
from unittest.mock import Mock,patch
from tempfile import TemporaryDirectory
from pathlib import Path
from fresh_h45_external import External,local,parse,encode,fingerprint
from test_fresh_h45_publication import fixture


class Readback(unittest.TestCase):
    def test_external(self):
        with TemporaryDirectory() as d:
            root=Path(d).resolve()
            control=Mock()
            control.window.stop=80
            independent=Mock()
            task=External(control,'d'*64,root,independent)
            def digest():return fingerprint(control.write.call_args.args[0])
            control.read.side_effect=lambda n:digest().encode()
            independent.side_effect=lambda *args:digest()
            for h in (3,4,5):
                m,manifest,data=fixture(h,None)
                out=root/('proof-'+str(h))
                out.mkdir()
                (out/'SHA256SUMS').write_bytes(manifest)
                (out/'pins.json').write_bytes(data['pins.json'])
                if h==5:
                    independent.side_effect=lambda *args:'0'*64
                    self.assertRaises(ValueError,task,'a'*64,m['snapshot'],80)
                    self.assertRaises(ValueError,task,'a'*64,m['snapshot'],80)
                else:self.assertTrue(task('a'*64,m['snapshot'],80))
            self.assertEqual(control.write.call_count,3)

    def test_relay_order(self):
        from test_fresh_h45_relay import Relay
        from fresh_h45_relay import serve
        r=Relay()
        r.setUp()
        seen=[]
        def check(c,p,run,build,h):seen.append((h,p.write.call_count))
        serve(r.control,r.peer,r.run,r.prior,200,lambda:(r.final,'4'*64),Mock(),Mock(),check)
        self.assertEqual(seen,[(3,1),(4,3),(5,4)])
