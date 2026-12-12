"""Offline checks of the registered route. No campaign or qualification credit."""
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from tests.test_legacy_cutover import history, lc
from tests.test_exact_ladder import proposal
import route_budget as b
import route_stage as stage
import route_timing as log


def observation():
    prior = dict(b.exact.FIRST, inventory_pin="a"*64, verified_pin="b"*64)
    timing = dict(archive_bytes=300000000,artifact_id=22,archive_sha256="2"*64,profiled_elapsed_s=3000,
                  zip_and_upload_action_s=14,download_and_unpack_action_s=20,producer_tail_s=2,
                  verifier_result_and_cleanup_s=6,verifier_setup_s=45,command_outside_profile_s=200,
                  inventory_seal_s=4,replay_and_verify_s=90)
    return dict(previous=prior,timing=timing,route_pin=None,producer_log_sha256="3"*64,
                replay_log_sha256="4"*64,unpacked_public_bytes=1200000000,control=b.CONTROL,
                objects=[dict(id=22,sha256="2"*64,bytes=300000000)])


def fixture():
    def lines(seq):
        return "\n".join(datetime.fromtimestamp(1700000000+t,timezone.utc).isoformat().replace("+00:00","Z")+
                         " "+body for t,body in seq)
    pin = "f"*64
    p = [(0,"Current runner version: test"),(41,"##[group]Run set -euo pipefail"),
         (42,'bash scripts/scale_test/installed.sh "stage-$N"'), (43,"  SCALE_STOP_AT: 1700020110"),
         (2000,"##[group]Run set -euo pipefail"),(2001,'index="$(python -IB scripts/scale_test/ladder_index.py'),
         (2004,log.UPLOAD),(2005,"Beginning upload of artifact content"),(2013,"Finished uploading artifact content"),
         (2014,"SHA256 digest of uploaded artifact zip is "+pin),
         (2015,"Artifact stage has been successfully uploaded! Final size is 99 bytes. Artifact ID is 51"),
         (2019,"Complete job")]
    v = [(0,"Current runner version: test"),(55,log.DOWNLOAD),
         (56,"- stage (ID: 51, Size: 99, Expected Digest: sha256:"+pin+")"),
         (57,"Starting download of artifact to: temp"),(74,"SHA256 digest of downloaded artifact is "+pin),
         (75,"Download artifact has finished successfully"),(76,"##[group]Run set -euo pipefail"),
         (200,log.UPLOAD),(201,"Finalizing artifact upload"),(207,"Complete job")]
    return lines(p),lines(v),dict(id=51,name="stage",size_in_bytes=99,digest="sha256:"+pin)


