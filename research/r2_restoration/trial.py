"""Installed R2 synthetic ceremony. No private exports or network listeners."""
from copy import deepcopy
import os
from pathlib import Path
import unittest
from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, codec,
    founder_authority as fa, founder_continuity as fc, ledger, wallet, financial_gate,
    panel_recovery_test as panel, constitutional_test as test, opening_restoration as r,
    chartered_procedure as cp)
from tests import test_opening_continuity as opening, test_chartered_procedure as signed
from tests import test_event_cases as cases, test_chartered_recovery as recovery
from qualification.chartered_controller import installed_host


class Simultaneous(unittest.TestCase):
    def setUp(self):
        class Trial(signed.SignedEvidence.trial_type):
            pass
        Trial.setUpClass()
        t = self.t = Trial()
        t.setUp()
        f = self.f = t.f
        g = f.genesis
        g[ct.FIELD].update(profile=ct.EXTENDED, enforce_coverage=True)
        def policy(name):
            f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
            return ledger.make_policy(f.keys[name].values())
        for name in ("worker", "reviewer", "arbiter"):
            g["accounts"][name] = dict(balance=0, policy=policy(name))
        setup = opening.Candidate("test_incompatible_dispositions")
        setup.f, setup.trial = f, t
        setup.configure_origin(g)
        cfg = g[ct.OPENING]
        cfg["admission_host"] = installed_host()
        order = dict(governors=sorted(f.governors), reviewers=sorted(t.reviewers))
        reserves = {k:dict(name="next-"+k, policy=policy("next-"+k)) for k in r.BODIES}
        plan = dict(profile=r.PROFILE, pins=deepcopy(r.PINS), terms=f.evidence, alternates=[],
                    order=order, reserves=reserves)
        for role in panel.BODIES:
            plan[role] = {role+str(i):policy(role+str(i)) for i in range(4)}
        cfg["panel_recovery"]["restoration"] = plan
        g.update(name=test.NAME, constitutional_test=dict(test.instrument(), schema=r.PROFILE),
                 native_asset=dict(symbol="TEST",decimals=9))
        book = g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g),"a",f.founder,1,opening=True)
        book["plans"][2]["through_height"] = 4
        root = ac.challenge(ac.origin(g), book["plans"])
        for i, who in enumerate(("ap","aa","ar","as")):
            msg = ac.message(root,"accept",i)
            book["acceptances"][i] = dict(recipient=f.sign(who,msg), witness=f.sign(who+"w",msg),
                                         post_window_witness=f.sign(who+"l",msg))
        book.update(holder=f.sign(f.founder, ac.message(root,"holder")),
                    governors=f.approvals(ac.message(root,"governors")))
        self.key = t.office.find(f.founder)
        self.cases = cases.SeparateEvents()
        self.cases.t, self.cases.f = t, f
        self.cases.ids = {r.LOSS:self.key}
        self.cases.original = f.chain.chain_id

    def action(self,d,**changes):
        f,t = self.f,self.t
        c = t.current()
        cfg = f.genesis[ct.OPENING]
        spec = r.plan(cfg)
        p = dict(decision=d, parent=f.chain.tip, designation=self.key, event=r.LOSS, evidence=f.evidence)
        if d in (panel.HOLD,panel.NOTICE,panel.INSTALL):
            p.update(assent=c.get("standing_plan",{}).get("assent", f.evidence), uncontested=True, exhausted=True,
                     losses={k:dict(zip(v[:2],("death","irrevocable-resignation"))) for k,v in spec["order"].items()})
        if d in (panel.NOTICE,panel.INSTALL):
            case = c["dispute"][r.LOSS]
            role = r.BODIES[len(c["repaired"])]
            p.update(case=case["case"], role=role, notification=f.evidence,
                     appointment=[spec["order"][role][0],"next-"+role])
            if d==panel.INSTALL:
                p.update(notice=case["notice"], custody=f.evidence, rights=f.evidence)
        p.update(changes)
        body = f.chain.transaction(fa.KIND,f.founder,p,valid_for=1)
        def sign(who,purpose):
            return f.sign(who,panel.message(body,purpose))
        def votes(group,purpose):
            return {group+str(i):sign(group+str(i),purpose) for i in range(3)}
        proof = {}
        if d in (panel.ENROLL,panel.INSTALL):
            for group,names in cfg[cp.FIELD].items():
                proof[group] = {n:f.sign(n,cp.message(body,group,n)) for n in names}
        if d == panel.ENROLL:
            proof.update(restore=sign(f.founder,"restore"),
                         reviewers={n:sign(n,"reviewers") for n in t.reviewers[:3]},
                         reserve={k:sign("next-"+k,"accept-"+k) for k in r.BODIES})
            return ledger.envelope(body,sign(f.founder,"pause"),proof,f.approvals(panel.message(body,"governors")))
        if d == panel.CANCEL:
            return ledger.envelope(body,sign(f.founder,"cancel"))
        if d == panel.INSTALL:
            proof.update(possession=sign("next-"+role,"possession"))
            for court in panel.COURTS:
                proof[court] = votes(court,"appointment-clear-"+court)
        return ledger.envelope(body,sign("arw","event"),proof,{k:votes(k,k) for k in panel.BODIES})

    def test_restore(self):
        f,t,act,h = self.f,self.t,self.action,self.cases
        with self.assertRaisesRegex(ledger.LedgerError,"cannot authorize financial"):
            financial_gate.verify(f.chain,t.policy,{},release_sha="",topology_sha256="",at_unix=t.now)
        t.seal(f.control(dict(decision="veto", action=f.payment(payee="payee-1"), evidence=f.evidence)))
        t.seal(f.spending_envelope(f.payment()))
        stable = f.chain.state
        self.assertEqual(stable[fa.FIELD]["reserve_mandates"]["treasury"]["spent_atoms"],109)
        bad=act(panel.ENROLL)
        bad["proof"]["restore"]=bad["signatures"]
        t.reject(bad,"signature")
        t.seal(act(panel.ENROLL))
        # No Founder office signing or lost-seat signature is used on the successful path.
        original=f.sign
        def available(name,msg):
            if name in (f.founder,*f.governors[:2],*t.reviewers[:2]):
                raise AssertionError("absent signer requested")
            return original(name,msg)
        f.sign=available
        losses=act(panel.HOLD)["body"]["payload"]["losses"]
        losses["governors"]["governor-0"]="silence"
        t.reject(act(panel.HOLD,losses=losses),"permanent")
        t.reject(act(panel.HOLD,exhausted=False),"eligibility")
        for group in panel.BODIES:
            weak=act(panel.HOLD)
            weak["approvals"][group].popitem()
            t.reject(weak,"panel quorum")
        t.seal(act(panel.HOLD))
        self.assertEqual(h.pending(r.LOSS)["start"],4)
        for i,role in enumerate(r.BODIES):
            t.reject(act(panel.NOTICE,appointment=["governor-2","next-governors"]),"first enrolled")
            t.seal(act(panel.NOTICE))
            t.reject(act(panel.INSTALL),"full notice")
            if not i:
                h.judge(r.LOSS,[self.key])
            t.now=h.pending(r.LOSS)["earliest"]+6
            t.reject(act(panel.INSTALL,uncontested=False),"eligibility")
            for field in ("owners","operators","hearing","appeal","possession"):
                bad=act(panel.INSTALL)
                bad["proof"][field].popitem()
                t.reject(bad,"signature|missing|possession|quorum")
            seal=t.seal(act(panel.INSTALL),commit=False)
            weak=deepcopy(seal)
            weak["certificate"].popitem()
            before=f.chain.state_commitment()
            with self.assertRaises(ledger.LedgerError):
                f.chain.commit(weak)
            self.assertEqual(before,f.chain.state_commitment())
            h.restart()
            f.chain.commit(seal)
            f.blocks.append(seal)
            self.assertEqual(t.current()["repaired"],list(r.BODIES[:i+1]))
            self.assertEqual(f.chain.state[fa.FIELD]["generation"],1)
            self.assertEqual(h.pending(r.LOSS)["start"],4)
        f.approvals=lambda msg:{n:f.sign(n,msg) for n in ("next-governors","governor-2","governor-3")}
        t.seal(h.decision(r.LOSS,[self.key]))
        renewal=recovery.RecoveryRenewal()
        renewal.trial,renewal.f=t,f
        t.reject(renewal.recover(witness="arl"),"signature")
        t.reject(renewal.recover(omit="recipient"),"signature|possession")
        t.seal(renewal.recover())
        restored=f.chain.state[fa.FIELD]
        self.assertEqual((restored["identity"],restored["generation"]),(f.founder,2))
        self.assertEqual(stable["accounts"],f.chain.state["accounts"])
        for name in ("vetoes","suspended","reserve_mandates"):
            self.assertEqual(stable[fa.FIELD][name],restored[name])
        self.assertFalse(t.current()["coverage_gap"])
        self.assertEqual(t.current()["vacancies"],["governor-1"])
        self.assertEqual(t.current()["absent_reviewers"],["reader-b"])
        f.sign=original
        t.reject(f.control(dict(decision="resume")),"signature")
        t.seal(f.control(dict(decision="resume"),signed_by="ar"))
        # Prove both repaired bodies work, with the recovered holder, on a new decision.
        from cryptogenesis import continuity_machine as vm
        f.governors = ("governor-2","governor-3","next-governors","governor-1")
        voters = ["reader-c","reader-d","next-reviewers"]
        successor=dict(vm=cp.VM, program=signed.BOTH, policy=codec.digest("trial",signed.BOTH),
                       accept=[255,255], refuse=[15,240])
        rule=["next-reviewers"]
        terms=t.terms(rule,delay=3)
        terms.update(verification=successor,reports=[15,240])
        terms.update(vm.bindings(t.current(),rule,successor,signed.ROLES))
        def change(phase,proposal,names=voters):
            tx=t.amendment(phase,proposal,names)
            tx["signatures"]=original("ar",fa.message(tx["body"]))
            return tx
        t.reject(change("publish",terms,["reader-b","reader-c","reader-d"]),"vacant reviewer")
        t.reject(change("publish",terms,["reader-a","reader-c","reader-d"]),"independent review")
        t.seal(change("publish",terms))
        key,=t.current()["pending"]
        t.now=t.current()["pending"][key]["notice"]
        t.seal(change("ratify",key))
        t.seal(change("activate",key))
        self.assertEqual(t.current()["revision"],1)
        self.assertEqual(f.chain.state["accounts"],stable["accounts"])
        self.assertEqual(f.chain.state[fa.FIELD]["vetoes"],stable[fa.FIELD]["vetoes"])
        t.reject(f.spending_envelope(f.payment(amount=133)),"spending ceiling")
        t.reject(f.spending_envelope(f.payment(payee="payee-1")),"veto")
        h.restart()
        print("PASS", f.chain.height, f.chain.chain_id, f.chain.tip, f.chain.state_commitment())
        if os.getenv("R2_OUT"):
            dest=Path(os.environ["R2_OUT"])
            dest.mkdir()
            (dest/"origin").write_bytes(codec.canonical(f.genesis))
            for i,block in enumerate(f.blocks,1):
                (dest/f"block-{i:02}").write_bytes(codec.canonical(block))

    def test_cancel(self):
        t=self.t
        t.seal(self.action(panel.ENROLL))
        t.seal(self.action(panel.CANCEL))
        t.reject(self.action(panel.HOLD),"unrevoked")

if __name__=="__main__":
    unittest.main(verbosity=2)
