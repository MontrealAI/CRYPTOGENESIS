"""Only the opt-in disposable hearing schedule can admit a joint disposition."""
import json, subprocess, sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from cryptogenesis import atomic_continuity as ac, chartered_test as ct, codec
from cryptogenesis import founder_authority as fa, founder_continuity as fc, ledger
from tests import test_event_cases as ev

DEATH, LOSS = ev.DEATH, ev.LOSS


class JointHearing(TestCase):
    @classmethod
    def setUpClass(cls):
        class Linked(ev.SeparateEvents):
            pass
        cls.fixture = Linked
        Linked.setUpClass()
        office = Linked.fixture.fixture.trial.fixture
        f, g = office.source, office.genesis
        g[ct.FIELD]["joint_rulings"] = True
        book = g[fa.FIELD][ac.BOOK]
        for i in (0, 1):
            book["plans"][i]["through_height"] = 2
        root = ac.challenge(ac.origin(g), book["plans"])
        for i, key in enumerate(("ap", "aa", "ar", "as")):
            m = ac.message(root, "accept", i)
            book["acceptances"][i] = dict(recipient=f.sign(key, m), witness=f.sign(key+"w", m),
                                         post_window_witness=f.sign(key+"l", m))
        book.update(holder=f.sign(f.founder, ac.message(root, "holder")),
                    governors=f.approvals(ac.message(root, "governors")))

    def setUp(self):
        self.x = self.fixture()
        self.x.setUp()
        self.t, self.f = self.x.t, self.x.f
        self.assertTrue(self.t.current()["joint_rulings"])

    def cold(self):
        f, t = self.f, self.t
        with TemporaryDirectory() as td:
            root = Path(td)
            (root/"genesis").write_bytes(codec.canonical(f.genesis))
            for h, seal in enumerate(f.blocks, 1):
                (root/str(h)).write_bytes(codec.canonical(seal))
            reader = """
from cryptogenesis import codec,crypto
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import StandardCrypto
from pathlib import Path
import sys,json
def refuse(*args,**kwargs): raise AssertionError('keyless reader')
crypto.OpenSSLCrypto.sign=crypto.OpenSSLCrypto.generate=refuse
read=lambda name:codec.loads(Path(str(name)).read_bytes())
l=StandardNativeLedger(read('genesis'),StandardCrypto())
for h in range(1,int(sys.argv[1])+1): l.commit(read(h))
print(json.dumps([l.chain_id,l.tip,l.state_commitment(),l.state['founder_authority']['continuity']]))
"""
            actual = json.loads(subprocess.check_output([sys.executable,"-IB","-c",reader,str(f.chain.height)],cwd=root))
            self.assertEqual(actual,[f.chain.chain_id,f.chain.tip,f.chain.state_commitment(),t.current()])
        self.x.restart()

    def open(self, first):
        x, t = self.x, self.t
        other = LOSS if first == DEATH else DEATH
        t.seal(x.hold(first))
        original = deepcopy(x.pending(first))
        t.seal(x.hold(other))
        self.assertEqual(x.pending(first),original)
        self.assertEqual(x.pending(other)["eligible"][x.ids[other]],2)
        self.cold()
        t.seal(t.payment())
        self.assertEqual(x.pending(first),original)

    def bundle(self, mutate=None):
        x, f = self.x, self.f
        rows = {}
        for event, key in ((DEATH, x.t.office.find("aa")), (LOSS, x.ids[LOSS])):
            d = x.pending(event)
            final = d["review"]["final"]
            rows[event] = dict(case=d["case"], designation=key,
                               evidence=final["receipt"] if final else f.evidence,
                               upheld=final["upheld"] if final else [])
        if mutate:
            mutate(rows)
        body = f.chain.transaction(fa.KIND, f.founder,
                                   dict(parent=f.chain.tip,decision=fc.RESOLVE,rulings=rows),valid_for=1)
        msg = fa.message(body)
        return ledger.envelope(body, {DEATH:f.sign("aal",msg), LOSS:f.sign("arl",msg)}, {}, f.approvals(msg))

    def test_distinct_cases_one_boundary_then_exactly_one_successor(self):
        x, t, f = self.x, self.t, self.f
        self.open(LOSS)
        x.judge(DEATH,[x.ids[DEATH]])
        t.reject(self.bundle(),"appellate")
        x.judge(LOSS,[])
        self.cold()
        t.reject(self.bundle(lambda r:r.pop(LOSS)),"linked outcomes")
        t.reject(self.bundle(lambda r:r[DEATH].update(case=r[LOSS]["case"])),"wrong linked")
        t.reject(self.bundle(lambda r:r[LOSS].update(upheld=[x.ids[LOSS]])),"appellate")
        weak = self.bundle()
        weak["signatures"].pop(LOSS)
        t.reject(weak,"all resolution witnesses")
        weak = self.bundle()
        weak["approvals"].popitem()
        t.reject(weak,"governor")
        t.seal(self.bundle())
        h = f.chain.height
        windows = t.current()["windows"]
        self.assertEqual({w["ruling"] for w in windows.values()},{h})
        self.assertEqual(len({w["case"] for w in windows.values()}),2)
        self.assertEqual(windows[x.ids[LOSS]+"/"+LOSS]["closed"],h)
        self.assertEqual(windows[x.ids[DEATH]+"/"+DEATH]["until_height"],h+2)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"],f.founder)
        self.cold()
        tx=t.office.transfer("ap",DEATH,"b")
        t.seal(tx)
        t.reject(tx,"stale")
        self.cold()
        self.assertEqual((f.chain.state[fa.FIELD]["identity"],f.chain.state[fa.FIELD]["generation"]),("ap",2))
        self.assertFalse(t.current()["coverage_gap"])

    def test_incompatible_upheld_results_hold_office_but_settle_payment(self):
        x, t, f = self.x, self.t, self.f
        self.open(DEATH)
        for event in (LOSS,DEATH):
            x.judge(event,[x.ids[event]])
        t.seal(self.bundle())
        self.cold()
        self.assertEqual(set(t.current()["conflicting_dispositions"]),{LOSS,DEATH})
        t.reject(t.office.transfer("ap",DEATH,"b"),"independent reconciliation")
        t.reject(f.activate_designation(x.ids[LOSS],"arw","ar",event=LOSS),"independent reconciliation")
        old = f.chain.state["accounts"]["founder"]["balance"]
        t.now += 10
        t.seal(t.payment())
        t.seal(t.payment())
        self.assertLess(f.chain.state["accounts"]["founder"]["balance"],old)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"],f.founder)
        for e in (LOSS,DEATH):
            w=t.current()["windows"][x.ids[e]+"/"+e]
            self.assertEqual(w["closed"],f.chain.height)
        self.cold()
        t.reject(t.office.transfer("ap",DEATH,"b"),"independent reconciliation")
