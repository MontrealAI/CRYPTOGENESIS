"""Synthetic refusal and orchestration tests. No signing, network, dispatch or stage credit."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import legacy_cutover as lc
from tests.test_host_ladder import envelope, ladder, structure


def pack(obj):
    return json.dumps(obj, sort_keys=True).encode()


def pin(data):
    return sha256(data).hexdigest()


def history():
    def job(idx, name, steps, conclusion="success"):
        return dict(id=lc.PRODUCER+idx, run_id=lc.RUN, name=name, status="completed", conclusion=conclusion,
                    steps=[dict(number=i, name=s, status="completed", conclusion="success")
                           for i,s in enumerate(steps,5)])
    run = dict(id=lc.RUN, workflow_id=lc.WORKFLOW, run_number=1, name="Docket 184 measured single-host TEST ladder",
               status="completed", conclusion="failure")
    jobs = [job(0,"run250",lc.PRODUCE), job(1,"replay250",lc.REPLAY),
            job(2,"run500",lc.PRODUCE,"failure"), job(3,"replay500",[],"skipped"),
            job(4,"run1000",[],"skipped"), job(5,"replay1000",[],"skipped")]
    jobs[2]["steps"][1]["conclusion"] = "failure"
    jobs[2]["steps"][3]["conclusion"] = "skipped"
    artifacts = [dict(id=lc.HOST+i, name=name, size_in_bytes=1203, expired=False,
                      digest="sha256:"+lc.HOST_ZIP, workflow_run=dict(id=lc.RUN, head_sha=lc.SOURCE,
                      head_branch=lc.BRANCH, repository_id=1478386594, head_repository_id=1478386594))
                 for i,name in enumerate([lc.HOST_NAME,lc.STAGE,lc.VERIFIED])]
    return dict(run=run, jobs=jobs, artifacts=artifacts)


class Boundary(TestCase):
    def test_live_job_and_host_only_never_clear(self):
        s = history()
        s["jobs"] = s["jobs"][:1]
        s["artifacts"] = s["artifacts"][:1]
        s["run"].update(status="in_progress", conclusion=None)
        s["jobs"][0].update(status="in_progress", conclusion=None)
        s["jobs"][0]["steps"][3].update(status="in_progress", conclusion=None)
        result = lc.status(s)
        self.assertFalse(result["boundary_clear"])
        self.assertEqual(result["campaigns"]["250"], "campaign command running")
        self.assertEqual(result["campaigns"]["500"], "not observed")
        with self.assertRaises(ValueError):
            lc.ended(s)

    def test_legacy_preflight_failure_preserves_clean_250(self):
        s = history()
        self.assertEqual(lc.ended(s)[lc.STAGE]["name"],lc.STAGE)
        self.assertEqual(lc.status(s)["campaigns"]["500"], "host preflight failed, campaign skipped")
        self.assertEqual(lc.status(s)["campaigns"]["1000"],"skipped")
        self.assertFalse(lc.status(s)["boundary_clear"])
        s["jobs"][2]["steps"][3]["conclusion"] = "failure"
        self.assertEqual(lc.status(s)["campaigns"]["500"],"campaign command failure")

    def test_wrong_controller_incomplete_jobs_or_wrong_receipts(self):
        for edit in (
            lambda s:s["run"].update(run_attempt=2), lambda s:s["run"].update(head_sha="f"*40),
            lambda s:s["run"].update(workflow_id=3), lambda s:s["run"].update(status="in_progress"),
            lambda s:s["jobs"][0].update(id=0), lambda s:s["jobs"][1].update(run_id=3),
            lambda s:s["jobs"][1].update(conclusion="failure"), lambda s:s["jobs"][1]["steps"].pop(),
            lambda s:s["jobs"][1]["steps"][2].update(conclusion="skipped"),
            lambda s:s["jobs"][2].update(status="in_progress"), lambda s:s["jobs"].pop(),
            lambda s:s["artifacts"][0].update(size_in_bytes=1202),
            lambda s:s["artifacts"][2]["workflow_run"].update(head_branch="other"),
            lambda s:s["artifacts"][1].update(expired=True),
            lambda s:s["artifacts"].append(deepcopy(s["artifacts"][0])),
            lambda s:s["artifacts"].pop(), lambda s:s["jobs"].append(deepcopy(s["jobs"][1]))):
            s = history()
            edit(s)
            with self.assertRaises((ValueError,KeyError)):
                lc.ended(s)

    def test_reject_ambiguous_pins(self):
        a = "2026-12-12T00:00:00Z index=" + "a"*64 + "\nsubsets="+"b"*64+"\n"
        b = "2026-12-12T01:00:00Z "+"c"*64+"  verified.json\r\n"
        self.assertEqual(lc.log_pins(a,b),("a"*64,"b"*64,"c"*64))
        for left,right in [(a+"index="+"f"*64,b),(a,""),("",b),(a,b.replace("verified","another"))]:
            with self.assertRaises(ValueError):
                lc.log_pins(left,right)

    def test_changed_archive_even_with_valid_outer_zip(self):
        with TemporaryDirectory() as d:
            p = Path(d)/"synthetic.zip"
            original = pack({"row":[4,pin(b"abcd")]})
            for row,extra in [(b"abce",False),(b"abc",False),(b"abcd",True)]:
                with ZipFile(p,"w") as z:
                    z.writestr("row",row)
                    z.writestr("inventory.json",original)
                    if extra:
                        z.writestr("extra",b"")
                with ZipFile(p) as z, self.assertRaises(ValueError):
                    lc.inventory(z,pin(original))

    def test_archive_join_and_no_credit_for_new_target(self):
        # Pure synthetic package and host pins, never reusable for a live readback.
        installed = [[str(i),"x"] for i in range(922)]
        wheel = b"synthetic wheel"
        host = envelope()["host"] | {"run":lc.RUN}
        self.enterContext(patch.object(lc.predecessor.ladder,"WHEEL",pin(wheel)))
        self.enterContext(patch.object(lc.predecessor.ladder,"INVENTORY",pin(json.dumps(installed,separators=(",",":")).encode())))
        plan = lc.predecessor.ladder.budget(250,host,lc.SOURCE,lc.TREE)
        receipt = structure(plan)
        audit = receipt["duty_audit"]
        profile = dict(return_code=0,safety_stop=None,workspace_disk_floor_hit=False,
                       peak_sampled_process_pss_kib=8500000,peak_sampled_workspace_growth_bytes=5000000000,
                       child_cpu_seconds=5000,elapsed_s=5000/7,campaign_stdout_sha256=pin(b"report"))
        receipt["metrics"]["mean_cpu_cores"] = profile["child_cpu_seconds"]/profile["elapsed_s"]
        receipt["metrics"].update(shared_pool_bytes=100,bytes_per_checkpoint=100/819,bytes_per_duty_rotation=1)
        receipt["campaign_export"].update(source=lc.SOURCE,tree=lc.TREE,report_sha256=pin(b"report"))
        data = pack(receipt)
        v = dict(binding=receipt["campaign_export"],diagnostic=False,qualifying_trials=1,
                 source=lc.SOURCE,tree=lc.TREE,receipt_sha256=pin(data),host_sha256=lc.PLAN,
                 refused_mutations=70,operators=250,simultaneous=250,performers=250,epochs=160,
                 replayed=819,included_identities=250,duties=audit["counts"],
                 fingerprint=ladder.cap.fingerprint(receipt),metrics=receipt["metrics"],
                 subsets=dict(complete=True,logical_bytes=100,checkpoint=audit["checkpoint"],
                              manifest_sha256=pin(b"manifest")))
        files = {"host.json":pack(plan),"stage-250/stage-plan.json":pack(plan),
                 "source-tree.txt":(lc.SOURCE+" "+lc.TREE).encode(),"pkg.whl":wheel,
                 "installed-files.json":pack(installed),"provider.sha256":plan["provider"].encode(),
                 "stage-250/campaign-stdout.json":b"report","stage-250/native/report.json":b"report",
                 "stage-250/native/verified-local-stage.json":data,
                 "stage-250/profile-summary.json":pack(profile),
                 "stage-250/native/proof-subsets/manifest.json":b"manifest",
                 "stage-250/native/proof-subsets/000000.bin":b"x"*100}
        files["inventory.json"] = pack({k:[len(v),pin(v)] for k,v in files.items()})
        index = pin(files["inventory.json"])
        with TemporaryDirectory() as folder:
            root = Path(folder)
            s = history()
            v["host_sha256"] = pin(pack(plan))
            for artifact,name,rows in zip(s["artifacts"],["host","stage","verified"],
                    [{"host.json":pack(plan)},files,{"verified.json":pack(v)}],strict=True):
                p = root/(name+".zip")
                with ZipFile(p,"w") as z:
                    for key,raw in rows.items():
                        z.writestr(key,raw)
                artifact.update(size_in_bytes=p.stat().st_size,digest="sha256:"+pin(p.read_bytes()))
            (root/"producer.log").write_text("index="+index+"\nsubsets="+pin(b"manifest"))
            (root/"replay.log").write_text(pin(pack(v))+"  verified.json\n")
            with patch.object(lc,"PLAN",pin(pack(plan))), \
                    patch.object(lc,"HOST_BYTES",s["artifacts"][0]["size_in_bytes"]), \
                    patch.object(lc,"HOST_ZIP",pin((root/"host.zip").read_bytes())):
                result = lc.boundary(s,root)
                self.assertTrue(result["boundary_clear"])
                self.assertEqual(result["prior"]["performers"],250)
                self.assertEqual(result["next_candidate"],256)
                self.assertFalse(result["launch_authorized"])
                (root/"verified.zip").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError,"artifact size changed"):
                    lc.boundary(s,root)
