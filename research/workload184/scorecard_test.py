"""Synthetic arithmetic controls only. These inputs are not operator records."""
import unittest
from collections import Counter
from research.workload184 import economics, scorecard as s


def example(n, w, level="base", i=1):
    events=[]
    for intent in s.offers(n,w,level,i):
        t=intent["due_ns"]
        steps=["fund","submit","review","accept","payout"]
        events.append(dict(**intent,submitted_ns=t+1,final_ns=t+5000,verified=True,closures=1,escrow=0,
                      principal=intent["amount"],recipient_verified=True,bound_remote_closure=True,
                      proof_ready_ns=t+1000,partition_ns=0,job_steps=steps,work_verified=True,
                      offchain_ns=20,block_ns=[500]*((1 if w=="pay" else 5)+2*(intent["route"]=="cross"))))
    return dict(gates=dict.fromkeys(s.REQUIRED,True),pools=n,members=192//n,active=192,work=w,level=level,
        repeat=i,events=events,operators=list(range(n)),witness=-1,resources=dict.fromkeys(s.RESOURCES,1),
        cost_CAD={k:dict(basis="estimated",value=n,low=n,high=n,source="synthetic",incremental=0) for k in s.COSTS})


class Score(unittest.TestCase):
    def test_matched_routes(self):
        for w in s.LEVELS:
            for l in s.LEVELS[w]:
                for i in (1,2,3):
                    rows=[list(s.offers(n,w,l,i)) for n in s.SHAPES]
                    for n,r in zip(s.SHAPES,rows):
                        self.assertEqual(Counter((x["src"],x["route"]) for x in r),
                            Counter({(j,k):1200//n for j in range(n) for k in ("local","cross")}))
                        for a,b in zip(rows[0],r):
                            self.assertEqual((a["id"],a["route"],a["due_ns"]),(b["id"],b["route"],b["due_ns"]))

    def test_valid_and_late(self):
        r=example(2,"job")
        a=s.eligible(r,{s.checksum(r)})
        self.assertEqual(a["by_route"]["cross"]["n"],1200)
        self.assertEqual(a["by_route"]["local_chain"]["p99_ns"],4979)
        for k,v in (("closures",2),("escrow",3),("final_ns",11*s.NS),("work_verified",False),("job_steps",["fund"])):
            self.assertRaises(ValueError,s.score,2,"job","base",1,[dict(r["events"][0],**{k:v})]+r["events"][1:])
        self.assertRaises(ValueError,s.score,2,"job","base",1,r["events"][:-1])

    def test_authority_and_recovery(self):
        r=example(3,"pay")
        self.assertRaises(ValueError,s.eligible,r,set())
        for field,value in (("operators",[1,2,2]),("witness",1),("gates",dict(r["gates"],custody=False)),
                            ("resources",dict(r["resources"],recovery_s=31))):
            new=dict(r,**{field:value})
            self.assertRaises(ValueError,s.eligible,new,{s.checksum(new)})

    def test_cost_and_level_gates(self):
        records=[example(n,"pay",l,i) for n in (2,3) for l in ("base","double") for i in (1,2,3)]
        reviewed={s.checksum(r) for r in records}
        result=s.ranking(records,reviewed)["stages"]
        self.assertEqual(result["pay-base"]["lowest_cost_pools"],2)
        self.assertIsNone(result["pay-double"]["lowest_cost_pools"])
        for r in records:
            if r["level"]=="double":
                r["qualified_base"]=sorted(s.checksum(a) for a in records if a["level"]=="base" and a["pools"]==r["pools"])
        reviewed={s.checksum(r) for r in records}
        self.assertEqual(s.ranking(records,reviewed)["stages"]["pay-double"]["lowest_cost_pools"],2)
        del records[0]["cost_CAD"]["backup"]
        self.assertRaises(ValueError,s.cost,records[0])

    def test_split_and_coverage(self):
        self.assertEqual(economics.fee_test()["no_fee_flows"]["per_active_seat_TEST"],0)
        for n in (96,64,48):
            self.assertEqual(economics.exposure(n,1)["gross_multiple"],1)
            self.assertGreater(economics.exposure(n,8)["gross_multiple"],4)
            self.assertGreater(economics.exposure(n,8)["blocked"],0)
