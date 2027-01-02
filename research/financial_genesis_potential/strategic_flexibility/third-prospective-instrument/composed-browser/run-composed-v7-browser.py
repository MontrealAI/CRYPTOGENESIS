"""Bounded fresh valueless prospective profile: one origin, no live transport or authority claim."""
from pathlib import Path
import sys,argparse,json,hashlib
from copy import deepcopy
p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);args=p.parse_args()
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE/'source'))
from cryptogenesis import ledger as L,wallet,sdk,strategic_composed_research as S,evolution_registry as R,evolution_constitution as C,evolution_archive as A
from cryptogenesis.codec import digest
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
from sovereign_compute import native,omega_campaign as O,evm,prague,prague_resources as P,prague_resource_execution as X,prague_temporal_intent as T,prague_temporal_execution as U,prague_state_intent as SI,prague_state_execution as W,capacity_v6_intent as V,capacity_policy_v6 as pol,capacity_v7_renewal as Y,native_sdk as N
from cryptogenesis.submission import transaction_id
F="strategy";PERSONAL="personal";OP="executor";PAYER="fixture-payer";PAYEE="fixture-recipient";USER="fixture-wallet";FEES="fee-collector";OTHER="fixture-counterparty"
REV=[f"review-{i}" for i in range(4)]
CAND=[f"candidate-{i}" for i in range(4)]
VAL=tuple(f"validator-{i}" for i in range(4));CAPREV={k:"capreview-"+k for k in R.BASE}
ANCHOR=1800000000
c=StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3")
names=[F,PERSONAL,OP,PAYER,PAYEE,USER,FEES,OTHER,*REV,*CAND,*VAL,*CAPREV.values()]
keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in names}
policy=lambda n:L.make_policy(keys[n].values())
def signs(n,msg):return {k:wallet.sign_message(c,keys[k],msg) for k in n}
accounts={n:dict(balance=0,policy=policy(n)) for n in [F,PERSONAL,OP,PAYER,PAYEE,FEES,OTHER,*REV]}
accounts[PERSONAL]["balance"]=S.OPEN
# Generic TEST fixtures only, no address or real plan disclosed.
accounts[PAYER]["balance"]=10**8
g=L.make_genesis(accounts,{v:policy(v) for v in VAL},"Composed prospective valueless exercise",
    pq_only=True,validator_replacement=True,native_rounds=True,sustained_rounds=True,
    native_asset={"symbol":"TEST","decimals":9},native_fees={"collector":FEES,"transfer":1,"registration":1})
O.policies(g)
source=S.BASE;ev=digest("composed-capability-synthetic-evidence",source)
g[R.FIELD]={"constitution":C.pin(),"active":{k:R.descriptor(v,source,ev,ev,ev) for k,v in R.BASE.items()},
            "reviewers":{k:policy(n) for k,n in CAPREV.items()},"history":A.PROFILE}
g["certified_time"]={"anchor":ANCHOR,"max_clock_error":2,"max_staleness":20}
opening=[dict(lot="fixture-opening",purpose="ECOSYSTEM",recipient=PAYER,atoms=10**8,
 justification="reviewed-opening-TEST-only",evidence=digest("fixture-opening-qualification",ev))]
inst=S.opening_record(g,founder=F,personal=PERSONAL,operator=OP,reviewers=REV,candidates=CAND,
    candidate_policies={n:policy(n) for n in CAND},through=60,opening=opening)
g[S.FIELD]={"instrument":inst,"signatures":signs([F,PERSONAL,OP,PAYER,*REV[:3],*VAL],S.prior_message(inst))}
failures=[];events=[]
def check(v,m):
 if not v:raise AssertionError(m)
def refused(fn,label,expected=None):
 try:fn()
 except (ValueError,L.LedgerError) as e:
  if expected:check(expected in str(e),(label,str(e)))
  failures.append(label);return
 raise AssertionError("unexpected acceptance "+label)
