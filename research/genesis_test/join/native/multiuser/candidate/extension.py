"""Private qualification worker commands only. Append after the pinned port and field modules.
No key export, transaction endpoint or changes to the native ledger or validator.
"""
from cryptogenesis import profile_progression as stages, state_pages
from cryptogenesis.codec import digest as dual
from sovereign_compute import native, native_sdk, omega_protocol, omega_commerce, omega_meter

RELEASE = "e555d866a85fbebf918fcf0761ec62bbf0dba388"
WORK = "join-qualification"
PARTIES = {"sponsor", "alice", "bob", "recipient"}
STEPS = {"job_commission":"sponsor","job_submit":"alice","job_review":"bob",
         "job_accept":"sponsor","job_settle":"alice"}

def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)

def assess(history_input):
    # A small useful output. Verify every covered receipt before computing totals.
    data = history_input["history"]
    pin = history_input["anchor"]
    ensure(pin["chain"] == data["chain"] and pin["pin"] == data["pin"] and
           digest(data["checkpoints"][0]) == pin["head"], "assignment has wrong bootstrap")
    verified = replay(data,False)
    ensure(verified["tip"] == history_input["tip"] and
           verified["rows"][0]["receipt"]["block_hash"] == pin["tip"], "assignment tip mismatch")
    spec = dict(chain=pin["chain"], root=history_input["root"], tip=verified["tip"],
                task="reconcile visitor grants, transfers and all ledger fees through the pinned tip")
    txs = [t["body"] for s in data["seals"] for t in s["native_block"]["body"]["transactions"]]
    grants = [t["payload"]["account"] for t in txs if t["kind"]=="sponsor_account"]
    ensure(len(set(grants))==len(grants), "repeated grant")
    result = dict(grants=len(grants),sent=sum(t["payload"]["amount"] for t in txs
                  if t["kind"]=="transfer" and t["actor"].startswith("guest-")),
                  fees=sum(r["fees"] for r in verified["rows"]),blocks=len(verified["rows"]))
    a=dual("join-check-spec-1",spec)
    b=dual("join-check-result-1",[a,result])
    return dict(spec=a,evidence=b,verdict=dual("join-review-1",[a,b,True]),report=result)

class Party:
    def __init__(self,name):
        ensure(name in PARTIES,"unrecognized TEST role")
        self.name=name
        self.keys=fresh()
        self.last=None
        self.assignment=None
    def install(self,profile):
        ensure(self.last is None,"already bound")
        self.current=StandardNativeLedger(profile["genesis"],c)
        ensure(self.current.chain_id==profile["chain"] and
               self.current.state["accounts"][self.name]["policy"]==policy(self.keys),"wrong policy")
        self.last=self.current.tip
        return self.last
    def receive(self,seal):
        self.current=verify_certified(self.current,seal)
        self.last=self.current.tip
        return self.last
    def payment(self,to,amount):
        tx=self.current.transaction("transfer",self.name,dict(to=to,amount=amount))
        return ledger.envelope(tx,wallet.sign_message(c,self.keys,ledger.tx_message(tx)))
    def operation(self,action):
        ensure(self.name==STEPS[action],"wrong role")
        terms=dict(job=WORK)
        a=self.assignment
        if action=="job_commission":
            terms.update(worker="alice",reviewer="bob",arbiter="recipient",amount=40,
                         expires=self.current.height+24,spec=a["spec"])
        if action in ("job_submit","job_review","job_accept"):
            terms.update(spec=a["spec"],evidence=a["evidence"])
        if action in ("job_review","job_accept"):
            terms.update(verdict=a["verdict"])
        if action=="job_review":
            terms.update(approve=True)
        offer=native_sdk.proposal(self.current,self.name,action,terms)
        pay=native_sdk.read_proposal(self.current,self.name,offer)
        tx=self.current.transaction("compute",self.name,pay,valid_for=1)
        result=native_sdk.simulate(self.current,tx)
        ensure(result["execution"]["status"]=="committed","unsuccessful preview")
        return ledger.envelope(tx,wallet.sign_message(c,self.keys,ledger.tx_message(tx)))

class Council(LabWallet):
    def __init__(self,members,public):
        ensure(set(public)==PARTIES,"incomplete policy list")
        self.keys={n:fresh() for n in [*GOV,"fees",*stages.STAGES]}
        owners={**public,"fees":policy(self.keys["fees"])}
        cfg=dict(profile=native.STRICT_PROFILE,base_fee=3,fuel_price=1,compile_byte_fee=1,
                 omega_assets=omega_protocol.PROFILE,omega_commerce=omega_commerce.PROFILE,
                 omega_usage=omega_meter.PROFILE,
                 batch=dict(actions=4,bytes=ledger.MAX_NATIVE_BATCH_BYTES,fuel=native.MAX_FUEL,collect_ms=0),
                 storage=dict(pages=state_pages.APP_PAGE_ENVELOPE,reserved_bytes=state_pages.APP_BYTE_ENVELOPE))
        self.genesis=ledger.make_genesis({n:dict(balance=b,policy=owners[n]) for n,b in FUNDS.items()},
            {n:members[n] for n in SEATS},name="JOIN staged valueless TEST",
            pq_only=True,validator_replacement=True,native_rounds=True,sustained_rounds=True,
            governors={n:policy(self.keys[n]) for n in GOV},
            native_asset=dict(symbol="TEST",decimals=0),
            native_fees=dict(collector="fees",transfer=9,registration=14),
            native_compute=cfg,valueless_profile_progression={s:policy(self.keys[s]) for s in stages.STAGES})
        self.current=StandardNativeLedger(self.genesis,c)
        self.wp,self.wk=history_renewal._fixture_policy(self.current.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)
    def stage(self,name,review):
        ch=self.current
        payload=dict(stage=name,release=RELEASE,evidence=dual("join-test-review-1",review),
                     parent=ch.tip,state_root=ch.state_commitment())
        tx=ch.transaction("advance_profile","governance",payload,valid_for=1)
        ch.governance_requirements(tx)
        proof=wallet.sign_message(c,self.keys[name],ledger.proof_message(tx))
        return self.approve(tx,proof)
    def status(self):
        ch=self.current
        return dict(height=ch.height,governance=ch.state["governance_nonce"],
                    stages=[v["stage"] for v in ch.state[stages.HISTORY]],
                    compute=ch.compute_config() is not None,
                    job=ch.state.get("compute",{}).get("jobs",{}).get(WORK),tip=ch.tip)
    def reject(self,envelope):
        return refused(lambda:certified_time.preview_at_head(self.current,[envelope]))

original_dispatch=dispatch
def dispatch(op,*args):
    global actor
    if op=="party" and actor is None:
        actor=Party(*args)
        return policy(actor.keys)
    if op=="council" and actor is None:
        actor=Council(*args)
        return actor.profile()
    if op=="seat" and actor is None and args==("seat-f",):
        actor=Seat(*args)
        return policy(actor.keys)
    if isinstance(actor,Party):
        if op=="assess":
            actor.assignment=assess(*args)
            return actor.assignment
        if op in ("install","receive","operation","payment"):
            return getattr(actor,op)(*args)
    if isinstance(actor,Council) and op in ("status","reject","stage"):
        return getattr(actor,op)(*args)
    return original_dispatch(op,*args)
