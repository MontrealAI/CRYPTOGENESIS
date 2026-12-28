"""Offline Q16 controls. No external approvals, network or live obligations."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace as change
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter_ns
import unittest

from bind36 import PIN, qualify
from cryptogenesis.research_storage import retain, retained
from learn35 import cycle, compare36
from obligations36 import Terms, create, replace, reserve, remedy


def options():
    # Synthetic matched scope, costs in illustrative units. Cannot authorize an arrangement.
    base = dict(name="broker", purpose="verify local receipt", parties="operator and owner",
                rights="revocable operation", security="signed input", quality="exact result",
                authority="standing TEST", exit="export", funding="prefunded", consent="both",
                law="fixture only", failure="no output", remedy="retry", dependencies="broker + verifier",
                residual="local loss", qualified=True, setup=1, operation=2, maintenance=1,
                recovery=1, exit_cost=1, risk=1, interventions=1, commitments=1, third_party=0)
    return [base, dict(base,name="direct",dependencies="verifier",commitments=0,interventions=0),
            dict(base,name="independent archive",recovery=0,maintenance=2),
            dict(base,name="shift",operation=0,third_party=3,consent="absent"),
            dict(base,name="loss",operation=0,rights="waived"),
            dict(base,name="unknown",qualified=False)]


class Controls(unittest.TestCase):
    def test_prevention(self):
        self.assertEqual(list(compare36(options()).values()),
                         ["reuse","refer improvement for review","retain or reassess tradeoff",
                          "refuse substitution","refuse substitution","refuse substitution"])
        bad = options()
        bad[1].pop("recovery")
        with self.assertRaises(ValueError):
            compare36(bad)
        with TemporaryDirectory() as tmp:
            p = Path(tmp)/"wrong"
            p.write_bytes(b"not a review")
            with self.assertRaises(ValueError):
                qualify(p, PIN)

    def test_book(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"shadow"
            create(path, "test", 150, 200)
            x = Terms("A","artist",80,20,9,4,"worker",1)
            y = change(x, work="B")
            book = {a.work:a for a in (x,y)}
            def attempt(t, height=2, **kw):
                reserve(path,"test",t,height,book,**kw)
            for t in (change(x,work="split"),change(x,owner="other"),change(x,fee=1),
                      change(x,delegate="unknown"),change(x,downstream=0),change(x,version=2)):
                with self.assertRaises(ValueError):
                    attempt(t)
            with self.assertRaises(ValueError):
                attempt(x,5)
            with self.assertRaises(InterruptedError):
                attempt(x,interrupt=True)
            barrier = Barrier(4)
            def race(t):
                barrier.wait()
                try:
                    attempt(t)
                    return t.work
                except ValueError:
                    return None
            with ThreadPoolExecutor(4) as pool:
                win, = filter(None,pool.map(race,[x,x,y,y]))
            with closing(sqlite3.connect(path)) as db:
                def state():
                    return [db.execute("SELECT * FROM "+table).fetchall()
                            for table in ("pool","due","claims","mandate")]
                before = state()
                self.assertEqual(before[0], [("test",41)])
                self.assertEqual(before[3], [(1,1,91,2)])
                with self.assertRaises(ValueError):
                    replace(path,2)
                replace(path,1)
                self.assertEqual(state()[:3],before[:3])
                with self.assertRaises(ValueError):
                    attempt(x)
                allowed = {win:("artist",50)}
                for work, owner, amount in [(win,"artist",0),(win,"other",50),("new","artist",50)]:
                    with self.assertRaises(ValueError):
                        remedy(path,work,owner,amount,allowed)
                self.assertEqual(state()[:3],before[:3])
                remedy(path,win,"artist",50,allowed)
                with self.assertRaises(ValueError):
                    remedy(path,win,"artist",50,allowed)
                after = state()
                self.assertEqual(after[0], [("test",71)])
                self.assertEqual(sorted(after[2]),sorted([(win,"artist",50),(win,"supplier",20),
                                                         (win,"collector",9)]))
                self.assertEqual(after[1][0][5:],(79,30,1,"closed",1))
                self.assertEqual(sum(t[2] for t in after[2])+71,150)
                Controls.trace = dict(before=before,after=after)

    def test_backing(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"shadow"
            create(path, "test", 108, 300)
            t = Terms("C","owner",80,20,9,4,"delegate",1)
            with self.assertRaisesRegex(ValueError,"unfunded"):
                reserve(path,"test",t,1,{"C":t})


if __name__ == "__main__":
    start = perf_counter_ns()
    run = unittest.main(argv=sys.argv[:1],exit=False)
    if not run.result.wasSuccessful():
        sys.exit(1)
    if len(sys.argv) == 2:
        root = Path(sys.argv[1])
        prior = cycle(root)
        record = retained(root, prior)
        record.update(previous=prior,edition=PIN,profile="sovereign.r36.isolated.test.1",
                      comparisons=options(),screen=compare36(options()),shadow=json.loads(json.dumps(Controls.trace)),
                      elapsed_ns=perf_counter_ns()-start,founder_actions=0,
                      boundary="synthetic comparisons and single database only")
        key = retain(root,record)
        print(json.dumps(retained(root,key),indent=2))
