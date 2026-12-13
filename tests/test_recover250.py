"""Recovery input checks only. No new validator work or schedule credit."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_exact_ladder import exact, proposal, synthetic, host_ladder, receipt_bridge
from tests.test_route_gate import observation
import recover250 as recovery
import route_stage as route
import route_budget as budget


class Recovery(TestCase):
    def setUp(self):
        self.r = exact.recovery_basis()
        self.req = dict(target=250,policy=deepcopy(exact.POLICY),previous=self.r["previous"])
        self.p = dict(recovery.capacity.recovery_projection(),prior=self.req["previous"])
        self.h = dict(proposal()["host"],effective_cores=4,free_bytes=90_000_000_000,
                      available_kib=15_000_000,run=60000000001,sampled_at=101)
        self.route = budget.estimate(self.r,self.req["previous"])
        self.h.update(budget.producer(self.h,self.p,self.route,1))

    def test_prefix_overhead_outside_the_timed_join(self):
        self.assertEqual(self.p["prefix_overhead"],dict(height=494,observed_extra_ns=5566752485,
                         projected_cpu_seconds=2271,comparable_seconds=692))
        self.assertEqual(self.p["comparable_host_seconds"],19095)
        self.assertEqual(self.p["projected_cpu_seconds"],62747)
        before = dict(self.h,stop_at=self.h["sampled_at"]+19094)
        self.assertEqual(exact.assess(self.p,before,19094)["deficits"]["additional_campaign_seconds"],1)
        bad = deepcopy(self.p)
        bad["prefix_overhead"]["projected_cpu_seconds"]=0
        with self.assertRaises(ValueError):
            exact.budget(self.req,bad,self.h,"a"*40,"b"*40)

    def test_full_250(self):
        plan = exact.budget(self.req,self.p,self.h,"a"*40,"b"*40)
        self.assertFalse(plan["hold"])
        exact.validate(plan,250,"a"*40,"b"*40)
        self.assertEqual([plan["stage"][k] for k in ("epochs","first","last","duties","terminal")],
                         [160,501,816,1578,819])
        row = synthetic(plan)
        row["metrics"]["mean_cpu_cores"] = 3.7
        verify = lambda r: host_ladder.check_receipt(r,plan,row["campaign_export"])
        verify(row)
        self.assertEqual(receipt_bridge.refuse_mutations(row,verify),70)
        self.assertGreater(plan["runtime"]["public_proof_reservation_bytes"],320<<20)

    def test_recovery_input_and_readback_share_one_ref(self):
        import exact_controller, grouped_history
        self.assertIs(grouped_history.exact.recovery_ref,exact_controller.exact.recovery_ref)
        exact.recovery_ref("research/docket-184-exact-250-a3",60000000001)
        for branch in ("research/docket-184-exact-250-a2","research/docket-184-exact-250-a4",
                       "research/docket-184-exact-256-a3"):
            with self.assertRaises(ValueError):
                exact.recovery_ref(branch,60000000001)
        with TemporaryDirectory() as folder,patch.object(exact,"HERE",Path(folder)):
            for uid in (49015875901,49029348953,49030351092):
                with self.assertRaises(ValueError):
                    exact.recovery_ref(exact.RECOVERY_REF,uid)
                prev=dict(exact.FIRST,run=uid,inventory_pin="a"*64,verified_pin="b"*64)
                if uid == 49029348953:
                    prev.update(source="6b48c7c2245197fe3800901d3f1c06afa6f4047c",tree="5"*40,host_pin="4"*64)
                if uid == 49030351092:
                    import reader_recovery
                    prev.update(reader_recovery.BASE)
                    prev["inventory_pin"]="022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
                (Path(folder)/"verified-250.json").write_text(json.dumps(prev))
                with self.assertRaises(ValueError):
                    exact.live_request(dict(self.req,target=256,previous=prev))

    def test_only_historical_pair_and_trace(self):
        for field in self.r["previous"]:
            bad = deepcopy(self.req)
            bad["previous"][field] = 999 if field in ("n","run") else "0"*len(bad["previous"][field])
            with self.subTest(field=field), self.assertRaises(ValueError):
                exact.registration(bad)
        for k in self.r:
            if k in ("previous","timing","control","producer_log_sha256","replay_log_sha256"):
                continue
            with self.subTest(k=k),self.assertRaises(ValueError):
                budget.validate(dict(self.r,**{k:"changed"}),self.req["previous"])
        with self.assertRaises(ValueError):
            exact.budget(self.req,dict(self.p,working_bytes=1),self.h,"a"*40,"b"*40)
        with self.assertRaises(ValueError):
            recovery.capacity.project(100,{},1,1,1)

    def test_refuse_failed_250_for_256(self):
        with patch.object(route.prior,"read",return_value=observation()):
            with self.assertRaisesRegex(ValueError,"failed 250"):
                route.registered(proposal()["request"])

    def test_admit_only_external_grouped_recovery_for_256(self):
        prev=dict(self.req["previous"],n=250,run=60000000001)
        req=dict(self.req,target=256,previous=prev)
        with TemporaryDirectory() as d,patch.object(exact,"HERE",Path(d)):
            with self.assertRaises(ValueError):
                exact.registration(req)
            (Path(d)/"verified-250.json").write_text(json.dumps(prev))
            self.assertEqual(exact.registration(req)["terminal"],831)
            rec=dict(observation(),previous=prev,route_pin="6"*64,participation=dict(draw_sha256="3"*64))
            rec["timing"].update(upload_action_s=30,download_action_s=22)
            self.assertGreater(budget.estimate(rec,prev)["verifier_job_s"],0)
            with self.assertRaises(ValueError):
                exact.registration(dict(req,previous=dict(prev,verified_pin="0"*64)))

    def test_fresh_resource_and_transfer_gates(self):
        for k,v in (("effective_cores",2),("available_kib",6552560),("free_bytes",40000000000),
                    ("stop_at",18000),("busy_fraction",0.50)):
            with self.subTest(k=k):
                self.assertTrue(exact.budget(self.req,self.p,dict(self.h,**{k:v}),"a"*40,"b"*40)["hold"])
        self.assertTrue(budget.verifier(self.h,self.route,1,self.p["staging_replay_bytes"],
                                        self.p["peak_pss_kib"],actual=120_000_000_000)["hold"])

    def test_zip_pin_and_duplicate(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            p = folder/"one.zip"
            obj = dict(id=1,bytes=3,sha256=sha256(b"abc").hexdigest())
            p.write_bytes(b"abc")
            self.assertEqual(recovery.select(folder,[obj]),{1:p})
            (folder/"two.zip").write_bytes(b"abc")
            with self.assertRaises(ValueError):
                recovery.select(folder,[obj,dict(obj,id=2,sha256="0"*64)])
            p.unlink()
            with self.assertRaises(ValueError):
                recovery.select(folder,[dict(obj,bytes=2)])