bad=deepcopy(g);bad[S.FIELD]["signatures"].pop(PERSONAL)
refused(lambda:StandardNativeLedger(bad,c),"opening-personal-consent-required")
bad=deepcopy(g);bad[S.FIELD]["instrument"]["terms"]["third_proposal"]="changed"
refused(lambda:StandardNativeLedger(bad,c),"exact-third-instrument-required")
bad=deepcopy(g);bad["potential_research"]={}
refused(lambda:StandardNativeLedger(bad,c),"dual monetary profiles refused")
f=SealingFixture(StandardNativeLedger(g,c),VAL,keys)
def include(tx,label):
 f.include(tx,timestamp=ANCHOR+f.ledger.height+1 if f.ledger.requires_certified_time else None)
 l=f.ledger;m=l.state[S.FIELD]
 check(l.state["accounts"][PERSONAL]["balance"]==S.OPEN,"personal custody unchanged")
 check(int(sdk.native_supply(l)["total"])==S.OPEN+sum(m["issued"].values()),"aggregate native circulation")
 events.append(dict(height=l.height,kind=label))
def deny(tx,label,expected=None):
 old=f.ledger.state_commitment()
 refused(lambda:f.ledger.prepare_block([tx],timestamp=ANCHOR+f.ledger.height+1 if f.ledger.requires_certified_time else None),label,expected)
 check(old==f.ledger.state_commitment(),"rejected state changed")
def packet(action,data,roles=()):
 l=f.ledger;b=l.transaction(S.KIND,OP,dict(action=action,parent=l.tip,height=l.height+1,input=data),valid_for=1)
 msg=L.tx_message(b);return L.envelope(b,signs([OP],msg)[OP],approvals=signs(roles,msg))
def act(a,d,roles=()):include(packet(a,d,roles),a)
def terms(lot,gross):
 net=gross-min(gross,f.ledger.state["accounts"][PAYER]["balance"])
 return dict(lot=lot,purpose="FRONTIER",recipient=PAYEE,payer=PAYER,gross=gross,max_residual=net,
             evidence=digest("fixture-economic-evidence",lot),menu=[dict(id="zero",atoms=0,lower=1,upper=2),dict(id="winner",atoms=net,lower=5,upper=6)] if net else [dict(id="zero",atoms=0,lower=5,upper=6)])
def ordinary(kind,actor,payload,proof={}):
 b=f.ledger.transaction(kind,actor,payload,valid_for=1)
 return L.envelope(b,signs([actor],L.tx_message(b))[actor],proof=proof)
def sponsorship(new,amount):
 b=f.ledger.transaction("sponsor_account",PAYER,dict(account=new,amount=amount,policy=policy(new)),valid_for=1)
 proof=signs([new],L.proof_message(b))[new]
 return L.envelope(b,signs([PAYER],L.tx_message(b))[PAYER],proof=proof)
