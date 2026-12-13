"""TEST-only checks. No validators or workflow triggers."""
from contextlib import redirect_stderr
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
