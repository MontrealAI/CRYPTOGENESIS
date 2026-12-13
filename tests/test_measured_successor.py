"""Offline only. No job, validator or deployment authority."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from tests.test_exact_ladder import proposal, exact, receipt_bridge
from tests.test_host_ladder import envelope
import exact_history
import reader_recovery as recovery
import route_stage
import successor_capacity as sc


class Measured(TestCase):
    def test_count_collision_does_not_choose_codec(self):
        base=exact.recovery_basis()["previous"]
        p=proposal()
        h=dict(p["host"],run=8)
        req=dict(target=250,policy=exact.POLICY,previous=base)
        proj=dict(sc.recovery_projection(),prior=base)
        plan=exact.budget(req,proj,h,"a"*40,"b"*40)
        with TemporaryDirectory() as d:
            stage=Path(d)
            for current,mode in ((plan,"250"),(envelope(),None),(p,"256")):
                size=current["stage"]["operators"]
                data=json.dumps(current).encode()
                (stage/"stage-plan.json").write_bytes(data)
                args=stage,size,sha256(data).hexdigest(),current["source"],current["tree"]
                self.assertEqual(receipt_bridge.reader_mode(*args),mode)
                with self.assertRaises(ValueError):
                    receipt_bridge.reader_mode(stage,size,"0"*64,*args[3:])
                with self.assertRaises(ValueError):
                    receipt_bridge.reader_mode(stage,size,args[2],"f"*40,args[4])
        self.assertIsNone(receipt_bridge.reader_mode(None,None,None,None,None))

    def test_same_semantics_different_bytes(self):
        data=BytesIO()
        meta=dict(terminal=dict(height=819))
        rows=[dict(height=i) for i in range(1,820)]
        writer=exact_history.HistoryWriter(data,meta)
        for r in rows:
            writer.append(r)
        writer.finish()
        old=exact_history.encode(dict(meta,transitions=rows))+b"\n"
        self.assertEqual(json.loads(old),json.loads(data.getvalue()))
        self.assertNotEqual(sha256(old).digest(),sha256(data.getvalue()).digest())

    def test_free_drift_and_exact_shortfalls(self):
        p=proposal()
        for n in (256,512,1024,2048):
            p=proposal(n)
            free=p["projection"]["workspace_before_os_bytes"]+p["storage"]["os_floor"]
            ram=p["projection"]["peak_pss_kib"]+p["os_reserve_kib"]
            for delta in (-1,0,1,1000000):
                r=exact.remaining(p,free+delta,ram+delta)
                self.assertEqual((r["missing_bytes"],r["missing_kib"]),(max(0,-delta),)*2)
            self.assertFalse(exact.remaining(p,p["host"]["free_bytes"]-4096,ram)["missing_bytes"])

    def test_reader_render_cannot_launch(self):
        pins=dict(index="a"*64,subsets="b"*64,route_pin="c"*64)
        src=route_stage.WORKFLOW.read_text()
        if recovery.REF in src:
            self.assertIn("false && github.event.created",src)
            self.assertNotIn("needs.produce.outputs",src)
            return
        out=recovery.render(src,pins)
        self.assertIn("false && github.event.created",out)
        self.assertIn("needs.produce.result == 'skipped'",out)
        self.assertIn(recovery.DRAW,out)
        self.assertIn(recovery.SOURCE,out)
        self.assertIn(recovery.TREE,out)
        self.assertEqual(out.count("run-id: '49030351092'"),3)
        self.assertEqual(route_stage.workflow(out,src.count("archive: false")),out)
        with self.assertRaises(ValueError):
            recovery.render(src,dict(pins,index="bad"))
        with self.assertRaises(ValueError):
            recovery.origin({"run":dict(id=1),"jobs":[]},None)
