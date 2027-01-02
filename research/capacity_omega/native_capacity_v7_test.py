"""Isolated TEST-only v7 prospective capacity renewal integration. Synthetic approved limits test plumbing;
do not treat them as a benchmark or independent authority/production evidence.
Run after committing the candidate privately to identify its actual source.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from cryptogenesis import (ledger as L, wallet, sdk, evolution_registry as R,
                            evolution_constitution as C, evolution_archive as A)
from cryptogenesis.codec import digest, canonical
from cryptogenesis.submission import transaction_id
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
from sovereign_compute import capacity_v7_renewal as Y
from sovereign_compute import (batch_campaign as B, omega_campaign as O, evm, prague,
    prague_resources as P,prague_resource_execution as X,prague_temporal_intent as T,
    prague_temporal_execution as U,prague_state_intent as S,prague_state_execution as W,
    capacity_v6_intent as V, capacity_policy_v6 as policy,native_sdk as N)

ANCHOR=1_800_000_000
OWNER="sponsor-0"

def check(ok,msg):
    if not ok: raise AssertionError(msg)

def refusal(fn,label):
    try: fn()
    except L.LedgerError: return label
    raise AssertionError("unexpected acceptance: "+label)

def exercise(source,output):
    backend,seats,keys,g=B.material(StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    O.policies(g)
    g["accounts"][OWNER]["balance"]+=100_000_000
    reviewers={k:wallet.new_keys(backend,L.PQ_ONLY_ALGORITHMS) for k in R.BASE}
    ev=digest("capacity-v6-synthetic-lab-review",source)
    g[R.FIELD]={"constitution":C.pin(),"active":{k:R.descriptor(v,source,ev,ev,ev) for k,v in R.BASE.items()},
                "reviewers":{k:L.make_policy(v.values()) for k,v in reviewers.items()}}
    g[R.FIELD]["history"] = A.PROFILE
    g["certified_time"]={"anchor":ANCHOR,"max_clock_error":2,"max_staleness":20}
    f=SealingFixture(StandardNativeLedger(g,backend),seats,keys)
    initial_supply=sdk.native_supply(f.ledger)["total"]
    def include(item):
        if f.ledger.requires_certified_time:
            f.include(item,timestamp=ANCHOR+f.ledger.height+1)
        else: f.include(item)
    def motion(desc,component="evm"):
        l=f.ledger; prior=R.active(l.state,component)
        terms={"component":component,"successor":desc,"previous":digest("evolution-capability-v1",prior),
               "constitution":C.pin(),"parent":l.tip,"state_root":l.state_commitment(),"height":l.height+1}
        body=l.transaction(R.KIND,"governance",terms,valid_for=1)
        approvals={k:wallet.sign_message(backend,keys[k],L.tx_message(body)) for k in sorted(l.state["governors"])[:l.quorum]}
        review=wallet.sign_message(backend,reviewers[component],L.proof_message(body))
        return L.envelope(body,approvals=approvals,proof=review)
    for profile,spec in ((evm.PROFILE,evm.specification()),(prague.PROFILE,prague.specification()),
                         (P.PROFILE,X.specification()),(T.PROFILE,U.specification()),(S.PROFILE,W.specification())):
        include(motion(R.descriptor(profile,source,prague.dependencies(),spec,ev)))
    check(f.ledger.compute_config()["evm"]==S.PROFILE,"not v5")
    def signed(action,inputs):
        l=f.ledger
        p=N.proposal(l,OWNER,action,inputs)["payload"]
        b=l.transaction("compute",OWNER,p,valid_for=1)
        return L.envelope(b,wallet.sign_message(backend,keys[OWNER],L.tx_message(b)))
    def submit(action,inputs):
        item=signed(action,inputs)
        before=f.ledger.state["accounts"][OWNER]["balance"]
        include(item)
        l=f.ledger;k=transaction_id(item)
        r=N.verify_record_proof(N.record_proof(l,"receipts",k),l.state_commitment(),"receipts",k)
        check(sdk.native_supply(l)["total"]==initial_supply,"native supply changed")
        return k,r,before-l.state["accounts"][OWNER]["balance"]

    def init(runtime):
        n=len(runtime)//2
        if n<256: return f"60{n:02x}600c60003960{n:02x}6000f3"+runtime
        # 2-byte length, 14-byte init prefix.
        return f"61{n:04x}600e60003961{n:04x}6000f3"+runtime

    old_key,old,old_debit=submit("evm_create",{"data":init("600160005260206000f3"),"gas":500000,"value":0})
    check(old["status"]=="committed","prior v5 deployment")
    prior=R.active(f.ledger.state,"evm")
    # Synthetic lab declaration only; no field performance inference.
    t=dict.fromkeys(policy.DIMS,0)
    t.update(gas=3_000_000,wire_bytes=90000,calldata_bytes=49152,account_reads=128,account_writes=24,
             slot_reads=512,slot_writes=256,state_reply_bytes=200000,log_bytes=8192,
             return_bytes=16384,storage_growth_bytes=200000,runtime_code_bytes=24576)
    b=dict(t,gas=4_000_000,wire_bytes=150000)
    e={"schema":"capacity-measurement-v1","mode":policy.NATIVE,"source_commit":source,
       "measurement_sha256":sha256(b"SYNTHETIC LAB CAPACITY DECLARATION ONLY; NO MEASUREMENT").hexdigest(),
       "tx_qualified":t.copy(),"block_qualified":b.copy()}
    p={"schema":policy.PROFILE,"mode":policy.NATIVE,"source_commit":source,"predecessor":policy.commitment(prior),
       "activation_height":f.ledger.height+1,"evidence":policy.commitment(e),"tx":t,"block":b,
       "rates":dict.fromkeys(policy.DIMS,1),"base_fee":3}
    overhead=dict(policy.zeros(),wire_bytes=40000)
    reservation={"policy":p,"measurement":e,"overhead":overhead}
    desc=R.descriptor(V.PROFILE,source,prague.dependencies(),V.specification(reservation),
                      digest("capacity-v6-measurement",e),reservation=reservation)
    packet=motion(desc)
    # Stale or modified approvals refused without a vote/certificate.
    negatives=[refusal(lambda:f.ledger.prepare_block([dict(packet,approvals={})],timestamp=ANCHOR+f.ledger.height+1),"missing-quorum")]
    include(packet)
    check(f.ledger.compute_config()["evm"]==V.PROFILE,"not active v6")
    def args(action,gas,data,**more):
        reservation=dict(t,gas=gas)
        reservation.update(more.pop("override",{}))
        return {"data":data,"gas":gas,"value":0,"reservation":reservation,**more}
    # Exact 100 nonzero slots: native EVM call must genuinely consume >2M
    # execution gas; not merely advertise higher gas. If worker unavailable,
    # this test fails truthfully instead of mutating gas/deadline.
    runtime="".join(f"600160{i:02x}55" for i in range(100))+"00"
    key,created,debit=submit("evm_create",args("evm_create",1_000_000,init(runtime)))
    check(created["status"]=="committed","v6 creation failed")
    addr=created["evm"]["address"]
    def call(gas=3_000_000,override=None):
        return args("evm_call",gas,"",to=addr,code=evm.code_commitment(runtime),override=override or {})
    negatives.append(refusal(lambda:signed("evm_call",call(3_000_001)),"gas-over-signed-policy"))
    negatives.append(refusal(lambda:signed("evm_call",dict(call(),policy="0"*64)),"wrong-policy"))
    call_key,called,call_debit=submit("evm_call",call())
    check(called["status"]=="committed" and called["evm"]["gas_used"]>2_000_000,
          "no successful actual above-2M execution")
    check(len(f.ledger.state["compute"]["evm"][addr]["storage"])==100,"wrong live slot count")
    meter=called["capacity_meter"]["settlement"]
    check(meter["reserved_fee"]==meter["charged_fee"]+meter["refund"] and call_debit==meter["charged_fee"],
          "capacity debit/refund mismatch")
    storage_before=f.ledger.state["compute"]["evm"][addr]["storage"].root
    denied_key,denied,_=submit("evm_call",call(3_000_000,{"slot_reads":1}))
    check(denied["status"]=="reverted" and denied["capacity_meter"]["settlement"]["outcome"]=="resource-exhausted",
          "missing deterministic resource exhaustion")
    check(f.ledger.state["compute"]["evm"][addr]["storage"].root==storage_before,"resource exhaustion altered storage")
    check(f.ledger.state["compute"]["receipts"][old_key]==old,"historical v5 receipt changed")
    negatives.append(refusal(lambda:R._edge("verification", R.active(f.ledger.state,"verification"), desc),"cross-domain-capacity"))
    future=deepcopy(desc)
    future["reservation"]["policy"]["activation_height"]=f.ledger.height+1
    future["reservation"]["policy"]["predecessor"]=policy.commitment(desc)
    future["specification"]=V.specification(future["reservation"])
    negatives.append(refusal(lambda:R._edge("evm",desc,future),"unqualified-v6-successor"))
    first=Y.first_activation(desc)
    def renewal(previous,multiplier,gas):
        next_res=deepcopy(reservation)
        next_res["first_activation"]=first
        e2=next_res["measurement"]; p2=next_res["policy"]
        new_tx=dict(t,gas=gas)
        new_block=dict(b,gas=gas+1_000_000)
        e2.update(tx_qualified=new_tx.copy(),block_qualified=new_block.copy(),
                  measurement_sha256=sha256(f"SYNTHETIC RENEWAL DECLARATION {multiplier}; NO FIELD MEASUREMENT".encode()).hexdigest())
        p2.update(predecessor=policy.commitment(previous),activation_height=f.ledger.height+1,
                  evidence=policy.commitment(e2),tx=new_tx,block=new_block,rates=dict(p["rates"],gas=multiplier))
        return R.descriptor(Y.PROFILE,source,prague.dependencies(),Y.specification(next_res),
                            digest("capacity-v6-measurement",e2),reservation=next_res)
    new=renewal(desc,2,4_000_000)
    stale=deepcopy(new)
    stale["reservation"]["policy"]["predecessor"]="0"*64
    stale["specification"]=Y.specification(stale["reservation"])
    negatives.append(refusal(lambda:R._edge("evm",desc,stale),"stale-renewal-predecessor"))
    negatives.append(refusal(lambda:R._edge("verification",R.active(f.ledger.state,"verification"),new),"cross-domain-renewal"))
    wrong_first=deepcopy(new)
    wrong_first["reservation"]["first_activation"]+=1
    wrong_first["specification"]=Y.specification(wrong_first["reservation"])
    negatives.append(refusal(lambda:R._edge("evm",desc,wrong_first),"wrong-first-activation"))
    packet2=motion(new)
    negatives.append(refusal(lambda:f.ledger.prepare_block([dict(packet2,approvals={})],timestamp=ANCHOR+f.ledger.height+1),"renewal-missing-quorum"))
    include(packet2)
    check(R.active(f.ledger.state,"evm")==new and f.ledger.compute_config()["evm"]==V.PROFILE,"renewal not admitted")
    check(Y.identity(desc) in f.ledger.state[R.FIELD][Y.HISTORY],"old policy not retained")
    negatives.append(refusal(lambda:signed("evm_call",dict(call(),policy=Y.identity(desc))),"old-policy-identity"))
    key2,created2,_=submit("evm_create",args("evm_create",1_000_000,init(runtime)))
    addr2=created2["evm"]["address"]
    call2=dict(call(4_000_000),to=addr2)
    call2key,called2,debit2=submit("evm_call",call2)
    m2=called2["capacity_meter"]["settlement"]
    check(called2["evm"]["gas_used"]==called["evm"]["gas_used"] and m2["policy"]==Y.identity(new)
          and m2["reserved_fee"]==m2["charged_fee"]+m2["refund"] and debit2==m2["charged_fee"],"new fee/receipt mismatch")
    check(m2["charged_fee"]>meter["charged_fee"],"new policy rate not applied")
    # Seven outgoing EVM transitions, then nine unrelated exact-signed
    # TEST archive fixtures fill the 16-row segment; tenth folds it.
    for index in range(10):
        include(motion(R.descriptor(f"capacity-renewal-archive-fixture-{index}",source,ev,ev,ev),"verification"))
    archival=f.ledger.state[R.FIELD]["archive"]
    check(archival["count"]==16 and archival["active"]["evm"]==new,"renewal lineage failed archive fold")
    next_new=renewal(new,3,5_000_000)
    include(motion(next_new))
    key3,called3,debit3=submit("evm_call",call(5_000_000))
    m3=called3["capacity_meter"]["settlement"]
    check(called3["status"]=="committed" and m3["policy"]==Y.identity(next_new)
          and debit3==m3["charged_fee"] and m3["reserved_fee"]==m3["charged_fee"]+m3["refund"],
          "second renewal fee/refund mismatch")
    retained=f.ledger.state[R.FIELD][Y.HISTORY]
    check(set(retained)=={Y.identity(desc),Y.identity(new)},"historical referenced policies not exact")
    check(f.ledger.state["compute"]["receipts"][call2key]==called2,"prior new policy receipt changed")
    snap=deepcopy(f.ledger.state)
    snap[R.FIELD][Y.HISTORY].pop(Y.identity(desc))
    negatives.append(refusal(lambda:Y.validate_history(snap,f.ledger.height),"missing-retired-policy"))
    snap=deepcopy(f.ledger.state)
    snap[R.FIELD][Y.HISTORY][Y.identity(desc)]["until"]=called["height"]
    negatives.append(refusal(lambda:Y.validate_history(snap,f.ledger.height),"receipt-outside-old-interval"))
    snap=deepcopy(f.ledger.state)
    snap["compute"]["receipts"]={k:v for k,v in snap["compute"]["receipts"].items()
        if v.get("capacity_meter",{}).get("settlement",{}).get("policy")!=Y.identity(desc)}
    Y.prune(snap)
    check(set(snap[R.FIELD][Y.HISTORY])=={Y.identity(new)},"unreferenced historical policy not pruned")
    Y.validate_history(snap,f.ledger.height)  # isolated retention unit, not a forged certified state

    check(f.ledger.state["compute"]["receipts"][old_key]==old,"historical v5 receipt changed through archive")
    check(f.ledger.state["compute"]["receipts"][call_key]==called,"v6 receipt changed through archive")
    invalid=deepcopy(archival)
    invalid["active"]["evm"]["reservation"]["policy"]["activation_height"]=archival["height"]+1
    invalid["active"]["evm"]["specification"]=Y.specification(invalid["active"]["evm"]["reservation"])
    negatives.append(refusal(lambda:A.validate_anchor(g,invalid,f.ledger.height),"future-activation-in-archive"))
    head=state_head(f.ledger)
    from sovereign_compute import native
    native.validate_snapshot(f.ledger,f.ledger.state,f.ledger.height)
    history=NativeHistory(g,head["chain_id"],lambda h:f.seals[h-1])
    try:
        l,_=history.advance(head["height"],head["block_id"])
        check(state_head(l)==head,"cold replay differs")
        check(l.state["compute"]["receipts"][call_key]==called,"cold capacity receipt differs")
        check(l.state["compute"]["receipts"][call2key]==called2 and l.state["compute"]["receipts"][key3]==called3,"cold renewal receipts differ")
        check(l.state[R.FIELD][Y.HISTORY]==retained,"cold retained policy lineage differs")
    finally: history.close()
    result={"scope":"isolated one-controller TEST; synthetic descriptor evidence; not field capacity or R3.18 qualification",
            "source":source,"head":head,"supply":initial_supply,"old_v5":old,
            "creation":created,"above_2m":called,"resource_exhaustion":denied,
            "renewal1":called2,"renewal2":called3,"retained_policies":sorted(retained),"checks":negatives,"archive_count":archival["count"],"archive_height":archival["height"],"result":"PASS"}
    output.mkdir()
    (output/"genesis.json").write_bytes(canonical(g))
    for h,seal in enumerate(f.seals,1):
        (output/f"seal-{h}.json").write_bytes(canonical(seal))
    (output/"summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--source",required=True)
    a=p.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=a.source:
        raise ValueError("source pin does not match candidate checkout")
    print(json.dumps(exercise(a.source,a.output),sort_keys=True,indent=2))