# Ordinary native participation on same origin before first G. Signed sponsor + possession.
include(sponsorship(USER,10**7),"ordinary native enrollment")
deny(sponsorship(CAND[3],1),"pending-governor-key-refused")
# Native owner transfer from participant independent of constitutional approvals.
include(ordinary("transfer",USER,dict(to=OTHER,amount=100)),"ordinary participant transfer")
# Separately authentic strategy and actual scoped funding; no money on measure.
g0=[F,PAYEE,PAYER,*REV[:3]]
t=terms("fixture-benchmark",f.ledger.state["accounts"][PAYER]["balance"]+512)
act("reserve",t,g0)
act("earn",dict(lot=t["lot"],proof=S.N.measure()["proof"]),[PAYEE,*REV[:3]])
before=sdk.native_supply(f.ledger)
act("measure",S.N.measure(),REV[:3]);check(before==sdk.native_supply(f.ledger),"progress must not create money")
# Voluntary optional request above cap refused absent separate ordinary reapproval.
optional=terms("fixture-optional",64)
deny(packet("reserve",optional,g0),"optional-standdown","prospective optional ceiling")
# Actual first G constituting three of declared four with full threshold of three.
for x in CAND[:3]:act("appoint",dict(candidate=x),[F,x,*REV[:3]])
deny(packet("constitute",dict(roster=CAND[:3]),[F,*CAND[:2],*REV[:3]]),"missing-first-G-quorum")
act("constitute",dict(roster=CAND[:3]),[F,*CAND[:3],*REV[:3]])
check(set(f.ledger.state["governors"])==set(CAND[:3]),"actual native governors not established")
deny(packet("appoint",dict(candidate=CAND[3]),[F,CAND[3],*REV[:3]]),"retired-B-no-revival")
# Earned claim retains exact pre-existing permission across B retirement.
claim=f.ledger.state[S.FIELD]["claims"]["fixture-benchmark"]
act("settle",dict(lot="fixture-benchmark",proof=claim["instruction"]))
g1=[*g0,*CAND[:3]]
deny(packet("optional-reapproval",dict(order=optional,basis="ordinary-procurement-fallback-TEST-only"),g0),"founder-alone-no-approval")
before=sdk.native_supply(f.ledger)
act("optional-reapproval",dict(order=optional,basis="ordinary-procurement-fallback-TEST-only"),g1)
check(before==sdk.native_supply(f.ledger),"fallback must not create money")
act("reserve",optional,g1);act("earn",dict(lot="fixture-optional",proof=digest("fictional-service-proof",ev)),[PAYEE,*REV[:3]])
act("settle",dict(lot="fixture-optional",proof=f.ledger.state[S.FIELD]["claims"]["fixture-optional"]["instruction"]))
# Direct award under existing-resource precedence, not service fiction.
amount=16
award=dict(lot="fixture-strategic",purpose="ECOSYSTEM",recipient=OTHER,payer=PAYEE,gross=amount,max_residual=0,evidence=digest("fictional-strategic-evidence",ev),basis="independently-justified-discretionary-TEST-award",necessity=digest("fictional-necessity",ev))
act("award",award,[F,OTHER,PAYEE,*REV[:3],*CAND[:3]])
check(f.ledger.state[S.FIELD]["awards"]["fixture-strategic"]["net"]==0,"existing resources must precede issuance")
# One actual capability transition requires exact prior Founder+G review AND
# fresh ordinary native G+different component reviewer; no generic fallback.
def motion(desc,admit=True):
 l=f.ledger;prior=R.active(l.state,"evm")
 terms={"component":"evm","successor":desc,"previous":digest("evolution-capability-v1",prior),"constitution":C.pin()}
 def tx():
    l=f.ledger;b=l.transaction(R.KIND,"governance",dict(terms,parent=l.tip,state_root=l.state_commitment(),height=l.height+1),valid_for=1)
    return L.envelope(b,approvals=signs(CAND[:3],L.tx_message(b)),proof=signs([CAPREV["evm"]],L.proof_message(b))[CAPREV["evm"]])
 deny(tx(),"no-F-capability-review","missing exact current Founder capability review")
 act("capability-review",dict(terms=terms),[F,*REV[:3],*CAND[:3]])
 pkt=tx();bad=dict(pkt,approvals=signs(VAL[:3],L.tx_message(pkt["body"])))
 deny(bad,"validator-not-governor")
 include(pkt,"native capability activation "+desc["implementation"])
for profile,spec in ((evm.PROFILE,evm.specification()),(prague.PROFILE,prague.specification()),(P.PROFILE,X.specification()),(T.PROFILE,U.specification()),(SI.PROFILE,W.specification())):
 motion(R.descriptor(profile,source,prague.dependencies(),spec,ev))
# Bounded v6 explicit measured policy admission at next post-review height; no fake field metrics.
prior=R.active(f.ledger.state,"evm")
t=dict.fromkeys(pol.DIMS,0);t.update(gas=3000000,wire_bytes=90000,calldata_bytes=49152,account_reads=128,account_writes=24,slot_reads=512,slot_writes=256,state_reply_bytes=200000,log_bytes=8192,return_bytes=16384,storage_growth_bytes=200000,runtime_code_bytes=24576)
b=dict(t,gas=5000000,wire_bytes=170000)
e=dict(schema="capacity-measurement-v1",mode=pol.NATIVE,source_commit=source,measurement_sha256=hashlib.sha256(b"synthetic capacity declaration only").hexdigest(),tx_qualified=t.copy(),block_qualified=b.copy())
p0=dict(schema=pol.PROFILE,mode=pol.NATIVE,source_commit=source,predecessor=pol.commitment(prior),activation_height=f.ledger.height+2,evidence=pol.commitment(e),tx=t,block=b,rates=dict.fromkeys(pol.DIMS,1),base_fee=3)
reservation=dict(policy=p0,measurement=e,overhead=dict(pol.zeros(),wire_bytes=40000))
motion(R.descriptor(V.PROFILE,source,prague.dependencies(),V.specification(reservation),digest("capacity-v6-measurement",e),reservation=reservation))
# Native account that was enrolled before first G executes measured metered EVM creation on same origin.
def init(runtime):
 n=len(runtime)//2
 return f"60{n:02x}600c60003960{n:02x}6000f3"+runtime
