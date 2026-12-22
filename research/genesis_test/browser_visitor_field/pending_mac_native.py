"""Native Mac-side pending context; consumes only public proof/role data.

Caller uses the authenticated stock #295 interpreter, existing pinned
reconcile_guest/field_driver sources, original public review, and prior
read-only observation. No AWS, vault, signer, or original disk access.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

if sys.flags.isolated:
    # This module is also imported directly by the reviewed Mac controller.
    from pinned_stock_bootstrap import attach_stock_baseline
    attach_stock_baseline()

from pending_eice_operator import ACTION,digest,exact,inspect_plan,need,pin,SEATS
from pending_recovery_guest import private,regular,decode
from pending_courier_io import h,receive_h2,request_h3

def pinned_authority(expected_raw_sha,plan):
    need(pin(expected_raw_sha),"missing-independent-Founder-approval-pin")
    def verify(raw):
        need(h(raw)==expected_raw_sha,"external-Founder-approval-bytes-changed")
        a=exact(decode(raw),("plan_sha","approval","not_before","expires","decision"),"wrong-Founder-approval-shape")
        need(a["plan_sha"]==digest(plan) and digest(a["approval"])==digest(ACTION)
             and a["not_before"]==plan["not_before"] and a["expires"]==plan["latest_stop"]
             and pin(a["decision"]),"externally-authorized-scope-differs")
        return a
    return verify

def exact_current_report_pin(plan,scope,reports):
    from pending_two_phase import H
    need(set(reports)=={"scope","seats"} and reports["scope"]==H(scope)
         and set(reports["seats"])==set(SEATS),"independent-report-cohort-incomplete")
    for n in SEATS:
        row=reports["seats"][n];seat=plan["seats"][n]
        need(row=={"device":seat["volume"],"report":{
             "schema":"community-00001-pending-round-preflight/1","seat":n,"id":plan["pending"],
             "parent":plan["parent"],"binding":seat["binding"],"queue":"one-exact-id",
             "journal":"existing-bound-predecision","commitment":seat["journal"],"resubmit_authorized":False}},
             "exact-original-report-differs-from-reviewed-readback")
    return H(reports)

class NativeContext:
    """Make the existing authenticated native path callable by #318."""
    def __init__(self,*,kit,stock_sources,stock_source_pins,prerequisites,controller_dir,
                 review_sha,observation_sha,guest_stop,clock):
        from exact_id_evidence import CAP,read,reference
        self.CAP,self.read=CAP,read
        self.kit=Path(kit).resolve(strict=True)
        need(Path(sys.executable).resolve()==self.kit/"python/bin/python3.12" and
             sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
             "use-pinned-original-stock-interpreter")
        need(h((self.kit/"MANIFEST.json").read_bytes())==
             "37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626","original-kit-manifest-mismatch")
        ds=private(stock_sources)
        need(set(stock_source_pins)=={p.name for p in ds.iterdir()}
             and {"reconcile_guest.py","field_driver.py","commission.py"}<=set(stock_source_pins),
             "stock-source-inventory-not-exact")
        for n,x in stock_source_pins.items():
            p=ds/n
            need(Path(n).name==n and pin(x) and not p.is_symlink() and p.is_file() and h(p.read_bytes())==x,
                 "stock-source-bytes-not-exact")
        sys.path.insert(0,str(ds))
        import reconcile_guest
        self.stock=reconcile_guest.load_stock(self.kit)
        from field_driver import read_review
        from cryptogenesis import history
        from cryptogenesis.codec import canonical,loads
        from cryptogenesis.submission import transaction_id
        from qualification.unified_rules import StandardNativeLedger
        from qualification.unified_network import verify_certified
        from h2_restore_readback import _checkpoint,verify_h2
        self.history,self.canonical,self.loads=history,canonical,loads
        self.verify_certified,self.txid,self.cp,self.verify_h2=verify_certified,transaction_id,_checkpoint,verify_h2
        self.stage,self.controller=private(prerequisites),private(controller_dir)
        need(type(guest_stop) is int,"preverified-guest-stop-required")
        self.guest_stop,self.clock=guest_stop,clock
        review=self.stage/"review.zip"
        need(pin(review_sha) and not review.is_symlink() and h(review.read_bytes())==review_sha,"original-review-pin-not-exact")
        m,g,wp,roster=read_review(review)
        self.profile=self.stock["commission"](roster)
        self.roster=roster
        need(m["runtime"]==reconcile_guest.RUNTIME and self.profile["genesis"]==g and self.profile["policy"]==wp
             and m["chain_id"]==self.profile["chain"] and m["witness_policy_pin"]==self.profile["pin"],
             "original-stock-review-semantics-differ")
        self.runtime=m["runtime"]
        self.policy,self.wp,self.backend=wp,self.profile["pin"],self.stock["c"]
        self.plan=loads(read(self.stage/"plan.json",65536,observation_sha))
        need(self.plan["h3"] is None and self.plan["renewed_sha256"] is None,"pin-the-one-persisted-H2-floor")
        self.pins=self.plan["h2_pins"]
        self.one=read(self.stage/"h1-seal.json",CAP,self.pins["h1_raw_sha256"])
        self.two=read(self.stage/"h2-seal.json",CAP,self.pins["h2_raw_sha256"])
        self.old=read(self.stage/"retained.json",CAP,self.pins["h2_retained_sha256"])
        self.reference=reference(self.profile,roster,self.plan,observation_sha,self.one,self.two,self.old,
                                 crypto=self.backend)
        need(self.reference["bindings"]==m["seat_bindings"],"original-seat-bindings-not-exact")
        genesis=StandardNativeLedger(g,self.backend)
        first=verify_certified(genesis,loads(self.one,max_bytes=genesis.round_envelope_budget))
        self.h2seal=loads(self.two,max_bytes=first.round_envelope_budget)
        self.h2=verify_certified(first,self.h2seal)
        seal_sha=h(canonical(self.h2seal,max_bytes=self.h2.round_envelope_budget))
        self.retained=self.cp(loads(self.old,max_bytes=CAP),self.pins["h2_previous_txid"],seal_sha)
        self.fresh_anchor=None
    def _plan(self,p):
        inspect_plan(p)
        need(p["runtime"]==self.runtime and p["pending"]==self.plan["query_id"] and p["parent"]==self.h2.tip
             and self.guest_stop<=p["latest_stop"] and
             {n:p["seats"][n]["binding"] for n in SEATS}==self.reference["bindings"],
             "exact-native-plan-binding-differs")
    def _renewal(self,raw):
        status=self.verify_h2(self.profile["genesis"],self.policy,self.backend,self.pins,
                             self.one,self.two,self.old,raw,h(raw),now=int(self.clock()))
        current=self.loads(raw,max_bytes=self.CAP)
        need(status["height"]==2 and status["tip"]==self.h2.tip and status["witnesses"]==2
             and len(self.retained["approvals"])==2,"fresh-native-H2-proof-not-exact")
        before,_=self.history.authenticate(self.policy,self.wp,self.retained,
                    at_unix=self.retained["statement"]["issued_at"],minimum_height=2,backend=self.backend)
        after,keys=self.history.authenticate(self.policy,self.wp,current,at_unix=int(self.clock()),
                    previous=before,minimum_height=2,backend=self.backend)
        self.history._observes_history(keys,after)(self.h2,self.h2seal["native_block"])
        need(after["block_id"]==self.h2.tip and after["state_root"]==self.h2.state_commitment(),
             "fresh-native-H2-anchor-not-exact")
        return current,after
    def receive_h2(self,root,plan,window):
        self._plan(plan)
        def verify(o):
            cp,a=self._renewal(self.canonical(o["checkpoint"])+b"\n")
            need(self.history.assemble(o["witness_fragments"])==cp,
                 "Ubuntu-H2-fragments-not-exact-checkpoint")
        return receive_h2(root,plan,self.canonical,verify,window)
    def validated_context(self,plan,bare_h2):
        self._plan(plan)
        from pending_two_phase import H
        cp,anchor=self._renewal(bare_h2)
        # Guest must stop before the verified native witness or the
        # existing independently read-back AWS guest boundary, whichever first.
        stop=min(self.guest_stop,cp["statement"]["valid_until"]-1)
        need(int(self.clock())<stop,"no-remaining-native-restore-time")
        self.fresh_anchor=anchor
        scope=dict(run=plan["run"],runtime=plan["runtime"],id=plan["pending"],h2_tip=plan["parent"],
                   devices={n:plan["seats"][n]["volume"] for n in SEATS},bindings=self.reference["bindings"],
                   stop=stop,retained=H(self.retained),renewed=H(cp))
        return dict(scope=scope,scope_pin=H(scope),controller_dir=self.controller,head=self.h2,
                    previous_seal=self.h2seal,history_policy=self.policy,witness_pin=self.wp,
                    retained=self.retained,renewed=cp,backend=self.backend,roster=self.roster)
    def conditional_h3(self,root,plan,scope,seal,next_ledger,window):
        self._plan(plan)
        need(self.fresh_anchor is not None and scope["h2_tip"]==self.h2.tip and scope["id"]==plan["pending"],
             "missing-fresh-H2-in-conditional-witness")
        def verify(o):
            checkpoint=o["checkpoint"]
            need(self.history.assemble(o["witness_fragments"])==checkpoint,"Ubuntu-H3-fragments-not-exact-checkpoint")
            anchor,keys=self.history.authenticate(self.policy,self.wp,checkpoint,at_unix=int(self.clock()),
                 previous=self.fresh_anchor,minimum_height=3,backend=self.backend)
            ledger=self.verify_certified(self.h2,seal,witness_keys=keys)
            self.history._observes_history(keys,anchor)(ledger,seal["native_block"])
            need(ledger.height==anchor["height"]==3 and ledger.tip==anchor["block_id"]==next_ledger.tip
                 and ledger.state_commitment()==anchor["state_root"]==next_ledger.state_commitment()
                 and sum(x["balance"] for x in ledger.state["accounts"].values())==10000,
                 "conditional-H3-proof-not-the-exact-native-seal")
        return request_h3(root,plan,seal,self.h2,self.canonical,self.txid,self.verify_certified,verify,window)
