"""Disposable prospective correction after a synthetic erroneous death record."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

import trial
from cryptogenesis import (atomic_continuity as ac, chartered_procedure as cp, codec,
                           founder_authority as fa, ledger, panel_recovery_test as panel)


class Forward(trial.Simultaneous):
    test_cancel = test_conflict = test_restore = None

    def make(self, phase, **overrides):
        f, t = self.f, self.t
        a = f.chain.state[fa.FIELD]
        r = f.chain.state.get("forward_review", {})
        cfg = f.genesis["opening_continuity"]
        q = dict(decision="forward-review", phase=phase, parent=f.chain.tip,
                 evidence=codec.digest("synthetic-record", phase))
        if phase == "enroll":
            q.update(designation=t.office.find("ap"), replacement=dict(f.policies["rotated-founder"], version=3))
        else:
            q.update(mandate=r.get("mandate"), accession=r.get("accession"))
        if phase == "request":
            q.update(sender="worker")
        if phase == "notice":
            q.update(petition=r.get("petition"))
        if phase in ("hearing", "appeal"):
            q.update(notice=r.get("notice"), ruling=r.get("hearing"), finding="invalid",
                     rightful=f.founder, effects=codec.digest("effect", "office-only"))
        if phase == "ratify":
            anchor = codec.digest("renewal", [f.chain.chain_id, r["mandate"], r["accession"], r["appeal"], f.chain.height+2])
            self.book = t.office.make_book(anchor, "z", f.founder, f.chain.height+3)
            q.update(appeal=r.get("appeal"), rightful=f.founder, effects=r.get("effects"),
                     renewal=codec.digest("book", self.book))
        if phase == "restore":
            q.update(approval=r.get("approval"), continuity_book=self.book)
        q.update(overrides)
        body = f.chain.transaction(fa.KIND, a["identity"], q, valid_for=1)
        def votes(group, names=None):
            msg = panel.message(body, "forward-" + group)
            return {n: f.sign(n, msg) for n in (names or [group+str(i) for i in range(3)])}
        sig, proof, gov = {}, {}, {}
        if phase in ("enroll", "ratify", "notice"):
            gov = f.approvals(fa.message(body))
            proof["reviewers"] = votes("reviewers", t.reviewers[:3])
        if phase in ("enroll", "ratify"):
            proof["validators"] = votes("validators", f.validators[:3])
            proof[cp.FIELD] = {k:{n:f.sign(n, cp.message(body,k,n)) for n in names}
                               for k,names in cfg[cp.FIELD].items()}
            sig = f.sign(f.founder if phase == "enroll" else "rotated-founder", panel.message(body, phase))
        if phase == "enroll":
            proof["possession"] = f.sign("rotated-founder", fa.possession_message(body))
        if phase in ("request", "notice", "ratify"):
            proof["identity"] = votes("identity")
        if phase == "request":
            sig = f.sign("worker", panel.message(body, "petition"))
        if phase == "notice":
            proof["hearing"] = votes("hearing")
        if phase in ("hearing", "appeal"):
            proof[phase] = votes(phase)
        if phase == "restore":
            gov = f.approvals(fa.message(body))
            sig = f.sign("rotated-founder", panel.message(body, "restore"))
        if phase == "ratify":
            proof["forum"] = votes("forum")
        return ledger.envelope(body, sig, proof, gov)

    def test_forward(self):
        self.run_case(False)

    def test_disagreement(self):
        self.run_case(True)

    def run_case(self, contested):
        t, f = self.t, self.f
        t.seal(f.control(dict(decision="veto", action=f.payment(payee="payee-1"), evidence=f.evidence)))
        t.reject(self.make("request"), "prior mandate")
        t.seal(self.make("enroll"))
        original = f.chain.state[fa.FIELD]
        t.seal(t.office.transfer("ap", "death", "b"))
        self.assertEqual("ap", f.chain.state[fa.FIELD]["identity"])
        original_sign = f.sign
        def available(name, msg):
            self.assertNotIn(name, ("ap", f.founder))
            return original_sign(name, msg)
        f.sign = available
        t.seal(self.record_for_current("delegate", principal="founder", agents=["worker","reviewer"],
                                       units=8, until=f.chain.height+10))
        t.seal(self.record_for_current("use", principal="founder", agent="worker", units=3,
                                       claim=codec.digest("claim",1), purpose="test-computation"))
        t.seal(self.record_for_current("revoke", principal="founder"))
        before = f.chain.state
        t.seal(self.make("request"))
        self.assertEqual(before[fa.FIELD], f.chain.state[fa.FIELD])
        t.seal(self.make("notice"))
        t.reject(self.make("hearing"), "sequence")
        t.now += 25
        t.reject(self.make("hearing", rightful="worker"), "sequence")
        t.seal(self.make("hearing"))
        invalid = self.make("appeal")
        invalid["proof"]["appeal"].popitem()
        t.reject(invalid, "quorum")
        if contested:
            t.seal(self.make("appeal", finding="contested"))
            t.reject(self.make("ratify"), "uncontested")
            self.assertEqual(f.chain.state[fa.FIELD]["identity"], "ap")
            self.assertEqual(before["accounts"], f.chain.state["accounts"])
            self.assertEqual(f.chain.state["forward_review"]["stage"], "conflict")
            t.office.replay()
            print("HOLD", f.chain.height, f.chain.chain_id, f.chain.tip, f.chain.state_commitment())
            self.save("conflict")
            return
        t.seal(self.make("appeal"))
        tx = self.make("ratify")
        for group in ("forum","identity","reviewers","validators"):
            bad = deepcopy(tx)
            bad["proof"][group].popitem()
            t.reject(bad, "quorum")
        bad = deepcopy(tx)
        bad["approvals"].popitem()
        t.reject(bad, "governor approvals")
        bad = deepcopy(tx)
        bad["proof"][cp.FIELD]["owners"].pop("founder")
        t.reject(bad, "fields")
        t.seal(tx)
        self.assertEqual(f.chain.state[fa.FIELD]["identity"], "ap")
        tx = self.make("restore")
        bad = deepcopy(tx)
        bad["body"]["payload"][ac.BOOK]["plans"][0]["through_height"] += 1
        t.reject(bad, "exact renewed book")
        block = t.seal(tx, commit=False)
        weak = deepcopy(block)
        weak["certificate"].popitem()
        stable = f.chain.state
        with self.assertRaises(ledger.LedgerError):
            f.chain.commit(weak)
        self.assertEqual(f.chain.state, stable)
        f.chain.commit(block)
        f.blocks.append(block)
        result = f.chain.state
        self.assertEqual(result["accounts"], before["accounts"])
        self.assertEqual(result["r31"]["receipts"], before["r31"]["receipts"])
        a = result[fa.FIELD]
        self.assertEqual((a["identity"], a["generation"], a["vetoes"]), (f.founder,3,original["vetoes"]))
        self.assertTrue(ac.covered(a, f.chain.height+1))
        self.assertTrue(set(a["continuity"]["designations"]).isdisjoint(original["continuity"]["designations"]))
        t.reject(tx, "expired|stale")
        t.seal(f.control(dict(decision="veto", action=f.payment(payee="payee-0"), evidence=f.evidence),
                         signed_by="rotated-founder"))
        t.office.replay()
        print("PASS", f.chain.height, f.chain.chain_id, f.chain.tip, f.chain.state_commitment())
        self.save("history")

    def save(self, name):
        f = self.f
        if os.getenv("FORWARD_OUT"):
            dest = Path(os.environ["FORWARD_OUT"]) / name
            dest.mkdir()
            (dest/"origin").write_bytes(codec.canonical(f.genesis))
            for i, block in enumerate(f.blocks, 1):
                (dest/f"block-{i:02}").write_bytes(codec.canonical(block))

    def record_for_current(self, action, **fields):
        f = self.f
        q = dict(decision="r31-"+action, scope="SOVEREIGN-TEST", parent=f.chain.tip, evidence=f.evidence, **fields)
        body = f.chain.transaction(fa.KIND, f.chain.state[fa.FIELD]["identity"], q, valid_for=1)
        role = {"delegate":"grant", "use":"usage", "revoke":"revoke"}[action]
        return ledger.envelope(body, f.sign(fields.get("agent", "founder"), trial.rules.message(body, role)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
