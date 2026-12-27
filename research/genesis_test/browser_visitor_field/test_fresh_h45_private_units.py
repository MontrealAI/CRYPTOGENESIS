from fresh_h45_private_units import render,binding,fingerprint
from fresh_h45_supervisor import Edge
from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
import time,subprocess


class PrivateUnits(TestCase):
    def test_owner_only(self):
        now=int(time.time())
        run,client,server,prior=[c*64 for c in 'abcd']
        kw=dict(run=run,client=client,server=server,prior=prior,mac='8.8.8.8',
                cellular='9.9.9.9',private='10.0.0.2',now=now,stop=now+980,
                expires=now+960,edge=b'test',edge_sha=fingerprint(b'test'),
                channel=binding(run,client,server,now+980))
        files,conf=render(**kw)
        svc=files['omega-h45-'+run+'.service']
        self.assertIn(fingerprint(conf).encode(),svc)
        self.assertIn(b'StartLimitBurst=1',svc)
        self.assertNotIn(b'gateway.py serve',svc)
        self.assertRaises(ValueError,render,**dict(kw,stop=now+981))
        with TemporaryDirectory() as d:
            for k,v in files.items():
                (Path(d)/k).write_bytes(v)
            r=subprocess.run(['systemd-analyze','verify','--man=no',*map(str,Path(d).iterdir())],
                             capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertNotIn('Unknown',r.stderr)

    def test_close_before_release(self):
        e=Edge(None,None,None,None)
        e.close()
        self.assertRaises(ValueError,e.start,None,None)
        self.assertIsNone(e.child)
