"""Verify generated unit syntax without installing units or opening sockets."""
import subprocess,tempfile,unittest
from pathlib import Path
from time import time
from fresh_h45_https import units,sha256,socket_edge

class UnitTest(unittest.TestCase):
    def test_limits(self):
        now=int(time())
        kw=dict(run="a"*64,private="10.0.0.1",mac="8.8.8.8",cellular="9.9.9.9",
                now=now,expires=now+900,stop=now+920,edge=b"fixture",
                edge_sha=sha256(b"fixture").hexdigest())
        with tempfile.TemporaryDirectory() as d:
            for name,body in units(**kw).items():
                (Path(d)/name).write_bytes(body)
                self.assertNotIn(b"8443",body)
            result=subprocess.run(["systemd-analyze","verify","--man=no",*map(str,Path(d).iterdir())],
                                  capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertNotIn("Unknown",result.stderr)
        for bad in (dict(expires=now),dict(stop=now+901),dict(cellular=kw["mac"]),
                    dict(cellular="0.0.0.0"),dict(private="127.0.0.1"),dict(edge=b"changed")):
            self.assertRaises(ValueError,units,**(kw|bad))
