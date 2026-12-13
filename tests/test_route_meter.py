"""TEST-only checks. No validators or workflow triggers."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_exact_ladder import exact, proposal
from tests.test_route_gate import observation
import grouped_history
import route_budget as budget
import route_meter as meter
import route_stage as stage


def events(buffer):
    return [(i, line) for i,line in enumerate(buffer.getvalue().splitlines())]


class Meter(TestCase):
    def test_elapsed_and_original_archives(self):
        # a3 has both monotonic outer clocks but no filesystem sampler.
        seq = [(0,"route_event=pack-begin ns=100"),(1,"route_event=pack-end ns=3500000100")]
        self.assertEqual(grouped_history.operation_s(seq,0,1),3.5)
        for bad in (seq[::-1],seq[:1]*2,seq[:1]+[(1,"bad")]):
            with self.assertRaises(ValueError):
                grouped_history.operation_s(bad,0,1)

    def test_full_stage_and_refuse_missing_or_changed_measurement(self):
        p,v = StringIO(),StringIO()
        with TemporaryDirectory() as d:
            base=Path(d)
            public=base/"public"
            public.mkdir()
            (public/"proof.bin").write_bytes(bytes(range(256))*4000)
            pin=stage.ladder_index.index(public,None)
            cfg=budget.layout(1025000,250,65536)
            with redirect_stderr(p):
                meta=stage.package(public,base/"parts",base/"groups",pin,cfg)
            with redirect_stderr(v):
                read=stage.restore(base/"groups",base/"unpacked",base/"copy",meta,pin)
                with meter.sample(base,"bridge"):
                    pass
            self.assertEqual(stage.ladder_index.index(base/"copy",pin),pin)
            v.write("route_restore="+json.dumps(read)+"\n")
            pack=[(0,"route_event=pack-begin ns=10"),*events(p),(1,"route_event=pack-end ns=90")]
            restore=[(0,"route_event=restore-begin ns=10"),events(v)[0],events(v)[2],
                     (1,"route_event=restore-end ns=90"),events(v)[1]]
            obs=grouped_history.staging(events(p)+pack,events(v)+restore,meta)
            self.assertEqual(set(obs),{"package","restore","bridge"})
            self.assertEqual(obs["package"]["output_allocated_bytes"],meter.allocated(base/"parts",base/"groups"))
            self.assertEqual(obs["restore"]["output_allocated_bytes"],meter.allocated(base/"unpacked",base/"copy"))
            self.assertGreater(meta["readback_ns"],0)
            self.assertEqual(meta["packaging_ns"],meta["segment_ns"]+meta["group_ns"]+meta["readback_ns"])
            for producer,reader,record in (
                ([],restore,meta),(pack,restore*2,meta),
                (pack,restore,dict(meta,packaging_ns=meta["packaging_ns"]-1)),
                (pack,restore,dict(meta,staging=dict(meta["staging"],samples=0)))):
                with self.assertRaises(ValueError):
                    grouped_history.staging(producer,reader,record)

    def test_drift_and_adverse_observations(self):
        buf=StringIO()
        with redirect_stderr(buf),patch.object(meter,"free",side_effect=[3000,4000]):
            with meter.sample(Path("."),"example") as row:
                pass
            self.assertEqual(row["peak_sampled_growth_bytes"],0)
            self.assertEqual(meter.one(events(buf),"example"),row)
        buf=StringIO()
        with redirect_stderr(buf),self.assertRaisesRegex(ValueError,"stop test"):
            with meter.sample(Path("."),"bridge"):
                raise ValueError("stop test")
        self.assertIn('"complete":false',buf.getvalue())
        with self.assertRaises(ValueError):
            meter.one(events(buf),"bridge")

    def test_predecessor_and_fresh_machine_both_priced(self):
        r=observation()
        r["previous"].update(n=250,run=49030351092)
        r.update(route_pin="1"*64,staging={"bridge":{"peak_sampled_growth_bytes":2000000000}})
        r["timing"].update(upload_action_s=12,download_action_s=16,pack_step_s=31,restore_step_s=10)
        local=dict(bytes=r["unpacked_public_bytes"],pack_s=5,restore_s=40,
                   staging={"package":{"peak_sampled_growth_bytes":8000000000,
                                       "output_allocated_bytes":3500000000}})
        plan=budget.estimate(r,r["previous"],local)
        self.assertGreater(plan["package_space"],3500000000)
        self.assertLess(plan["package_space"],8000000000)
        self.assertGreater(plan["verifier_scratch"],2000000000)
        self.assertGreater(plan["producer"]["pack_s"],31)
        self.assertGreater(plan["verifier"]["restore_s"],40)
        h=proposal()["host"]
        after=budget.verifier(h,plan,1,5000,100,restored=True)
        self.assertEqual(after["space"],plan["verifier_scratch"])

    def test_slack_separate_from_reserved_work(self):
        for n in (256,512,1024,2048):
            p=proposal(n)
            h=dict(p["host"],free_bytes=10**14)
            q=exact.budget(p["request"],p["projection"],h,p["source"],p["tree"])
            exact.validate(q,n,p["source"],p["tree"])
            self.assertEqual(sum(q["storage"].values()),h["free_bytes"])
            self.assertGreater(q["storage"]["unallocated"],0)
            self.assertGreater(q["storage"]["working"],q["projection"]["working_bytes"])
            need=q["projection"]["workspace_before_os_bytes"]+q["storage"]["os_floor"]
            for free in (h["free_bytes"]-65536,need,need-1):
                self.assertEqual(exact.remaining(q,free,h["available_kib"])["missing_bytes"],max(0,need-free))
            altered=deepcopy(q)
            altered["storage"]["unallocated"]=0
            with self.assertRaises(ValueError):
                exact.validate(altered,n,p["source"],p["tree"])

    def test_packaging_keeps_original_os_floor(self):
        for free in (3899,3900,4000):
            current = budget.transfer_fit(dict(free_bytes=free),"package",1000,900,parts=1000,
                                          os_floor=1500)
            self.assertEqual(current["missing_bytes"],max(0,3900-free))
            self.assertEqual(current["os_floor"],1500)

    def test_measured_reader_is_admitted_on_its_own_host(self):
        p=proposal()
        r=observation()
        r["previous"].update(run=49030351092)
        r.update(route_pin="2"*64)
        r["timing"].update(upload_action_s=12,download_action_s=16)
        route=budget.estimate(r,r["previous"])
        full=p["projection"]["staging_replay_bytes"]
        route.update(verifier_download_space=full+10,verifier_scratch=200000)
        h=p["host"]
        self.assertFalse(budget.producer(h,p["projection"],route,1)["route_deficits"])
        check=lambda host:budget.verifier(host,route,1,full,100)
        self.assertGreater(check(h)["space"],full+10)
        self.assertFalse(check(h)["hold"])
        self.assertGreater(check(dict(h,free_bytes=full))["deficits"]["bytes"],0)
        # Producer copies still require their own measured reservation.
        projected=dict(h,route=dict(route,package_space=h["free_bytes"]))
        self.assertGreater(exact.assess(p["projection"],projected,21000)["deficits"]["additional_workspace_bytes"],0)

    def test_fallback_checks_same_seal_and_public_names(self):
        from contextlib import chdir
        for name in ("proof.bin","journals/vote.json","operators/test","private/key","issuer.key",
                     "keys/a","signer/events","state.db-wal","cache.sqlite-shm","db.sqlite3-journal"):
            with TemporaryDirectory() as d, chdir(d):
                root=Path("scale-public")
                path=root/name
                path.parent.mkdir(parents=True)
                path.write_bytes(b"test")
                pin=stage.ladder_index.index(root,None)
                with patch.dict(os.environ,INDEX=pin):
                    if name=="proof.bin":
                        stage.execute("fallback",None)
                        path.write_bytes(b"changed")
                    with self.assertRaises(ValueError):
                        stage.execute("fallback",None)
        workflow=stage.WORKFLOW.read_text()
        self.assertIn("if: failure() && steps.fallback.outcome == 'success'",workflow)

    def test_reader_keeps_pre_download_os_reserves(self):
        host = dict(proposal()["host"],free_bytes=100000,available_kib=100000)
        route = dict(verifier_download_space=30000, verifier_scratch=2000,
                     verifier=dict(verify_s=5,finish_s=1,download_s=3,restore_s=2))
        first = budget.verifier(host,route,1,32000,2000)
        self.assertFalse(first["hold"])
        self.assertEqual(first["reserve"],dict(os_floor=9000,os_reserve_kib=13000))
        smaller = dict(host,free_bytes=10000,available_kib=14000)
        # A percentage of the depleted balance would incorrectly admit both.
        self.assertFalse(budget.verifier(smaller,route,1,32000,2000,True)["hold"])
        result = budget.verifier(smaller,route,1,32000,2000,True,initial=first["reserve"])
        self.assertTrue(result["hold"])
        self.assertEqual(result["deficits"]["bytes"],1000)
        self.assertEqual(result["deficits"]["ram_kib"],1000)
        self.assertEqual(result["space"],2000)
        ample = dict(host,free_bytes=200000,available_kib=200000)
        self.assertEqual(budget.reader_reserve(ample,first["reserve"]),budget.reader_reserve(ample))

    def test_reader_admission_is_bound_and_blocks_restore_before_unpack(self):
        env = dict(GITHUB_RUN_ID="123",GITHUB_RUN_ATTEMPT="1",READER_START="9",
                   PLAN="a"*64,ROUTE_PIN="b"*64,INDEX="c"*64)
        with TemporaryDirectory(dir=Path.cwd()) as d, patch.dict(os.environ,env,clear=True):
            os.environ.update(GITHUB_ENV=str(Path(d)/"env"),RUNNER_TEMP=d)
            with self.assertRaisesRegex(ValueError,"admission"):
                stage.reader_floor()
            reserve = dict(os_floor=9000,os_reserve_kib=13000)
            stage.reader_floor(reserve)
            k,v = Path(os.environ["GITHUB_ENV"]).read_text().strip().split("=",1)
            os.environ[k]=v
            self.assertEqual(stage.reader_floor(),reserve)
            for field in env:
                with patch.dict(os.environ,{field:"changed"}),self.assertRaisesRegex(ValueError,"admission"):
                    stage.reader_floor()
            meta = dict(plan=dict(groups=[dict(bytes=1000)]),stream=dict(stream_bytes=1000))
            for n in (250,256,512,1024,2048):
                with (redirect_stdout(StringIO()),patch.object(stage,"registered"),
                      patch.object(stage.prior,"read",return_value=meta),
                      patch.object(stage,"restore") as restore,patch.object(os,"statvfs") as fs):
                    fs.return_value.f_bavail,fs.return_value.f_frsize = 11000,1
                    with self.assertRaisesRegex(ValueError,"400 more bytes"):
                        stage.execute("restore",dict(target=n,previous={}))
                    restore.assert_not_called()

    def test_distinct_staging_minima(self):
        usage = dict(package=dict(minimum_free=5001),restore=dict(minimum_free=6001),
                     bridge=dict(minimum_free=7001))
        reader = dict(admission_reserve=dict(os_floor=6000),replay_reserve=dict(os_floor=7000))
        grouped_history.check_staging_reserves(usage,5000,reader)
        for phase in usage:
            drift = deepcopy(usage)
            drift[phase]["minimum_free"] -= 2
            with self.assertRaisesRegex(ValueError,"OS reserve"):
                grouped_history.check_staging_reserves(drift,5000,reader)

    def test_clean_reader_across_download_and_recheck(self):
        plan = proposal()
        host = plan["host"]
        record = observation()
        host.update(route=budget.estimate(record,plan["request"]["previous"]),
                    route_record_sha256=stage.ladder_index.digest(stage.RECORD))
        meta = dict(plan=dict(inventory="c"*64,groups=[dict(bytes=1000)]),
                    stream=dict(stream_bytes=1000),pin="pin")
        with (TemporaryDirectory() as d,patch.dict(os.environ,dict(GITHUB_RUN_ID=str(host["run"]),
              GITHUB_RUN_ATTEMPT="1",READER_START="1",PLAN="a"*64,ROUTE_PIN="b"*64,
              INDEX="c"*64,RUNNER_TEMP=d,GITHUB_ENV=str(Path(d)/"env")),clear=True),
              patch.object(stage,"registered",return_value=record),
              patch.object(stage.prior,"read",return_value=meta),
              patch.object(stage.groups,"group_pin",return_value="pin"),
              patch.object(stage.ladder,"measure") as measure,redirect_stdout(StringIO()) as log):
            host.update(affinity=list(range(8)),cpu_max=["max","100000"])
            measure.return_value=host
            stage.check_reader(plan,Path(d),False)
            k,v=Path(os.environ["GITHUB_ENV"]).read_text().strip().split("=",1)
            os.environ[k]=v
            measure.return_value=dict(host,sampled_at=130,free_bytes=host["free_bytes"]-10000)
            stage.check_reader(plan,Path(d),True)
            a,b = [json.loads(line.split("=",1)[1]) for line in log.getvalue().splitlines()]
            self.assertEqual(a["reserve"],b["reserve"])
            self.check_log(plan,meta,log,a,b)
            measure.return_value=dict(host,free_bytes=b["reserve"]["os_floor"]+b["space"]-1)
            with self.assertRaisesRegex(ValueError,"inadequate fresh verifier"):
                stage.check_reader(plan,Path(d),True)

    def check_log(self,plan,meta,log,a,b):
        host = plan["host"]
        job = dict(id=5,run_id=host["run"],started_at="1970-01-01T00:00:01Z")
        first,second = log.getvalue().splitlines()
        events = [(90,"Bound replay job 5 to original start "+job["started_at"]),
                  (100,first),(101,"route_event=reader-end ns=1"),
                  (105,"route_event=restore-begin ns=2"),(115,"route_event=restore-end ns=3"),
                  (130,second),(150,"TEST readback {}")]
        read = grouped_history.reader_admissions
        self.assertEqual(read(events,job,plan,meta),[a,b])
        for pos,check in ((1,a),(5,b)):
            for key in ("remaining_s","needed_s","space","pss_kib"):
                changed = events.copy()
                altered = dict(check)
                altered[key] -= 1
                changed[pos] = (events[pos][0],"reader_check="+json.dumps(altered))
                with self.subTest(pos=pos,key=key), self.assertRaisesRegex(ValueError,"reader costs"):
                    read(changed,job,plan,meta)
        for patch_host in (dict(sampled_at=103),dict(cpu_max=["800000","100000"]),
                           dict(affinity=list(range(1,9))),dict(busy_fraction=1.0)):
            changed = events.copy()
            altered = dict(b,host=dict(b["host"],**patch_host))
            changed[5] = (130,"reader_check="+json.dumps(altered))
            with self.assertRaises(ValueError):
                read(changed,job,plan,meta)
        with self.assertRaises(ValueError):
            read(events,dict(job,id=6),plan,meta)
        with self.assertRaises(ValueError):
            read(events,job,plan,dict(meta,stream=dict(stream_bytes=10**12)))
        for bad in (events[:1]+events[2:],events+[events[5]],
                    events[:4]+[events[5],events[4]]+events[6:]):
            with self.assertRaisesRegex(ValueError,"misplaced"):
                read(bad,job,plan,meta)

    def test_recompute_metered_reader_costs(self):
        from tests.test_replay_meter import basis
        plan = proposal()
        record = observation()
        record.update(reader=basis(),route_pin="2"*64)
        record["previous"].update(run=60000000001)
        record["timing"].update(upload_action_s=12,download_action_s=16)
        route = budget.estimate(record,record["previous"])
        plan["host"]["route"] = route
        wire = route["geometry"]["archive_bytes"]
        raw = route["geometry"]["public_bytes"]
        meta = dict(plan=dict(groups=[dict(bytes=wire)]),stream=dict(stream_bytes=raw))
        host = dict(run=plan["host"]["run"],attempt=1,effective_cores=2,cpu_max=["max","100000"],
                    affinity=[0,1],free_bytes=90_000_000_000,available_kib=15_000_000,
                    busy_fraction=.01,sampled_at=100)
        p = plan["projection"]
        def cost(h,initial=None):
            return budget.verifier(h,route,1,p["staging_replay_bytes"],p["peak_pss_kib"],
                                   restored=initial is not None,actual=2*wire+raw,initial=initial)
        a = cost(host)
        b = cost(dict(host,sampled_at=130,free_bytes=host["free_bytes"]-2*wire-raw),a["reserve"])
        self.assertEqual(b["space"],route["reader"]["scratch_bytes"])
        self.assertEqual(b["pss_kib"],route["reader"]["memory_kib"])
        log = StringIO()
        for row in (a,b):
            print("reader_check="+json.dumps(row),file=log)
        self.check_log(plan,meta,log,a,b)
