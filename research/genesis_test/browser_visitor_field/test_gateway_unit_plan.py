"""Source-only checks. No systemd, sockets, OS user lookup or deployment."""
import json,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gateway_unit_plan as spec

class TestUnitPlan(unittest.TestCase):
    def plan(self):
        scope="a"*64
        return dict(scope=scope,private_bind="10.0.2.5",public_ip="1.1.1.1",origin="https://1.1.1.1:8443",
                    edge_expires=7000,aws_stop=7100,gateway_sha=spec.GATEWAY_SHA,service_account="ubuntu",
                    ready=dict(scope=scope,stop_readback=True,certificate_ip_san=True,acme_closed=True))
    def test_exact_existing_account_and_one_origin(self):
        for user in ("ubuntu","sovereign-edge"):
            got=spec.render(dict(self.plan(),service_account=user),100)
            self.assertIn("--uid="+user,got["argv"])
            self.assertIn("--gid="+user,got["argv"])
            self.assertIn("--property=CapabilityBoundingSet=",got["argv"])
            self.assertEqual(got["argv"][got["argv"].index("--port")+1],"8443")
            self.assertIn("--property=RuntimeMaxSec=6900s",got["argv"])
    def test_rejects_lax_or_wrong_plans(self):
        p=self.plan()
        for k,v in (("service_account","root"),("public_ip","127.0.0.1"),("private_bind","0.0.0.0"),("scope","../x"),
                    ("aws_stop",7301),("origin","https://1.1.1.1"),("edge_expires",7100),("gateway_sha","b"*64),
                    ("ready",dict(p["ready"],acme_closed=False))):
            with self.subTest(k=k),self.assertRaises(ValueError):
                spec.render(dict(p,**{k:v}),100)
if __name__=="__main__": unittest.main()
