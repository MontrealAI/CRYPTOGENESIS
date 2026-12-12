"""Independent TEST arithmetic. All fabricated clocks below are negative or boundary controls."""
from copy import deepcopy
from pathlib import Path
import sys
from unittest import TestCase

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import sustained_compare as verify
import sustained_192 as runner
import sustained_audit as audit


def control(n=2,cell=0):
    streams,span=runner.trace(n,0,cell)
    heights=[0]*n
    events=[]
    for kind,src,t in streams:
        slots=[src] if kind=="local" else [src,(src+1)%n,src]
        legs=[]
        for a in slots:
            heights[a]+=1
            legs.append([a,heights[a],1000,960,10,500,100,10,10,10,120,100,10,15,80,0,10])
        events.append(dict(clock=[t,t+2,t+6000,5500,100,0],legs=legs,final=[1050]*len(legs)))
    return dict(cell=cell,span_ns=span,events=events,steady_cpu_ns=len(events)*5600,
                drain_cpu_ns=0,reconcile_cpu_ns=500,cpu_ns=len(events)*5600+500,
                wire=sum(len(e["legs"])*10 for e in events),warm_cpu_ns=10,elapsed_ns=span+300,
                disk=100,rss=100,runq_ns=0,cut_ns=span,ticks=[10]*8,
                verdict=runner.verdict(events,span,len(events)*5600+500))


def parse(n,w):
    from pool_report import csv_bytes
    import csv
    row,_,_=audit.check_window(n,w,0,w["cell"],[0]*n)
    return next(csv.DictReader(csv_bytes([row]).decode().splitlines()))


class ComparisonTests(TestCase):
    def test_independent_clocks(self):
        for n in (2,3,4):
            for i in range(7):
                w=control(n,i)
                row=parse(n,w)
                pattern,_=verify.reconstruct(w,n,i,row,[0]*n)
                self.assertEqual(len(pattern),len(w["events"]))

    def test_invalid_clock_or_leg(self):
        w=control()
        row=parse(2,w)
        for path,value in ((["clock",0],1),(["legs",0,1],0),(["legs",0,13],500),(["legs",0,9],0),
                           (["legs",0,16],1),(["clock",3],0),(["clock",4],-1)):
            changed=deepcopy(w)
            target=changed["events"][0]
            for ix in path[:-1]:
                target=target[ix]
            target[path[-1]]=value
            with self.subTest(path=path), self.assertRaises(ValueError):
                verify.reconstruct(changed,2,0,row,[0,0])

    def test_cannot_claim_a_median_only_win(self):
        rows=[dict(seed=k,cell="0",pass_window="True",ontime="100",steady="100",per_paid="1",
                   charged_per_paid="1.1",cut_lag_ms="1") for k in "GHI"]
        better=[dict(x,steady="98",per_paid=".98",charged_per_paid="1.09") for x in rows]
        self.assertTrue(verify.robust_better(better,rows))
        for field,value in (("ontime","99"),("per_paid","1"),("charged_per_paid","1.11"),
                            ("pass_window","False")):
            with self.subTest(field=field):
                self.assertFalse(verify.robust_better(better[:2]+[dict(better[-1],**{field:value})],rows))
        rows[0]["cut_lag_ms"]="2500"
        self.assertFalse(verify.robust_better(better,rows))

    def test_prior_miss_breaks_contiguous_passes(self):
        rows=[]
        for rep in range(3):
            for cell in range(7):
                r=parse(2,control(2,cell))
                for label in verify.LAYOUTS:
                    rows.append(dict(r,layout=label,seed="GHI"[rep],
                                     pass_window=str(not (cell==0 and rep==2 and label=="2x96"))))
        result=verify.tabulate(rows)
        mixed=[s for s in result if s["cross"]==50 and s["layout"]=="2x96"]
        self.assertEqual([a["passed"] for a in mixed],[2,3])
        self.assertFalse(any(x["contiguous"] or x["common"] for x in mixed))
