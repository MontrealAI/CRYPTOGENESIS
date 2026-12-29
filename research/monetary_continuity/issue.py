"""A single disposable native history. Only certified public records leave the process."""
from copy import deepcopy
from hashlib import sha256
import os
import time
from pathlib import Path
import sys
from cryptogenesis import (atomic_continuity as ac, chartered_test as ct, codec,
    founder_authority as fa, ledger, wallet, financial_gate, panel_recovery_test as panel,
    constitutional_test as test, opening_restoration as r, chartered_procedure as cp)
from tests import test_opening_continuity as opening, test_chartered_procedure as signed
from tests import test_event_cases as cases, test_chartered_recovery as recovery
from qualification.chartered_controller import installed_host
from trial import Simultaneous

RESERVES = ("frontier-reserve", "network-security", "ecosystem", "treasury")
PAYEE = {role: "service-" + str(i) for i, role in enumerate(RESERVES)}
PURPOSES = dict(zip(RESERVES, ("verified-discovery", "operation", "builder", "continuity")))


def claim(role):
    return dict(payer=role, recipient=PAYEE[role], purpose=PURPOSES[role], rank=1,
                net=100, fee=9, id="due-" + role)


class Experiment(Simultaneous):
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
        reserves = {k:dict(name="next-"+k, policy=policy("next-"+k)) for k in r.SLOTS}
        plan = dict(profile=r.PROFILE, pins=deepcopy(r.PINS), terms=f.evidence, alternates=[],
                    order=order, reserves=reserves)
        plan["experiment"]=codec.digest("test-id",os.urandom(32).hex())
        for role in (*panel.BODIES,"identity","custody"):
            plan[role] = {role+str(i):policy(role+str(i)) for i in range(4)}
        cfg["panel_recovery"]["restoration"] = plan
        g.update(name=test.NAME, constitutional_test=dict(test.instrument(), schema=r.PROFILE),
                 native_asset=dict(symbol="TEST",decimals=9))
        for role in RESERVES:
            g["accounts"][PAYEE[role]] = dict(balance=0, policy=policy(PAYEE[role]))
            terms = g[fa.FIELD]["reserve_mandates"][role]
            terms.update(purpose=codec.digest("test-claim", claim(role)), through_height=80,
                         recipients=sorted({PAYEE[role], "payee-1"} | ({"payee-0"} if role == "treasury" else set())),
                         per_payment_atoms=109, total_atoms=109 + (109 if role == "treasury" else 0))
        Trial.fixture.opening_duration = 100
        book = g[fa.FIELD][ac.BOOK] = Trial.fixture.make_book(ac.origin(g),"a",f.founder,1,opening=True)
        book["plans"][2]["through_height"] = 14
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
                     losses={k:dict.fromkeys(v if k == "governors" else v[:2], "irrevocable-resignation") for k,v in spec["order"].items()})
        if d in (panel.NOTICE,panel.INSTALL):
            case = c["dispute"][r.LOSS]
            slot,role,old,rec = r.appointment(c,spec)
            notice = {k:codec.digest("test-"+k,[case["case"], slot, old]) for k in ("publication", "delivery")}
            p.update(case=case["case"], role=role, notification=notice, appointment=[old,rec["name"]])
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
                         reserve={k:sign("next-"+k,"accept-"+k) for k in r.SLOTS})
            return ledger.envelope(body,sign(f.founder,"pause"),proof,f.approvals(panel.message(body,"governors")))
        if d == panel.CANCEL:
            return ledger.envelope(body,sign(f.founder,"cancel"))
        if d == panel.INSTALL:
            proof.update(possession=sign("next-"+slot,"possession"))
            for court in panel.COURTS:
                proof[court] = votes(court,"appointment-clear-"+court)
        return ledger.envelope(body,sign("arw","event"),proof,{k:votes(k,k) for k in panel.BODIES})


    def request_replacements(self, dest):
        f = self.f
        roles = (*RESERVES, "founder")
        self.renewals = {n:self.fresh("renewed-"+n,2) for n in roles}
        public = dest / "prefix"
        public.mkdir()
        for i,record in enumerate([f.genesis, *f.blocks]):
            (public / (f"block-{i:03}.json" if i else "origin.json")).write_bytes(codec.canonical(record))
        request = dict(origin=f.chain.chain_id,tip=f.chain.tip,state=f.chain.state_commitment(),backups=self.renewals)
        (public / "request.json").write_bytes(codec.canonical(request))
        (dest / "waiting").touch()
        deadline = time.monotonic()+600
        while not (dest / "received").is_file():
            if time.monotonic() > deadline:
                raise TimeoutError("missing public replacement packets")
            time.sleep(1)
        self.incoming = {}
        for n in roles:
            data = (dest / "responses" / (n+".json")).read_bytes()
            packet = codec.loads(data)
            self.assertEqual((packet["origin"],packet["tip"],packet["role"]),(f.chain.chain_id,f.chain.tip,n))
            self.assertEqual(len(packet["records"]),3)
            self.incoming[n] = packet["policy"]
            self.packets[n] = packet["records"]
            print("RECEIVED",n,sha256(data).hexdigest(),flush=True)
        original = f.sign

        def use_public_proof(n, message):
            role = "founder" if n == "replacement" else n.removeprefix("fresh-")
            if role in self.packets:
                return self.packets[role][sha256(message).hexdigest()]
            return original(n,message)
        f.sign = use_public_proof

    def fresh(self, name, version):
        f = self.f
        self.assertNotIn(name, f.keys)
        f.keys[name] = wallet.new_keys(f.crypto, ledger.PQ_ONLY_ALGORITHMS)
        return ledger.make_policy(f.keys[name].values(), version=version)

    def refuse(self, item, reason):
        self.t.reject(item, reason)
        self.refusals += 1
        print("REFUSED", self.f.chain.height, item["body"]["kind"], reason, flush=True)

    def custody(self, role, kind, signer, incoming, version):
        f,t = self.f,self.t
        if self.packets:
            target = self.incoming[role] if kind == "recover" else self.renewals[role]
        else:
            target = self.fresh(incoming, version)
        body = f.chain.transaction(kind, role, dict(policy=target), valid_for=2)
        m = ledger.tx_message(body)
        item = ledger.envelope(body, f.sign(signer,m), f.sign(incoming,ledger.proof_message(body)), f.approvals(m))
        a = f.chain.state[fa.FIELD]
        evidence = codec.digest("test-custody-review", [f.chain.tip, body, a["reserve_mandates"][role], a["generation"]])
        permit = f.control(dict(decision="authorize", action=body, evidence=evidence, through_height=body["valid_until"]))
        review = panel.message(permit["body"], "custody-change")
        readers = t.reviewers[:3] if a["generation"] == 1 else ("reader-c", "reader-d", "next-reviewers")
        permit["proof"] = {n:f.sign(n,review) for n in readers}
        self.refuse(item, "effective certified founder approval")
        weak = deepcopy(permit)
        weak["proof"].popitem()
        self.refuse(weak, "panel quorum")
        t.seal(permit)
        weak = deepcopy(item)
        weak["approvals"].popitem()
        self.refuse(weak, "distinct governor approvals")
        self.refuse(dict(item, proof={}), "signature|possession")
        if kind == "recover":
            other = RESERVES[(RESERVES.index(role)+1) % 4]
            self.refuse(dict(item, signatures=f.sign("backup-"+other,m)), "signature")
            self.refuse(dict(item, signatures=f.sign(f.founder,m)), "signature")
        t.seal(item)
        self.assertFalse(f.chain.state[fa.FIELD]["permits"])
        if kind == "recover":
            if not self.packets:
                f.keys[role] = f.keys.pop(incoming)
            self.assertNotIn("recovery", f.chain.state["accounts"][role])
            self.assertEqual(f.chain.state["accounts"][role]["policy"], target)
        else:
            self.assertEqual(f.chain.state["accounts"][role]["recovery"], target)

    def run_history(self, dest, split):
        self.packets = {}
        f,t,h,act = self.f,self.t,self.cases,self.action
        self.refusals = 0
        self.assertFalse(list(dest.iterdir()))
        self.assertEqual(f.chain.height, 0)
        with self.assertRaisesRegex(ledger.LedgerError, "cannot authorize financial"):
            financial_gate.verify(f.chain,t.policy,{},release_sha="",topology_sha256="",at_unix=t.now)
        t.seal(f.control(dict(decision="veto", action=f.payment(payee="payee-1"), evidence=f.evidence)))
        t.seal(f.spending_envelope(f.payment()))
        self.refuse(f.spending_envelope(f.payment(amount=1)), "lose coverage")
        self.refuse(f.spending_envelope(f.payment(source=RESERVES[0],payee=PAYEE[RESERVES[0]],amount=99)),
                    "exact funded claim")
        for role in RESERVES:
            self.custody(role, "set_recovery", role, "backup-"+role, 1)
        stable = f.chain.state
        self.assertEqual(stable[fa.FIELD]["reserve_mandates"]["treasury"]["spent_atoms"], 109)
        bad = act(panel.ENROLL)
        del bad["proof"]["wallet_mandate"]
        self.refuse(bad, "fields")
        t.seal(act(panel.ENROLL))
        # Removed keys are available only to the negative checks below.
        absent = (f.founder, "founder", *f.governors, *t.reviewers[:2], *RESERVES)
        obsolete = {n:f.keys.pop(n) for n in absent}
        def former(n,m):
            return wallet.sign_message(f.crypto, obsolete[n], m)
        pre = f.chain.state[fa.FIELD]
        self.refuse(act(panel.HOLD), "petition")
        self.refuse(dict(self.record("petition",sender="worker"),signatures={}), "signature|missing|possession")
        t.seal(self.record("petition",sender="worker"))
        self.refuse(self.record("petition",sender="worker"), "duplicate")
        self.refuse(act(panel.HOLD), "identity")
        self.refuse(self.record("finding",identity=f.founder,independent=False,finding="same-holder"), "independent")
        finding = self.record("finding",identity=f.founder,independent=True,finding="same-holder")
        weak = deepcopy(finding)
        weak["approvals"].popitem()
        self.refuse(weak, "panel quorum")
        t.seal(finding)
        self.assertEqual(pre,f.chain.state[fa.FIELD])
        losses = act(panel.HOLD)["body"]["payload"]["losses"]
        losses["governors"]["governor-0"] = "silence"
        self.refuse(act(panel.HOLD,losses=losses), "permanent")
        self.refuse(act(panel.HOLD,exhausted=False), "eligibility")
        for group in panel.BODIES:
            weak = act(panel.HOLD)
            weak["approvals"][group].popitem()
            self.refuse(weak, "panel quorum")
        short = t.seal(act(panel.HOLD),commit=False)
        short["certificate"].popitem()
        before = f.chain.state_commitment()
        with self.assertRaises(ledger.LedgerError):
            f.chain.commit(short)
        self.assertEqual(f.chain.state_commitment(), before)
        t.seal(act(panel.HOLD))
        self.assertEqual(h.pending(r.LOSS)["start"], 14)
        for i,slot in enumerate(r.SLOTS):
            self.refuse(act(panel.NOTICE,appointment=["governor-3","next-reviewers"]), "first enrolled")
            t.seal(act(panel.NOTICE))
            self.refuse(act(panel.INSTALL), "full notice")
            if not i:
                h.judge(r.LOSS,[self.key])
            t.now = h.pending(r.LOSS)["earliest"] + 6
            self.refuse(act(panel.INSTALL,uncontested=False), "eligibility")
            for field in ("owners","operators","hearing","appeal","possession"):
                weak = act(panel.INSTALL)
                weak["proof"][field].popitem()
                self.refuse(weak, "signature|missing|possession|quorum")
            h.restart()
            t.seal(act(panel.INSTALL))
            self.assertEqual(t.current()["repaired"], list(r.SLOTS[:i+1]))
            self.assertEqual(f.chain.state[fa.FIELD]["generation"], 1)
        self.assertEqual(t.current()["vacancies"], ["governor-3"])
        self.assertEqual(t.current()["absent_reviewers"], ["reader-b"])
        f.governors = tuple("next-"+n for n in r.SLOTS[:3]) + ("governor-3",)
        t.seal(h.decision(r.LOSS,[self.key]))
        renewal = recovery.RecoveryRenewal()
        renewal.trial,renewal.f = t,f
        self.refuse(renewal.recover(witness="arl"), "signature")
        self.refuse(renewal.recover(omit="recipient"), "signature|possession")
        self.refuse(renewal.recover(change={"mode":"succession"}), "consumed recovery scope")
        t.seal(renewal.recover())
        restored = f.chain.state[fa.FIELD]
        self.assertEqual((restored["identity"], restored["generation"]), (f.founder,2))
        self.assertEqual(stable["accounts"],f.chain.state["accounts"])
        for name in ("vetoes","suspended","reserve_mandates"):
            self.assertEqual(stable[fa.FIELD][name],restored[name])
        self.assertFalse(t.current()["coverage_gap"])
        if split:
            self.request_replacements(dest)
        new = self.incoming["founder"] if split else self.fresh("replacement", 2)
        weak = self.record("wallet",replacement=new)
        weak["proof"]["custody"].popitem()
        self.refuse(weak, "quorum")
        old = dict(stable["accounts"]["founder"]["policy"],version=2)
        if not split:
            self.refuse(self.record("wallet",replacement=old), "fresh")
        t.seal(self.record("wallet",replacement=new))
        prior = f.chain.transaction(fa.KIND,f.founder,dict(decision="resume"))
        self.refuse(ledger.envelope(prior,former(f.founder,fa.message(prior))), "signature")
        if not split:
            f.keys["founder"] = f.keys.pop("replacement")
        f.keys[f.founder] = f.keys["ar"]
        t.seal(f.control(dict(decision="resume")))
        for role in RESERVES:
            self.custody(role, "recover", "backup-"+role, "fresh-"+role, 2)
        h.restart()
        for role in (*RESERVES, "founder"):
            for field in ("policy","recovery"):
                if field in stable["accounts"][role]:
                    with self.assertRaisesRegex(ledger.LedgerError, "retired TEST credential"):
                        f.chain._ensure_distinct_keys(f.chain.state, stable["accounts"][role][field])
        print("PASS no re-enrollment of 5 obsolete spending and 4 consumed recovery policies")
        for role in RESERVES:
            self.custody(role, "set_recovery", role, "renewed-"+role, 2)
        # Restore a further independent owner recovery credential after personal rekey.
        fresh = self.renewals["founder"] if split else self.fresh("renewed-founder", 2)
        owner = f.chain.transaction("set_recovery","founder",dict(policy=fresh),valid_for=1)
        t.seal(ledger.envelope(owner, f.sign("founder",ledger.tx_message(owner)),
                               f.sign("renewed-founder",ledger.proof_message(owner))))
        def forbidden_debit(body):
            # The new hosts will not sign a vetoed or excessive request.
            # Exercise the priority of the mandate checks with fresh G votes.
            if split:
                return ledger.envelope(body, approvals=f.approvals(ledger.tx_message(body)))
            return f.spending_envelope(body)

        for role in RESERVES:
            p = f.payment(source=role,payee=PAYEE[role],valid_for=2)
            m = ledger.tx_message(p)
            self.refuse(ledger.envelope(p,former(role,m),approvals=f.approvals(m)), "signature")
            self.refuse(ledger.envelope(p,f.sign("backup-"+role,m),approvals=f.approvals(m)), "signature")
            self.refuse(f.spending_envelope(p,committee=False), "distinct governor approvals")
            self.refuse(forbidden_debit(f.payment(source=role,payee="payee-1")), "veto")
            self.refuse(forbidden_debit(f.payment(source=role,payee=PAYEE[role],amount=101)), "ceiling")
            tx = f.spending_envelope(p)
            for removed in ("governor-0", "governor-3"):
                weak = deepcopy(tx)
                weak["approvals"].popitem()
                weak["approvals"][removed] = former(removed,m)
                self.refuse(weak, "governor|vacant|member")
            t.seal(tx)
            self.refuse(tx, "ceiling|nonce")
            self.refuse(forbidden_debit(f.payment(source=role,payee=PAYEE[role])), "ceiling")
        personal = f.spending_envelope(f.payment(source="founder",amount=1,valid_for=2),committee=False)
        m = ledger.tx_message(personal["body"])
        self.refuse(dict(personal,signatures=former("founder",m)), "signature")
        self.refuse(dict(personal,signatures=f.sign(f.founder,m)), "signature")
        t.seal(personal)
        self.refuse(personal, "nonce")
        self.assertEqual(f.chain.height, 51)
        t.seal(self.record("stop",archive=f.chain.tip,reconciliation=f.chain.state_commitment()))
        h.restart()
        self.assertEqual(f.chain.height,52)
        if split:
            dest = dest / "final"
            dest.mkdir()
        for i,record in enumerate([f.genesis, *f.blocks]):
            (dest / (f"block-{i:03}.json" if i else "origin.json")).write_bytes(codec.canonical(record))
        head = dict(height=f.chain.height,origin=f.chain.chain_id,tip=f.chain.tip,state=f.chain.state_commitment(),
                    host=installed_host(),profile=r.PROFILE,refusals=self.refusals)
        data = codec.canonical(head)
        (dest / "head.json").write_bytes(data)
        print("CERTIFIED", data.decode(), "SHA256", sha256(data).hexdigest())


if __name__ == "__main__":
    experiment = Experiment("test_restore")
    experiment.setUp()
    experiment.run_history(Path(sys.argv[1]), sys.argv[2] == "split")
