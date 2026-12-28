"""Installed R2 synthetic ceremony. No private exports or network listeners."""
from copy import deepcopy
from cryptogenesis import r31 as rules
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
        plan["experiment"]=codec.digest("test-id",os.urandom(32).hex())
        for role in (*panel.BODIES,"identity","custody"):
            plan[role] = {role+str(i):policy(role+str(i)) for i in range(4)}
        cfg["panel_recovery"]["restoration"] = plan
        g.update(name=test.NAME, constitutional_test=dict(test.instrument(), schema=r.PROFILE),
                 native_asset=dict(symbol="TEST",decimals=9))
        book = g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g),"a",f.founder,1,opening=True)
        book["plans"][2]["through_height"] = 6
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
                proof[group] = {n:(votes("custody","appointment-only") if n=="founder" and d==panel.INSTALL
                                   else f.sign(n,cp.message(body,group,n))) for n in names}
        if d == panel.ENROLL:
            proof.update(wallet_mandate=sign("founder","personal-custody-and-appointment-only"),restore=sign(f.founder,"restore"),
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

    def record(self,decision,**options):
        f,t=self.f,self.t
        q=dict(decision="r31-"+decision,scope="SOVEREIGN-TEST",parent=f.chain.tip,evidence=f.evidence)
        q.update(options)
        body=f.chain.transaction(fa.KIND,f.founder,q,valid_for=1)
        def sign(n,role):return f.sign(n,rules.message(body,role))
        def votes(k,role):return {k+str(i):f.sign(k+str(i),panel.message(body,role)) for i in range(3)}
        if decision in ("delegate","revoke","use"):
            role={"delegate":"grant","revoke":"revoke","use":"usage"}[decision]
            return ledger.envelope(body,sign(q.get("agent","founder"),role))
        if decision=="petition":
            return ledger.envelope(body,sign(q["sender"],"request"),votes("identity","receipt"))
        if decision=="finding":
            return ledger.envelope(body,{},votes("custody","custody-review"),votes("identity","identity"))
        if decision=="withdraw":return ledger.envelope(body,sign("founder","withdraw"))
        if decision=="wallet":
            proof=dict(possession=sign("replacement","wallet-possession"),custody=votes("custody","wallet-custody"),
                       identity=votes("identity","wallet-identity"))
        else:
            reviewers={n:f.sign(n,panel.message(body,"stop" if decision=="stop" else "support-review"))
                       for n in ("reader-c","reader-d","next-reviewers")}
            proof=reviewers if decision=="stop" else dict(owner=sign("founder","consent"),payer=sign("treasury","voluntary-budget"),reviewers=reviewers)
        return ledger.envelope(body,sign("ar","holder"),proof,f.approvals(rules.message(body,"governors")))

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
        missing=act(panel.ENROLL)
        del missing["proof"]["wallet_mandate"]
        t.reject(missing,"fields")
        t.seal(act(panel.ENROLL))
        # No Founder office signing or lost-seat signature is used on the successful path.
        original=f.sign
        def available(name,msg):
            if name in (f.founder,"founder","governor-0","governor-1",*t.reviewers[:2]):
                raise AssertionError("absent signer requested")
            return original(name,msg)
        f.sign=available
        old=f.chain.state[fa.FIELD]
        t.reject(act(panel.HOLD),"petition")
        wrong=self.record("petition",sender="worker")
        wrong["signatures"]={}
        t.reject(wrong,"signature|missing|possession")
        t.seal(self.record("petition",sender="worker"))
        self.assertEqual(f.chain.state[fa.FIELD],old)
        t.reject(self.record("petition",sender="worker"),"duplicate")
        t.reject(act(panel.HOLD),"identity")
        t.reject(self.record("finding",identity=f.founder,independent=False,finding="same-holder"),"independent")
        t.seal(self.record("finding",identity=f.founder,independent=True,finding="same-holder"))
        self.assertEqual(f.chain.state[fa.FIELD],old)
        losses=act(panel.HOLD)["body"]["payload"]["losses"]
        losses["governors"]["governor-0"]="silence"
        t.reject(act(panel.HOLD,losses=losses),"permanent")
        t.reject(act(panel.HOLD,exhausted=False),"eligibility")
        for group in panel.BODIES:
            weak=act(panel.HOLD)
            weak["approvals"][group].popitem()
            t.reject(weak,"panel quorum")
        short=t.seal(act(panel.HOLD),commit=False)
        short["certificate"].popitem()
        before=f.chain.state_commitment()
        with self.assertRaises(ledger.LedgerError):f.chain.commit(short)
        self.assertEqual(f.chain.state_commitment(),before)
        t.seal(act(panel.HOLD))
        self.assertEqual(h.pending(r.LOSS)["start"],6)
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
            self.assertEqual(h.pending(r.LOSS)["start"],6)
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
        f.keys["replacement"]=wallet.new_keys(f.crypto,ledger.PQ_ONLY_ALGORITHMS)
        new=ledger.make_policy(f.keys["replacement"].values(),version=2)
        bad=self.record("wallet",replacement=new)
        bad["proof"]["custody"].popitem()
        t.reject(bad,"quorum")
        oldkey=dict(stable["accounts"]["founder"]["policy"],version=2)
        t.reject(self.record("wallet",replacement=oldkey),"fresh")
        t.seal(self.record("wallet",replacement=new))
        expected=deepcopy(stable["accounts"])
        expected["founder"]["policy"]=new
        self.assertEqual(expected,f.chain.state["accounts"])
        previous=f.chain.transaction("transfer","founder",dict(to="worker",amount=1))
        t.reject(ledger.envelope(previous,original("founder",ledger.tx_message(previous))),"signature")
        prior=f.chain.transaction(fa.KIND,f.founder,dict(decision="resume"))
        t.reject(ledger.envelope(prior,original(f.founder,fa.message(prior))),"signature")
        f.keys["founder"]=f.keys.pop("replacement")
        f.keys[f.founder]=f.keys["ar"]
        f.sign=original
        t.seal(f.control(dict(decision="resume"),signed_by="ar"))
        t.reject(f.spending_envelope(f.payment(amount=133)),"spending ceiling")
        f.chain.prepare_block([t.payment()],timestamp=t.now)
        # Prove both repaired bodies work, with the recovered holder, on a new decision.
        from cryptogenesis import continuity_machine as vm
        f.governors = ("governor-2","governor-3","next-governors","governor-1")
        voters = ["reader-c","reader-d","next-reviewers"]
        for index,(rule,kind,program,yes,no,reports) in enumerate((
            (["next-reviewers"],cp.VM,signed.BOTH,[255,255],[15,240],[15,240]),
            (["reader-c"],vm.LINEAR,dict(weights=[1,1],target=300),[100,200],[255,255],[255,255]),
            (["reader-d"],vm.LINEAR,dict(weights=[2,1],target=7),[2,3],[100,200],[100,200])),1):
            successor=dict(vm=kind,program=program,policy=codec.digest("trial",program),accept=yes,refuse=no)
            terms=t.terms(rule,delay=3)
            terms.update(verification=successor,reports=reports)
            terms.update(vm.bindings(t.current(),rule,successor,signed.ROLES))
            if index==1:
                t.reject(t.amendment("publish",terms,["reader-b","reader-c","reader-d"]),"vacant reviewer")
                t.reject(t.amendment("publish",terms,["reader-a","reader-c","reader-d"]),"independent review")
            else:t.reject(t.amendment("publish",dict(terms,reports=yes),voters),"predecessor refused")
            t.seal(t.amendment("publish",terms,voters))
            key,=t.current()["pending"]
            t.now=t.current()["pending"][key]["notice"]
            t.seal(t.amendment("ratify",key,voters))
            t.seal(t.amendment("activate",key,voters))
            self.assertEqual(t.current()["revision"],index)
        self.assertEqual(f.chain.state["accounts"],expected)
        fields=dict(purpose="voluntary-support",payer="treasury",limit=1,consent=True,private=True,
                    review={k:codec.digest("test",k) for k in ("ethics","qualified","independent","conflicts","risk","beneficiary","authority")})
        for change in (dict(scope="outside"),dict(consent=False),dict(private=False),dict(payer="founder"),
                       dict(purpose="accession-reward"),dict(limit=10**18),dict(medical="forbidden")):
            t.reject(self.record("support",**dict(fields,**change)),"scope|consent|budget|fields")
        for name in ("owner","payer","reviewers"):
            bad=self.record("support",**fields)
            bad["proof"][name]={}
            t.reject(bad,"quorum|possession|signature")
        t.seal(self.record("support",**fields))
        t.seal(self.record("withdraw"))
        t.reject(self.record("support",**fields),"consent")
        self.assertEqual(expected,f.chain.state["accounts"])
        self.assertEqual(f.chain.state[fa.FIELD]["vetoes"],stable[fa.FIELD]["vetoes"])
        t.reject(f.spending_envelope(f.payment(amount=133)),"certified window")
        t.seal(self.record("delegate",principal="founder",agents=["worker","reviewer"],units=8,until=f.chain.height+10))
        def use(actor,n,k,principal="founder"):
            return self.record("use",principal=principal,agent=actor,units=n,claim=codec.digest("claim",k),purpose="test-computation")
        parallel=use("reviewer",5,2)
        before=f.chain.state_commitment()
        with self.assertRaisesRegex(ledger.LedgerError,"own block"):
            f.chain.prepare_block([use("worker",5,1),parallel],timestamp=t.now)
        self.assertEqual(f.chain.state_commitment(),before)
        t.seal(use("worker",5,1))
        t.reject(parallel,"term|expired")
        t.reject(use("reviewer",1,1),"duplicate")
        t.reject(use("reviewer",4,2),"budget")
        t.reject(use("reviewer",3,2,"treasury"),"principal")
        t.seal(use("reviewer",3,2))
        t.seal(self.record("revoke",principal="founder"))
        t.reject(use("worker",1,3),"inactive")
        t.reject(f.spending_envelope(f.payment(payee="payee-1")),"veto")
        t.seal(self.record("stop",archive=f.chain.tip,reconciliation=f.chain.state_commitment()))
        t.reject(self.record("petition",sender="worker"),"retired")
        with self.assertRaisesRegex(ledger.LedgerError,"retired"):
            f.chain.prepare_block([],timestamp=t.now)
        h.restart()
        print("PASS", f.chain.height, f.chain.chain_id, f.chain.tip, f.chain.state_commitment())
        if os.getenv("R31_OUT"):
            dest=Path(os.environ["R31_OUT"])
            dest.mkdir()
            (dest/"origin").write_bytes(codec.canonical(f.genesis))
            for i,block in enumerate(f.blocks,1):
                (dest/f"block-{i:02}").write_bytes(codec.canonical(block))

    def test_conflict(self):
        f,t=self.f,self.t
        t.seal(self.action(panel.ENROLL))
        t.seal(self.record("petition",sender="reviewer"))
        t.seal(self.record("finding",identity=f.founder,independent=True,finding="contested"))
        t.reject(self.action(panel.HOLD),"conflict")
        self.assertEqual(f.chain.state[fa.FIELD]["generation"],1)

    def test_cancel(self):
        t=self.t
        t.seal(self.action(panel.ENROLL))
        t.seal(self.action(panel.CANCEL))
        t.reject(self.action(panel.HOLD),"unrevoked")

if __name__=="__main__":
    unittest.main(verbosity=2)
