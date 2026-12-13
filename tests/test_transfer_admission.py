"""Local storage checks only. No stage credit or worker launches."""
import io
import json
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tests.test_exact_ladder import exact, proposal
from tests.test_route_gate import observation
import route_budget as budget
import route_stage as route


class Admission(TestCase):
    def test_committed_reserve_and_drift(self):
        for n in (256,512,1024,2048):
            plan = proposal(n)
            old = plan["host"]
            old.update(affinity=list(range(8)),stop_at=10**7)
            h = dict(old,sampled_at=old["sampled_at"]+5,
                     free_bytes=plan["projection"]["workspace_before_os_bytes"]+plan["storage"]["os_floor"],
                     available_kib=plan["projection"]["peak_pss_kib"]+plan["os_reserve_kib"])
            original = deepcopy(plan)
            self.assertFalse(exact.before_workers(plan,h)["hold"])
            for key, value, shortage in (
                ("free_bytes", h["free_bytes"]-1, "additional_workspace_bytes"),
                ("available_kib", h["available_kib"]-1, "additional_pss_kib"),
                ("free_inodes", 3*n*plan["stage"]["terminal"]+100*n-1, "additional_inodes"),
                ("fd_soft", n+99, "additional_descriptors"),
                ("spare_tasks", 4*n+49, "additional_tasks"),
                ("sampled_at",old["stop_at"]-plan["projected_seconds"]+1,"additional_campaign_seconds"),
            ):
                result = exact.before_workers(plan,dict(h,**{key:value}))
                self.assertTrue(result["hold"])
                self.assertEqual(result["deficits"][shortage],1)
            for key in ("run","attempt","affinity","effective_cores","sampled_at"):
                with self.assertRaises(ValueError):
                    exact.before_workers(plan,dict(h,**{key:0}))
            self.assertTrue(exact.before_workers(plan, dict(h,busy_fraction=.99))["hold"])
            self.assertEqual(plan,original)

    def test_restore_accounts_for_download_once(self):
        for phase,need in (("fetch",2900),("restore",1900),("package",1980),("calibrate",3860)):
            def fit(free):
                return budget.transfer_fit(dict(free_bytes=free),phase,wire=1000,raw=900,parts=980)
            self.assertEqual(sum(fit(123)["copies"].values()),need)
            free = (need*120+90)//91
            self.assertEqual(fit(free)["missing_bytes"],0)
            self.assertEqual(fit(free-1)["missing_bytes"],1)

    def test_real_stream_and_catalog(self):
        with TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            temp=Path(d)
            origin=temp/"prior"
            origin.mkdir()
            (origin/"report.json").write_bytes(bytes(range(256))*5000)
            pin=route.ladder_index.index(origin,None)
            size=sum(f.stat().st_size for f in origin.iterdir())
            cfg=budget.layout(size,256,65536)
            predicted=budget.current_stream(size,cfg)
            meta=route.package(origin,temp/"parts",temp/"groups",pin,cfg)
            wire=sum(g["bytes"] for g in meta["plan"]["groups"])
            self.assertLessEqual(wire,predicted["wire"])
            self.assertLessEqual(sum(p.stat().st_size for p in (temp/"parts").iterdir()),predicted["parts"])
            path=temp/"prior-index/route.json"
            path.parent.mkdir()
            path.write_bytes(route.stream.encoded(meta))
            prev=dict(inventory_pin=pin)
            rec=dict(previous=prev,route_pin=route.ladder_index.digest(path),
                     objects=meta["plan"]["groups"],unpacked_public_bytes=size,timing=dict(archive_bytes=wire))
            with patch.dict(route.os.environ,RUNNER_TEMP=d):
                for phase in ("fetch","restore"):
                    self.assertEqual(route.prior_receipt(temp,rec,prev,phase),meta)
                for field,value in dict(unpacked_public_bytes=size+1,objects=[],timing=dict(archive_bytes=wire+1),
                                        route_pin="0"*64).items():
                    with self.assertRaises(ValueError):
                        route.prior_receipt(temp,dict(rec,**{field:value}),prev,"fetch")
                with patch.object(route.os,"statvfs",return_value=type("FS",(),dict(f_bavail=2,f_frsize=4096))):
                    with self.assertRaisesRegex(ValueError,"more bytes"):
                        route.prior_receipt(temp,rec,prev,"restore")
            route.restore(temp/"groups",temp/"restored-parts",temp/"copy",meta,pin)
            self.assertEqual(route.ladder_index.index(temp/"copy",pin),pin)

    def test_calibration_is_charged_for_its_actual_input(self):
        with TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            origin=Path(d)/"public"
            origin.mkdir()
            (origin/"report.json").write_bytes(b"x"*1_000_000)
            record=observation()
            prev=record["previous"]
            prev.update(n=256,run=1234,inventory_pin=route.ladder_index.index(origin,None))
            record.update(route_pin="2"*64,unpacked_public_bytes=sum(p.stat().st_size for p in origin.iterdir()))
            cfg=budget.validate(record,prev)
            available=6_000_000
            self.assertLess(available,2*cfg["archive_bytes"]+2*record["unpacked_public_bytes"])
            with patch.object(route.ladder,"measure",return_value=dict(free_bytes=available,busy_fraction=0.01)):
                self.assertEqual(route.sample_route(origin,record)["bytes"],record["unpacked_public_bytes"])
            self.assertEqual(route.ladder_index.index(origin,prev["inventory_pin"]),prev["inventory_pin"])
            with patch.object(route.ladder,"measure",return_value=dict(free_bytes=1000,busy_fraction=0.01)):
                with self.assertRaisesRegex(ValueError,"more bytes"):
                    route.sample_route(origin,record)

    def test_only_grouped_successors_fetch_and_only_after_admission(self):
        source=route.WORKFLOW.read_text()
        for slots in (1,14,70):
            src=route.workflow(source,slots)
            self.assertEqual(src.count("route_stage.py before-prior"),1)
            self.assertLess(src.index("Retrieve grouped predecessor index"),src.index("route_stage.py before-prior"))
            self.assertLess(src.index("route_stage.py before-prior"),src.index("Retrieve every retained group"))

    def test_collector_keeps_process_order_and_tree(self):
        from process_tree import descendants
        def row(parent):
            return (None,["unused",str(parent)])
        for n in (250,256,512,1024,2048,4096):
            data = {11:row(10),12:row(11),13:row(11),99:row(10)}
            data.update({pid:row(12) for pid in range(100,n+100)})
            self.assertEqual(list(descendants(11,data)), [11,13,12,*range(n+99,99,-1)])
            self.assertEqual(list(descendants(1,data)), [])
        with self.assertRaises(ValueError):
            list(descendants(11,{11:row(12),12:row(11)}))

    def test_distinguish_certification_and_readiness(self):
        import rotation_readback as readback
        from types import SimpleNamespace as NS
        roles = sorted(f"seat-{i}" for i in range(250))
        prev = ["seat-0","seat-1","seat-2","seat-3"]
        new = ["seat-4","seat-5","seat-6","seat-7","seat-8"]
        motion = dict(incoming=new,outgoing=prev,height=494,epoch=1,tip="test")
        parent = NS(quorum=3,tip="parent",_state={"validators":prev})
        child = NS(height=494,tip="test",_state={"validators":new,
                    readback.committee.FIELD:dict(selection_epoch=1)})
        seal = dict(native_block=dict(certificate=prev[:3]),
                    prevotes=dict(signatures=prev[:3]),precommits=dict(signatures=prev[:3]))
        self.assertEqual(readback.signed(parent,child,seal,motion)["application"],prev[:3])
        for field in ("prevotes","precommits"):
            for voters in (prev[:2],prev[:2]+prev[:1],prev[:2]+new[:1]):
                with self.assertRaises(ValueError):
                    readback.signed(parent,child,dict(seal,**{field:dict(signatures=voters)}),motion)
        with self.assertRaises(ValueError):
            readback.signed(parent,child,seal,dict(motion,tip="wrong"))
        original = {r:i+1 for i,r in enumerate(roles)}
        row = dict(height=494,tip="test",submission_to_retention_ms=12,
                   runtimes={r:dict(pid=pid,height=494,tip="test",active=r in new) for r,pid in original.items()})
        self.assertEqual(readback.observed(row,motion,roles,original)["ready_at_height"],250)
        for patch in (dict(pid=300),dict(active=False),dict(height=493),dict(tip="old")):
            wrong=deepcopy(row)
            wrong["runtimes"]["seat-5"].update(patch)
            with self.assertRaises(ValueError):
                readback.observed(wrong,motion,roles,original)
        del row["runtimes"]["seat-5"]
        with self.assertRaises(ValueError):
            readback.observed(row,motion,roles,original)
