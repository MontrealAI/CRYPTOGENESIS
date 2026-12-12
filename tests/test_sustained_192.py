"""Offline TEST trace and adverse threshold checks."""
from pathlib import Path
from unittest import TestCase
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts/scale_test"))
import sustained_192 as s
import sustained_audit as audit


class SustainedControls(TestCase):
    def test_trace_geometry_and_load(self):
        self.assertEqual(len(s.CELLS),7)
        for rep in range(3):
            total=0
            for i,(share,rate) in enumerate(s.CELLS):
                prev=None
                for n,m in s.CASES:
                    jobs,ns=s.trace(n,rep,i)
                    pattern=[(k,t) for k,src,t in jobs]
                    self.assertTrue(prev is None or pattern==prev)
                    prev=pattern
                    self.assertEqual(ns,(len(jobs)*8*s.S+rate-1)//rate)
                    self.assertEqual([j[2] for j in jobs],[i*8*s.S//rate for i in range(len(jobs))])
                    self.assertEqual(sum(j[0]=="cross" for j in jobs)*4,share*len(jobs))
                    self.assertEqual(len(s.trace(n,rep,i,True)[0]),12)
                    for category in ("local","cross"):
                        counts=[sum(k==category and z==slot for k,z,t in jobs) for slot in range(n)]
                        self.assertGreaterEqual(sum(counts),100)
                        self.assertLessEqual(max(counts)-min(counts),1)
                total+=len(prev)
            self.assertEqual(total,2400)

    def test_latin_rotation_and_source(self):
        for arm in range(3):
            self.assertEqual({s.position(rep,arm) for rep in range(3)},{0,1,2})
        for rep in range(3):
            self.assertEqual([s.position(rep,(rep+i)%3) for i in range(3)],[0,1,2])
            self.assertEqual(s.declaration(rep,0)["profile"]["epochs"],160)
        for name,pin in s.BASE_PINS.items():
            self.assertEqual(s.b.digest(s.HERE/name),pin)

    def test_exclusion_and_limits(self):
        ns=s.S
        e=[dict(clock=[0,0,ns],final=[ns//5]*3)]
        self.assertFalse(s.verdict(e,ns,ns)["reasons"])
        self.assertEqual(s.verdict(e,ns,ns+1)["reasons"],["CPU"])
        e[0].update(final=[750000001,1,1],clock=[0,0,2*ns+1])
        self.assertEqual(s.verdict(e,ns,ns)["reasons"],["block","cross"])
        e.append(dict(clock=[3*ns//4,3*ns//4,2*ns],final=[1]))
        self.assertEqual(s.verdict(e,ns,ns)["reasons"],["queue","growth","block","cross"])

    def test_nearest_rank_and_strict_route_minimum(self):
        self.assertEqual(audit.pct(list(range(1,101)),99),99/10**6)
        with self.assertRaises(ValueError):
            audit.check_window(2,dict(cell=0,span_ns=160*s.S,events=[]),0,0,[0,0])