l=f.ledger
data=dict(gas=3000000,data=init("600160005260206000f3"),value=0,reservation=t)
# Use admitted native SDK to build exact envelope.
payload=N.proposal(l,USER,"evm_create",data)["payload"]
tx=ordinary("compute",USER,payload)
include(tx,"native measured capacity creation")
receipt=N.verify_record_proof(N.record_proof(f.ledger,"receipts",transaction_id(tx)),f.ledger.state_commitment(),"receipts",transaction_id(tx))
check(receipt.get("capacity_meter") is not None,"missing capacity meter")
# Renew from exact active authenticated v6 descriptor through separate F/G review.
old_tx=transaction_id(tx)
old_receipt=deepcopy(receipt)
old_root=f.ledger.state_commitment()
old_proof=N.record_proof(f.ledger,"receipts",old_tx)
prior=R.active(f.ledger.state,"evm")
e2=deepcopy(e);e2["measurement_sha256"]=hashlib.sha256(b"synthetic renewal capacity declaration only").hexdigest()
p1=deepcopy(p0)
p1.update(predecessor=pol.commitment(prior),activation_height=f.ledger.height+2,evidence=pol.commitment(e2),base_fee=5)
res1=dict(policy=p1,measurement=e2,overhead=deepcopy(reservation["overhead"]),first_activation=Y.first_activation(prior))
motion(R.descriptor(Y.PROFILE,source,prague.dependencies(),Y.specification(res1),digest("capacity-v6-measurement",e2),reservation=res1))
check(Y.active(f.ledger.state),"v7 not active")
# Historical policy must still exist for the old certified receipt.
check(Y.identity(prior) in f.ledger.state[R.FIELD][Y.HISTORY],"old receipt policy missing")
new_old=N.verify_record_proof(N.record_proof(f.ledger,"receipts",old_tx),f.ledger.state_commitment(),"receipts",old_tx)
check(old_receipt==new_old,"historical receipt changed on activation")
check(N.verify_record_proof(old_proof,old_root,"receipts",old_tx)==new_old,"prior receipt proof changed")
# Execute a second actual capacity-metered native receipt under the renewed policy.
payload=N.proposal(f.ledger,USER,"evm_create",data)["payload"]
tx2=ordinary("compute",USER,payload)
include(tx2,"native v7 renewed measured capacity creation")
new_receipt=N.verify_record_proof(N.record_proof(f.ledger,"receipts",transaction_id(tx2)),f.ledger.state_commitment(),"receipts",transaction_id(tx2))
check(new_receipt["capacity_meter"]["settlement"]["policy"]==Y.identity(R.active(f.ledger.state,"evm")),"new active capacity policy missing")
check(new_receipt["capacity_meter"]["settlement"]["policy"]!=old_receipt["capacity_meter"]["settlement"]["policy"],"policy renewal did not change receipt binding")
check(N.verify_record_proof(N.record_proof(f.ledger,"receipts",old_tx),f.ledger.state_commitment(),"receipts",old_tx)==old_receipt,"old receipt changed after new execution")
# Detached keyless replay from original one Genesis.
out=args.output;out.mkdir(exist_ok=False)
wallet.write_json(out/"genesis.json",g)
for i,seal in enumerate(f.seals,1):wallet.write_json(out/f"seal-{i}.json",seal)
l=f.ledger;head=state_head(l)
h=NativeHistory(g,head["chain_id"],lambda n:json.loads((out/f"seal-{n}.json").read_bytes()))
r,_=h.advance(head["height"],head["block_id"],checkpoint=head)
check(r.state_commitment()==l.state_commitment(),"detached replay differs")
result=dict(profile=S.PROFILE,source_pins=S.pins(),height=l.height,events=events,negative_controls=failures,detached_replay=True,ordinary_participation=True,actual_state_governors=True,
 capacity_meter_present=True,renewed_v7=True,old_receipt_exact=True,all_positive_native_circulation_reconciled=True,
 scope="Bounded same-origin synthetic TEST, no adoption, no actual independent operators or real evidence; measured policy synthetic, ordinary participation native not public browser.")
wallet.write_json(out/"summary-aggregate.json",result)
print(json.dumps(result,indent=2,sort_keys=True))
from browser_extension import exercise
exercise(f,keys,g,args.output/"browser",HERE.parent,PAYEE,OTHER,PERSONAL,S.OPEN,S.FIELD)
