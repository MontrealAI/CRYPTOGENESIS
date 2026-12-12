"""Registration, evidence and decision tests. No validator or scored worker starts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import serial as driver
import paired as p


def artificial():
    rows,totals=[],[]
    for layout in p.LAYOUTS:
        for seed in "JKL":
            totals.append(dict(layout=layout,seed=seed,setup=10,cold_cpu=2))
            for cell,(mix,rate) in enumerate(p.CELLS):
                size=200 if mix==50 else 400
                cpu=50 if layout=="2x96" else 40
                rows.append(dict(layout=layout,seed=seed,cell=cell,cross_pct=mix,offer_s=rate,
                          offered=size,ontime=size,late=0,rate=rate,span_s=size/rate,
                          pass_window=True,count_over_750=0,block100=750,cross99=2000,
                          steady=cpu,cut_lag_ms=0,charged=cpu+1))
    return rows,totals


class Design(unittest.TestCase):
    def test_order(self):
        plan=driver.registration(8)
        self.assertEqual(json.loads(json.dumps(plan)),plan)
        self.assertEqual(len(set(plan["plans"])),9)
        self.assertEqual([r[1] for r in plan["order"]],[2,3,4,3,4,2,4,2,3])
        self.assertEqual(plan["live_credit"],0)

    def test_roster(self):
        with driver.configure(3):
            for n,m in driver.s.CASES:
                spec=driver.b.Screen(n,m,160)
                self.assertEqual(tuple(y for i in range(n) for y in spec.roles(i)),driver.NAMES)
                self.assertEqual(spec.count,1578)
        self.assertEqual(len(set(driver.NAMES)),192)

    def test_matching(self):
        with driver.configure(1):
            for r in range(3):
                for i,(mix,rate) in enumerate(p.CELLS):
                    for warm in (True,False):
                        plans=[]
                        for n in range(2,5):
                            trace,span=driver.s.trace(n,r,i,warm)
                            self.assertEqual(len(trace),12 if warm else 200 if mix==50 else 400)
                            self.assertEqual(sum(k=="cross" for k,_,_ in trace)*100,mix*len(trace))
                            self.assertAlmostEqual(len(trace)*driver.S/span,rate)
                            plans.append((span,[(k,d) for k,_,d in trace]))
                        self.assertTrue(plans[0]==plans[1]==plans[2])

    def test_changed_harness(self):
        with patch.dict(driver.HARNESS,{"sustained_192.py":"0"*64}):
            with self.assertRaisesRegex(ValueError,"upstream"):
                driver.registration(2)

    def test_allocation(self):
        with TemporaryDirectory() as d:
            path=Path(d)/"record"
            approval=dict(scope="same192-JKL-1",registration=driver.b.pin({}),cpu=3,monitor=5,
                          incremental_cents=0,authorized=True,noncompeting=True,sibling_reserved=True,
                          durable_storage=True,telemetry_approved=True,pilot_priority_preserved=True,
                          start_s=10,end_s=20,max_temp_mC=70000)
            with patch.object(driver.time,"time",return_value=12):
                for drift in ({},{"noncompeting":False},{"incremental_cents":1},{"end_s":12},{"cpu":4}):
                    path.write_text(json.dumps(approval|drift))
                    if drift:
                        with self.assertRaises(ValueError):
                            driver.authorize(path,driver.b.digest(path),3,5,{})
                    else:
                        self.assertEqual(driver.authorize(path,driver.b.digest(path),3,5,{}),approval)
                        with self.assertRaisesRegex(ValueError,"digest"):
                            driver.authorize(path,"0"*64,3,5,{})

    def test_monitor(self):
        def row(sec,temp=55000,other=0,steal=0):
            return dict(ns=sec*driver.S,temp_mC=temp,ticks=[[sec*100,0,0,0,0,0,0,steal],
                        [other,0,0,sec*100-other,0,0,0,0]])
        def verify(last):
            driver.environment(dict(cpu=2,siblings=[2,5]),[row(0),last],70000)
        verify(row(5,other=5))
        for bad in [row(5,other=6),row(16),row(5,steal=1),row(5,temp=70000),row(5,temp=0)]:
            with self.assertRaises(ValueError):
                verify(bad)

    def test_same_host(self):
        m=dict(device="A",boot="B",model="C",cpu=1,siblings=[1,2],free_bytes=10)
        self.assertEqual(driver.invariant(m),driver.invariant(dict(m,free_bytes=20)))
        for key in ("device","boot","model","cpu","siblings"):
            self.assertNotEqual(driver.invariant(m),driver.invariant(m|{key:"changed"}))

    def test_archive_refusal(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            mp=root/"manifest.json"
            for status in ("complete","interrupted"):
                mp.write_text(json.dumps(dict(status=status,files={})))
                (root/"unexpected").write_text("change")
                with self.assertRaisesRegex(ValueError,"incomplete"):
                    driver.replay(root,driver.b.digest(mp),root/"results")
                (root/"unexpected").unlink()
                if status=="interrupted":
                    with self.assertRaisesRegex(ValueError,"incomplete"):
                        driver.replay(root,driver.b.digest(mp),root/"results")
            self.assertFalse((root/"results").exists())

    def test_historical_guard(self):
        # Verify the exact original 3x64 failure with its original harness and role labels.
        path=HERE.parent/"sustained192/isolated/G.zip"
        self.assertEqual(driver.b.digest(path),"a12a110eb7d28f69d96e9dfdb0bdc470a425118cc91f257faa58d3b66cce0103")
        with ZipFile(path) as z:
            packet={k[4:]:z.read(k) for k in z.namelist() if k.startswith("G-3/") and k.endswith(".json")}
        rows,_,slow,_,_=driver.audit.audit(packet,0,1)
        driver.crosscheck(packet,0,1,rows)
        self.assertGreater(rows[3]["sync_wall_s"],.71085)
        self.assertTrue(rows[3]["pass_window"])
        self.assertFalse(p.guarded(rows[3]))
        self.assertEqual([round(t["outer_ns"]/1e6,2) for t in slow],[950.56,759.46])

    def test_guard(self):
        row=artificial()[0][0]
        self.assertTrue(p.guarded(row))
        for change in (dict(block100=750.000001),dict(count_over_750=1),dict(cross99=2000.000001),
                       dict(pass_window=False),dict(late=2),dict(charged=160.000000001)):
            self.assertFalse(p.guarded(row|change))

    def test_contiguous(self):
        rows,h=artificial()
        rows[0]["count_over_750"]=1
        steps,pairs,ranges=p.compare(rows,h,"JKL",True)
        self.assertEqual(steps[3]["guarded_passes"],3)
        self.assertFalse(steps[3]["continuous"])
        self.assertEqual(ranges[0]["preference"],"ineligible")
        self.assertEqual(pairs[0]["charged_saving_pct"],"")
        self.assertTrue(steps[4]["continuous"])

    def test_decision(self):
        rows,h=artificial()
        self.assertEqual(p.compare(rows,h,"JKL",True)[2][0]["preference"],"3x64")
        rows[0].update(steady=30,charged=31)
        self.assertEqual(p.compare(rows,h,"JKL",True)[2][0]["preference"],"inconclusive")
        a=dict(n=400,low=100,charged=100)
        b=dict(n=400,steady=95,charged=95)
        self.assertTrue(p.material(a,b))
        for change in (dict(n=399),dict(steady=95.00001),dict(charged=95.00001)):
            self.assertFalse(p.material(a,b|change))
        self.assertFalse(p.material(a|dict(low=99),b))

    def test_missing_duplicate_or_wrong_population(self):
        rows,h=artificial()
        for group in (rows[1:],rows[1:]+rows[1:2],rows[:-1]+[rows[-1]|dict(offered=401)]):
            with self.assertRaises(ValueError):
                p.compare(group,h,"JKL",True)
        with self.assertRaises(ValueError):
            p.compare(rows,h,"GHI",True)

    def test_setup(self):
        a=p.terms(dict(ontime=200,steady=99,charged=100,cut_lag_ms=100,span_s=100),
                  dict(setup=360,cold_cpu=72))
        self.assertEqual(a["rate"],2)
        self.assertAlmostEqual(a["low"],.4945)
        self.assertAlmostEqual(p.cost(a,1),.55)
        self.assertAlmostEqual(p.cost(a,1,True),.56)


if __name__=="__main__":
    unittest.main()
