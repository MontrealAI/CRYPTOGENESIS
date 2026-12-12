"""Synthetic structures only. No campaigns or qualification credit."""
import sys
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import successor_capacity as sc
from tests.test_host_ladder import ladder, envelope, structure


class SuccessorChecks(TestCase):
    def setUp(self):
        self.plan = envelope()
        self.receipt = r = structure(self.plan)
        self.v = dict(binding=r["campaign_export"],diagnostic=False,qualifying_trials=1,
                      refused_mutations=70,operators=250,simultaneous=250,performers=250,epochs=160,
                      replayed=819,included_identities=250,duties=r["duty_audit"]["counts"],
                      fingerprint=ladder.cap.fingerprint(r),metrics=r["metrics"],
                      subsets=dict(complete=True,logical_bytes=r["metrics"]["shared_pool_bytes"],
                                   checkpoint=r["duty_audit"]["checkpoint"]))

    def test_previous_replay(self):
        sc.check(self.v,self.plan,self.receipt)
        for key, value in dict(diagnostic=True,qualifying_trials=0,refused_mutations=69,
                               operators=100,simultaneous=249,performers=249,epochs=159,
                               replayed=818,included_identities=249,fingerprint="a"*64).items():
            with self.subTest(field=key), self.assertRaises(ValueError):
                sc.check(dict(self.v,**{key:value}),self.plan,self.receipt)

    def test_subset_or_metric_drift(self):
        for key,value in (("complete",False),("checkpoint",{}),("logical_bytes",1)):
            v=deepcopy(self.v)
            v["subsets"][key]=value
            with self.assertRaises(ValueError):
                sc.check(v,self.plan,self.receipt)
        v=deepcopy(self.v)
        v["metrics"]["kernel_oom_kills"]=1
        with self.assertRaises(ValueError):
            sc.check(v,self.plan,self.receipt)

    def test_next_only(self):
        for n,target in ((250,256),(256,512),(512,1024),(1024,2048),(2048,4096)):
            p=sc.project(n,self.v["metrics"],1000,200000000,500000000)
            self.assertEqual(p["target"],target)
            self.assertFalse(p["admission"])
            self.assertGreaterEqual(p["proof_bytes"],500000000)
        for n in (100,500,1000):
            with self.assertRaises(ValueError):
                sc.project(n,self.v["metrics"],1000,1,1)

    def test_high_observed_growth_dominates(self):
        m = self.v["metrics"]
        a = sc.project(250,m,1000,300000000,500000000)
        b = sc.project(250,dict(m,shared_pool_bytes=7<<30,peak_workspace_growth_bytes=50<<30),
                       5000,400000000,8<<30)
        self.assertGreater(b["proof_bytes"],a["proof_bytes"])
        self.assertGreater(b["workspace_before_os_bytes"],a["workspace_before_os_bytes"])
        self.assertGreater(b["comparable_host_seconds"],a["comparable_host_seconds"])
        result = sc.compare(b,dict(self.plan["host"],free_bytes=90<<30,available_kib=9000000),10)
        self.assertFalse(result["admission"])
        self.assertGreater(result["additional_workspace_bytes"],0)
        self.assertGreater(result["additional_pss_kib"],0)
        self.assertGreater(result["additional_campaign_seconds"],0)

    def test_bad_profile(self):
        for x in (0,-1,float("inf"),float("nan")):
            with self.assertRaises(ValueError):
                sc.project(250,self.v["metrics"],x,1,1)

    def test_downstream_pins(self):
        from tempfile import TemporaryDirectory
        import json
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/"downloaded"
            stage = root/"stage-250"
            native = stage/"native"
            subset = native/"proof-subsets"
            subset.mkdir(parents=True)
            def put(path, obj):
                path.write_text(json.dumps(obj,sort_keys=True))
                return sc.ladder_index.digest(path)
            v, row = self.v, self.receipt
            pin = put(root/"host.json",self.plan)
            put(stage/"stage-plan.json",self.plan)
            v.update(host_sha256=pin,source=self.plan["source"],tree=self.plan["tree"])
            v["subsets"]["manifest_sha256"]=put(subset/"manifest.json",{"fixture":True})
            v["subsets"]["logical_bytes"]=mbytes=10000
            (subset/"000000.bin").write_bytes(bytes(mbytes))
            m=row["metrics"]
            m.update(shared_pool_bytes=mbytes,bytes_per_checkpoint=mbytes/819,
                     bytes_per_duty_rotation=8,cpu_seconds=3500)
            put(stage/"profile-summary.json",dict(return_code=0,workspace_disk_floor_hit=False,
                peak_sampled_process_pss_kib=m["peak_pss_kib"],child_cpu_seconds=3500,elapsed_s=500,
                peak_sampled_workspace_growth_bytes=m["peak_workspace_growth_bytes"]))
            v["binding"]["report_sha256"]=put(native/"report.json","fixture")
            put(stage/"campaign-stdout.json","fixture")
            v["receipt_sha256"]=put(native/"verified-local-stage.json",row)
            v["fingerprint"]=ladder.cap.fingerprint(row)
            verified=Path(tmp)/"verified.json"
            kwargs=dict(inventory_pin=sc.ladder_index.index(root,None),host_pin=pin,verified=verified,
                        verified_pin=put(verified,v),source=v["source"],tree=v["tree"],run=1,n=250)
            result=sc.from_verified(root,**kwargs)
            self.assertEqual(result["target"],256)
            self.assertFalse(result["admission"])
            for key in ("inventory_pin","host_pin","verified_pin","source","tree","run","n"):
                with self.subTest(key=key),self.assertRaises(ValueError):
                    sc.from_verified(root,**{**kwargs,key:{"run":2,"n":100}.get(key,"0"*64)})
            (subset/"000000.bin").write_bytes(b"A"*mbytes)
            with self.assertRaises(ValueError):
                sc.from_verified(root,**kwargs)
