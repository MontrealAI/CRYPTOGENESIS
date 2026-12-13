"""Recovery input checks only. No new validator work or schedule credit."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import runpy
import sys
from hashlib import sha256
import json
import os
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

    def prelaunch(self, changes=None, branch="research/docket-184-exact-250-a4", now=106):
        import exact_controller
        host = dict(self.h, affinity=list(range(4)), cpu_max=["max","100000"])
        plan = exact.budget(self.req,self.p,host,"a"*40,"b"*40)
        raw = json.dumps(plan).encode()
        pin = sha256(raw).hexdigest()
        env = dict(GITHUB_REF_NAME=branch,GITHUB_RUN_ATTEMPT="1",GITHUB_RUN_ID=str(host["run"]),
                   EXACT_N="250",SCALE_STOP_AT=str(host["stop_at"]),PLAN_SHA256=pin)
        fields = ("run","attempt","affinity","cpu_max","effective_cores","busy_fraction",
                  "available_kib","free_bytes","free_inodes","fd_soft","spare_tasks")
        sample = dict({k:host[k] for k in fields},sampled_at=106)
        sample.update(changes or {})
        out, err = StringIO(), StringIO()
        with TemporaryDirectory() as folder:
            path = Path(folder)/"host.json"
            path.write_bytes(raw)
            (path.parent/"exact-request.json").write_text(json.dumps(self.req))
            argv = [str(exact.HERE/"read_budget.py"),str(path),"250","160","a"*40,"b"*40]
            with (patch.object(exact_controller,"HERE",path.parent), patch.dict(os.environ,env),
                  patch.object(exact,"LIVE_250_REF","research/docket-184-exact-250-a4"),
                  patch.object(exact,"QUALIFIED_250",None), patch.object(sys,"argv",argv),
                  patch("time.time",side_effect=[102,now]), redirect_stdout(out), redirect_stderr(err),
                  patch.object(host_ladder,"measure",return_value=sample) as measure):
                try:
                    runpy.run_path(argv[0],run_name="__main__")
                except ValueError:
                    self.assertEqual(out.getvalue(),"")
                    raise
                measure.assert_called_once_with(path.parent)
        self.assertEqual(len(out.getvalue().splitlines()),7)
        self.assertEqual(len(err.getvalue().splitlines()),1)
        return plan,pin,err.getvalue().strip()

    def test_installed_recheck_before_250_draw(self):
        plan,_,_ = self.prelaunch()
        d = exact.remaining(plan,0,0)
        for change in (dict(free_bytes=d["missing_bytes"]-1),dict(available_kib=d["missing_kib"]-1),
                       dict(busy_fraction=.99),dict(affinity=[4,5,6,7]),dict(cpu_max=["400000","100000"]),
                       dict(sampled_at=101),dict(attempt=2),dict(run=2)):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.prelaunch(change)
        with self.assertRaises(ValueError):
            self.prelaunch(branch=exact.RECOVERY_REF)
        with self.assertRaises(ValueError):
            self.prelaunch(now=plan["host"]["stop_at"]-plan["projected_seconds"])

    def test_downloaded_prelaunch_record(self):
        from grouped_history import producer_admission
        plan,pin,line = self.prelaunch()
        start = (102,'bash scripts/scale_test/installed.sh "stage-$N"')
        draw = (109,"Pre-worker TEST draw SHA-256 "+"d"*64)
        sample = (106.4,line)
        rows = [start,sample,draw]
        row = producer_admission(rows,plan,pin)
        self.assertFalse(row["result"]["hold"])
        row["sample"]["free_bytes"] = 1
        lie = (106.4,"TEST prelaunch "+json.dumps(row))
        for bad in ([start,draw],[start,draw,sample],[start,sample,sample,draw],
                    [start,lie,draw],[start,(105,line),draw]):
            with self.assertRaises(ValueError):
                producer_admission(bad,plan,pin)
        with self.assertRaises(ValueError):
            producer_admission(rows,plan,"0"*64)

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
        retired = [f"research/docket-184-exact-250-a{i}" for i in (1,2,3)]
        future = "research/docket-184-exact-250-a4"
        with patch.object(exact,"LIVE_250_REF",None):
            for branch in (*retired,future,None):
                with self.assertRaises(ValueError):
                    exact.recovery_ref(branch,60000000001)
            with self.assertRaisesRegex(ValueError,"no outstanding"):
                exact.live_request(self.req)
        for branch in (*retired,"research/docket-184-exact-256-a4"):
            with patch.object(exact,"LIVE_250_REF",branch),self.assertRaises(ValueError):
                exact.recovery_ref(branch,60000000001)
        with patch.object(exact,"LIVE_250_REF",future):
            exact.recovery_ref(future,60000000001)
            for uid in exact.FAILED_250:
                with self.assertRaises(ValueError):
                    exact.recovery_ref(future,uid)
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

    def test_controller_checks_every_fresh_request(self):
        import exact_controller
        fresh = "research/docket-184-exact-250-a4"
        env = dict(GITHUB_REF_NAME=fresh,GITHUB_RUN_ATTEMPT="1",GITHUB_RUN_ID="60000000001")
        with (TemporaryDirectory() as d,patch.object(exact_controller,"HERE",Path(d)),
              patch.object(exact,"LIVE_250_REF",fresh),patch.object(exact,"QUALIFIED_250",None),
              patch.dict(os.environ,env)):
            (Path(d)/"exact-request.json").write_text(json.dumps(self.req))
            self.assertEqual(exact_controller.request(),self.req)
            for change in (dict(GITHUB_REF_NAME=exact.RECOVERY_REF),dict(GITHUB_RUN_ATTEMPT="2"),
                           dict(GITHUB_REF_NAME=fresh+"1"),dict(GITHUB_RUN_ID="49030351092")):
                with patch.dict(os.environ,change),self.assertRaises(ValueError):
                    exact_controller.request()
            with patch.object(exact,"QUALIFIED_250",{}),self.assertRaises(ValueError):
                exact_controller.request()

    def test_authenticated_result_bound_independently_of_archived_reader(self):
        import reader_recovery
        fresh = "research/docket-184-exact-250-a4"
        prev = dict(n=250,run=60000000001,source="a"*40,tree="b"*40,host_pin="1"*64,
                    inventory_pin="2"*64,verified_pin="3"*64)
        pins = dict(branch=fresh,previous=prev,draw_sha256="4"*64,route_pin="5"*64)
        rec = dict(previous=prev,route_pin=pins["route_pin"],participation=dict(draw_sha256=pins["draw_sha256"]))
        req = dict(self.req,target=256,previous=prev)
        with (TemporaryDirectory() as d,patch.object(exact,"HERE",Path(d)),
              patch.object(exact,"LIVE_250_REF",fresh),patch.object(exact,"QUALIFIED_250",None)):
            path = Path(d)/"verified-250.json"
            path.write_text(json.dumps(prev))
            with self.assertRaises(ValueError):
                exact.live_request(req)
            with patch.object(exact,"QUALIFIED_250",pins):
                self.assertEqual(exact.live_request(req)["terminal"],831)
                exact.check_250_route(prev,rec)
                for bad in (dict(rec,route_pin="6"*64),dict(rec,participation={}),
                            dict(rec,participation=dict(draw_sha256=reader_recovery.DRAW)),
                            dict(rec,previous=reader_recovery.BASE)):
                    with self.assertRaises(ValueError):
                        exact.check_250_route(prev,bad)
                for field in ("run","source","tree","host_pin","inventory_pin","verified_pin"):
                    other = dict(prev)
                    other[field] = prev[field]+1 if field=="run" else "0"*len(prev[field])
                    path.write_text(json.dumps(other))
                    with self.assertRaisesRegex(ValueError,"qualified 250"):
                        exact.live_request(dict(req,previous=other))