class Route(TestCase):
    def test_250_credit_and_dispatch_are_separate(self):
        s = history()
        s["run"].update(status="in_progress",conclusion=None)
        s["jobs"][2].update(status="in_progress",conclusion=None)
        self.assertIn(lc.STAGE,lc.passed250(s))
        with self.assertRaises(ValueError):
            lc.ended(s)
        s["jobs"][1]["steps"][2].update(conclusion="failure")
        with self.assertRaises(ValueError):
            lc.passed250(s)

    def test_timer_offset_and_combined_operations(self):
        t = log.stage250(*fixture(),dict(elapsed_s=1900))
        self.assertEqual(t["post_timer_margin_upper_s"],1430)
        self.assertEqual(t["campaign_command_budget_s"],20069)
        self.assertEqual(t["command_outside_profile_s"],59)
        self.assertEqual(t["replay_and_verify_s"],124)
        self.assertEqual(t["zip_and_upload_action_s"],11)
        self.assertEqual(t["download_and_unpack_action_s"],20)
        self.assertIsNone(t["separate_zip_s"])
        self.assertIsNone(t["separate_unpack_s"])

    def test_refuse_timing_substitution(self):
        p,v,a = fixture()
        for left,right,meta in ((p,v,dict(a,id=5)),(p,v.replace("f"*64,"e"*64),a),
                                (p.replace("SCALE_STOP_AT","unused"),v,a),(p,v,dict(a,size_in_bytes=98))):
            with self.assertRaises(ValueError):
                log.stage250(left,right,meta,dict(elapsed_s=1900))
        with self.assertRaises(ValueError):
            log.stage250(p,v,a,dict(elapsed_s=2020))

    def test_group_control_and_route_binding(self):
        c = b.control()
        self.assertEqual(c["replayed"],47)
        self.assertFalse(c["qualification_credit"])
        x = observation()
        for bad in (dict(x,control="1"*64),dict(x,objects=[]),dict(x,route_pin="2"*64),
                    dict(x,producer_log_sha256=""),dict(x,previous=dict(x["previous"],run=3)),
                    dict(x,timing=dict(x["timing"],replay_and_verify_s=float("nan")))):
            with self.assertRaises(ValueError):
                b.estimate(bad,x["previous"])

    def test_job_start_is_bound_to_this_role_run_sha_and_attempt(self):
        j = dict(name="produce",run_id=9,run_attempt=1,head_sha="a"*40,labels=["ubuntu-24.04"],
                 started_at="2026-01-01T00:00:00Z",status="in_progress")
        clock = lambda jobs:b.job_start(jobs,9,"a"*40,"produce")
        self.assertEqual(clock([j]),1767225600)
        for row in ([],[j,j],[dict(j,name="replay")],[dict(j,run_attempt=2)],[dict(j,labels=["self-hosted"])]):
            with self.assertRaises(ValueError):
                clock(row)

    def test_preflight_and_separate_clocks(self):
        p = proposal()
        x = observation()
        route = b.estimate(x,p["request"]["previous"],dict(bytes=x["unpacked_public_bytes"],pack_s=18,restore_s=12))
        proj = p["projection"]
        h = dict(p["host"],sampled_at=301)
        adm = b.producer(h,proj,route,1)
        self.assertEqual(adm["job_seconds_left"],359*60-300)
        self.assertEqual(adm["stop_at"],1+359*60-sum(route["producer"].values()))
        self.assertFalse(adm["route_deficits"])
        check = lambda **kw:b.verifier(dict(h,**kw),route,1,proj["staging_replay_bytes"],proj["peak_pss_kib"])
        self.assertFalse(check()["hold"])
        for bad in (dict(sampled_at=21540),dict(free_bytes=1000),dict(available_kib=1),dict(busy_fraction=.81)):
            self.assertTrue(check(**bad)["hold"])
        for k in ("verifier_job_s","verifier_download_space"):
            blocked = b.producer(h,proj,dict(route,**{k:10**14}),1)
            self.assertTrue(b.exact.assess(proj,dict(h,**blocked),20000)["hold"])

    def test_slot_registration_and_payload_recompute(self):
        v = b.layout(500000000,250,300000000)
        src = stage.WORKFLOW.read_text()
        result = stage.workflow(src,v["slots"])
        self.assertEqual(result,stage.workflow(result,v["slots"]))
        self.assertEqual(result.count("archive: false"),v["slots"])
        self.assertNotIn("335*60",result)
        self.assertGreater(b.layout(500000000,512,300000000)["slots"],v["slots"])
        with self.assertRaises(ValueError):
            b.layout(10**15,250,300000000)

    def test_full_pack_digest_restore_and_missing_object(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            public = root/"public"
            public.mkdir()
            (public/"report.json").write_bytes(bytes(range(256))*2000)
            pin = stage.ladder_index.index(public,None)
            cfg = b.layout(512000,250,65536)
            data = stage.package(public,root/"parts",root/"bundles",pin,cfg)
            self.assertLess(len(data["plan"]["groups"]),data["plan"]["data_parts"])
            stage.restore(root/"bundles",root/"copy",root/"new",data,pin)
            self.assertEqual(stage.ladder_index.index(root/"new",pin),pin)
            next((root/"bundles").iterdir()).unlink()
            with self.assertRaises(ValueError):
                stage.restore(root/"bundles",root/"loss",root/"bad",data,pin)

    def test_read_only_calibration_on_predecessor(self):
        with TemporaryDirectory() as temp:
            public = Path(temp)/"public"
            public.mkdir()
            (public/"schedule.json").write_bytes(b"x"*1000)
            x = observation()
            x["previous"]["inventory_pin"] = stage.ladder_index.index(public,None)
            x["unpacked_public_bytes"] = sum(f.stat().st_size for f in public.iterdir())
            with patch.object(stage.ladder,"measure",return_value=proposal()["host"]):
                sample = stage.sample_route(public,x)
            self.assertEqual(sample["bytes"],x["unpacked_public_bytes"])
            self.assertEqual(list(public.parent.iterdir()),[public])
            self.assertGreater(sample["pack_s"],0)

    def test_measured_clean_transfer_and_cpu_shortfalls(self):
        x = observation()
        route = b.estimate(x,x["previous"])
        h = proposal()["host"]
        job = lambda **kw:b.verifier(h,route,1,12<<30,1000000,**kw)
        self.assertTrue(job(actual=10**15)["hold"])
        self.assertTrue(job(reference_cores=10**6)["hold"])
        self.assertEqual(job(actual=10**12,restored=True)["space"],(12<<30)-route["verifier_download_space"])
        self.assertFalse(job(actual=1<<30)["hold"])

    def test_next_grouped_history(self):
        import grouped_history
        x = observation()
        x["previous"].update(n=256,run=1234,source="a"*40,tree="c"*40)
        x["objects"] = [dict(id=2,bytes=150000000,sha256="2"*64),dict(id=3,bytes=150000000,sha256="3"*64)]
        x["route_pin"]="3"*64
        x["timing"].update(upload_action_s=12,download_action_s=16)
        del x["timing"]["zip_and_upload_action_s"],x["timing"]["download_and_unpack_action_s"]
        self.assertGreater(b.estimate(x,x["previous"])["geometry"]["slots"],2)
        with self.assertRaises(ValueError):
            grouped_history.check(history(),Path("."),x["previous"],"research/docket-184-exact-256-a1")
        x["objects"].pop()
        with self.assertRaises(ValueError):
            b.estimate(x,x["previous"])

    def test_grouped_intervals_and_receipt(self):
        import grouped_history
        def events(*seq):
            return [(t,s) for t,s in enumerate(seq)]
        p = events("Current runner version:",'##[group]Run set','bash scripts/scale_test/installed.sh "stage-$N"',
                   "##[group]Run set",'index="$(python -IB scripts/scale_test/ladder_index.py',
                   "route_event=pack-begin ns=100","route_event=pack-end ns=102","Artifact stage-256-1","finished")
        v = events("Current runner version:","route_event=reader-end ns=100","route_event=restore-begin ns=101",
                   'route_restore={"unpack_and_verify_ns": 500000000}',"route_event=restore-end ns=104",
                   "##[group]Run actions/upload-artifact@pinned","done")
        t = grouped_history.durations(p,v,dict(packaging_ns=1000000000),[dict(bytes=1024)],1)
        self.assertEqual([t[k] for k in ("archive_bytes","separate_zip_s","separate_unpack_s")],[1024,1,.5])
