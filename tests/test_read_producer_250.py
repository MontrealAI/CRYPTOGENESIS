"""No hosted or physical dispatch. Synthetic metadata and real group round trips."""
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import read_producer_250 as read

reg=read.reg


def snapshot():
    common=dict(head_branch=read.exact.RECOVERY_REF,head_sha=reg.SOURCE,run_attempt=1)
    run=dict(**common,id=reg.RUN,event="push",head_commit=dict(tree_id=reg.TREE),
             workflow_id=read.lc.WORKFLOW,repository=dict(id=read.REPO,private=False))
    step=dict(number=15,name=read.lc.CAMPAIGN,started_at="fixture",conclusion="failure")
    job=dict(**common,id=reg.PRODUCER,run_id=reg.RUN,name="produce",labels=["ubuntu-24.04"],
             status="completed",conclusion="failure",steps=[step])
    return dict(run=run,jobs=[job],artifacts=[])


class Readback(TestCase):
    def test_terminal_producer(self):
        s=snapshot()
        self.assertEqual(read.source(s)["first_unsuccessful_step"],read.lc.CAMPAIGN)
        for change in (dict(status="in_progress"),dict(id=0),dict(head_branch="main"),
                       dict(run_id=49015875901),dict(head_sha="0"*40),dict(run_attempt=2)):
            t=deepcopy(s)
            t["jobs"][0].update(change)
            self.assertRaises(ValueError,read.source,t)
        s["jobs"][0]["steps"][0]["conclusion"]="skipped"
        self.assertRaises(ValueError,read.source,s)

    def test_no_inference_from_missing_seal(self):
        r=dict(certificate=None,timeout_observation=None,complete_report=None)
        self.assertIn("no verified",read.classify(r))
        r.update(timeout_observation=dict(certificate=None))
        self.assertIn("no verified",read.classify(r))
        r["timeout_observation"]["certificate"]={"tip":"verified"}
        self.assertIn("outside",read.classify(r))
        r.update(certificate={"tip":"verified"})
        self.assertIn("without full",read.classify(r))
        r.update(complete_report=dict(ready_at_height=250))
        self.assertIn("with full",read.classify(r))


class Catalog(TestCase):
    def setUp(self):
        guard=ExitStack()
        self.addCleanup(guard.close)
        self.root=p=Path(guard.enter_context(TemporaryDirectory()))
        self.s=snapshot()
        def add(file,name,i):
            raw=file.read_bytes()
            w=dict(id=reg.RUN,head_sha=reg.SOURCE,head_branch=read.exact.RECOVERY_REF,
                   repository_id=read.REPO,head_repository_id=read.REPO)
            self.s["artifacts"].append(dict(name=name,id=i,digest="sha256:"+sha256(raw).hexdigest(),
                                         size_in_bytes=len(raw),workflow_run=w,expired=False))
        def store(file,obj,member):
            raw=json.dumps(obj,sort_keys=True).encode()
            with ZipFile(p/file,"x") as z:
                z.writestr(member,raw)
            return sha256(raw).hexdigest()
        public=p/"source"
        native=public/"stage-250/native/proof-subsets"
        native.mkdir(parents=True)
        (public/"data.bin").write_bytes(bytes(range(256))*600)
        (native/"manifest.json").write_text(json.dumps(dict(bytes=33,objects=[["test",33]],complete=False)))
        sub=read.ladder_index.digest(native/"manifest.json")
        index=read.ladder_index.index(public,None)
        cfg=read.route_budget.layout(154000,250,65536)
        fake=dict(host=dict(run=reg.RUN,attempt=1,route=dict(geometry=cfg)))
        host=store("host.zip",fake,"host.json")
        add(p/"host.zip","host-250-"+host,read.HOST_ARTIFACT)
        guard.enter_context(patch.object(reg,"HOST",host))
        guard.enter_context(patch.object(read,"HOST_ZIP",read.ladder_index.digest(p/"host.zip")))
        guard.enter_context(patch.object(read.exact,"validate",return_value=None))
        meta=read.route_stage.package(public,p/"parts",p/"groups",index,cfg)
        route=store("stage.zip",meta,"route.json")
        add(p/"stage.zip",f"stage-250-{reg.RUN}",2)
        for i,item in enumerate(meta["plan"]["groups"]):
            add(p/"groups"/item["name"],item["name"],i+3)
        self.log=p/"producer.log"
        self.log.write_text(f"Pre-worker TEST draw SHA-256 {reg.DRAW} scheduled=250 duties=1578\n"
                            f"index={index}\nsubsets={sub}\nroute_pin={route}\n")

    def test_catalog_is_never_a_pass(self):
        r=read.verify(self.s,self.root)
        self.assertGreater(len(r["objects"]),1)
        self.assertEqual(r["transfer_fit"]["phase"],"fetch")
        self.assertFalse(r["qualification_credit"])
        self.assertEqual(r["decision"],"HOLD")
        self.assertNotIn("h494",r)

    def test_changed_group_or_origin(self):
        for change in (dict(expired=True),dict(size_in_bytes=1),dict(digest="sha256:"+"0"*64)):
            s=deepcopy(self.s)
            s["artifacts"][-1].update(change)
            self.assertRaises(ValueError,read.catalog,s,self.root)
        self.s["artifacts"][-1]["workflow_run"]["id"]=1
        self.assertRaises(ValueError,read.catalog,self.s,self.root)

    def test_duplicate_draw(self):
        self.log.write_text(self.log.read_text()*2)
        self.assertRaises(ValueError,read.catalog,self.s,self.root)

    def test_missing_subset_cannot_earn_credit(self):
        log=self.log.read_text()
        self.log.write_text("".join(line for line in log.splitlines(True) if not line.startswith("subsets=")))
        observation=dict(certificate=None,timeout_observation=None,complete_report=None)
        with patch.object(read.rotation_readback,"first_rotation",return_value=observation), \
             patch.object(read.subset_replay,"restore") as restore:
            r=read.verify(self.s,self.root,replay=True)
        self.assertFalse(restore.called or r["qualification_credit"])
        self.assertIsNone(r["subsets"])
        self.assertEqual(r["decision"],"HOLD")

    def test_halt_before_restore_if_too_small(self):
        with patch.object(read.route_meter,"free",return_value=32):
            r=read.verify(self.s,self.root,replay=True)
            self.assertGreater(r["transfer_fit"]["missing_bytes"],0)
            self.assertNotIn("restore",r)

    def test_real_group_corruption(self):
        part=next((self.root/"groups").iterdir())
        part.write_bytes(part.read_bytes()[:-1])
        self.assertRaises(ValueError,read.verify,self.s,self.root,replay=True)

    def test_real_group_rebuild_and_partial_routing(self):
        # The native verification mocks here are routing spies only. Installed
        # signature checks have independent fixtures in the main test suite.
        observation=dict(certificate=None,timeout_observation=None,complete_report=None)
        with patch.object(read.rotation_readback,"first_rotation",return_value=observation), \
             patch.object(read.subset_replay,"restore") as restore, \
             patch.object(read.subset_replay,"verify_pool",return_value=dict(complete=False)) as verify:
            r=read.verify(self.s,self.root,replay=True)
        self.assertTrue(restore.call_args.kwargs["partial"] and verify.call_args.kwargs["partial"])
        self.assertEqual(r["subset_space"]["logical_bytes"],33)
        self.assertGreaterEqual(r["subset_space"]["rounded_bytes"],33)
        self.assertIn("no verified",r["h494"])
        self.assertFalse(r["qualification_credit"])
