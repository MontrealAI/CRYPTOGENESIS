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
    g["native_asset"]={"symbol":"TEST","decimals":0}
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

    prior=R.active(f.ledger.state,"evm")
    # Synthetic lab declaration only; no field performance inference.
    t=dict.fromkeys(policy.DIMS,0)
    t.update(gas=8_000_000,wire_bytes=120000,calldata_bytes=49152,account_reads=128,account_writes=24,
             slot_reads=512,slot_writes=256,state_reply_bytes=200000,log_bytes=8192,
             return_bytes=16384,storage_growth_bytes=200000,runtime_code_bytes=24576)
    b=dict(t,gas=10_000_000,wire_bytes=200000)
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
    next_res=deepcopy(reservation);next_res["first_activation"]=p["activation_height"]
    next_res["policy"].update(predecessor=policy.commitment(desc),activation_height=f.ledger.height+1,
                               rates=dict(p["rates"],gas=2))
    next_desc=R.descriptor(Y.PROFILE,source,prague.dependencies(),Y.specification(next_res),
                           digest("capacity-v6-measurement",e),reservation=next_res)
    include(motion(next_desc))
    assert R.active(f.ledger.state,"evm")==next_desc and f.ledger.compute_config()["evm"]==V.PROFILE
    from sovereign_compute import ethereum_intent,prague_rpc
    from sovereign_compute.isolated_vm import WorkerUnavailable
    def tx(gas=4_000_000,**extra):
        l=f.ledger
        return {"from":"0x"+evm.native_address(l.state["accounts"][OWNER]["compute_id"]),
                "data":"0x"+init("600160005260206000f3"),"gas":hex(gas),
                "nonce":hex(l.state["accounts"][OWNER]["nonce"]),"chainId":hex(int(l.chain_id[:16],16)),**extra}
    def pre(transaction,rv=None,fee=10**8,chain=None):
        return ethereum_intent.prepare(f.ledger,OWNER,transaction,chain_id=chain or f.ledger.chain_id,
                                       max_fee=fee,resource_reservation=rv)
    def refused(fn,label):
        try:fn()
        except ValueError:negatives.append(label);return
        raise AssertionError(label)
    rv=dict(t,gas=4_000_000)
    pr,body=pre(tx(),rv)
    check(pr["payload"]["input"]["reservation"]==rv,"wallet exact reservation")
    refused(lambda:pre(tx()),"missing wallet-controlled vector")
    refused(lambda:pre(tx(),dict(rv,gas=1)),"mismatched signed gas vector")
    refused(lambda:pre(tx(gas=8_000_001),dict(t,gas=8_000_001)),"active gas excess")
    refused(lambda:pre(tx(),dict(rv,slot_reads=t["slot_reads"]+1)),"active slot excess")
    refused(lambda:pre(tx(type="0x2"),rv),"typed envelope refused")
    refused(lambda:pre(tx(),rv,fee=0),"wallet max fee")
    refused(lambda:pre(tx(),rv,chain="0"*96+":"+"0"*96),"foreign native chain")
    refused(lambda:pre(tx(chainId="0x1"),rv),"foreign projected chain")
    refused(lambda:pre(tx(**{"reservation":rv}),rv),"application reservation injection")
    item=L.envelope(body,wallet.sign_message(backend,keys[OWNER],L.tx_message(body)))
    before=f.ledger.state_commitment();height=f.ledger.height
    for attempt in range(3):
        try:include(item);break
        except WorkerUnavailable:
            check(f.ledger.height==height and f.ledger.state_commitment()==before,"unavailable worker changed state")
            print("UNCHANGED WORKER UNAVAILABLE; IDENTICAL RETRY",attempt+1,flush=True)
    else:raise WorkerUnavailable("identical retry exhausted")
    record=f.ledger.state["compute"]["receipts"][transaction_id(item)]
    check(record["status"]=="committed","native signed creation")
    target=record["evm"]["address"]
    view=prague_rpc.CheckpointView(f.ledger)
    def call(gas):
        return view.call([{"from":"0x"+evm.native_address(f.ledger.state["accounts"][OWNER]["compute_id"]),
                           "to":"0x"+target,"data":"0x","gas":hex(gas)},"latest"])
    refused(lambda:call(8_000_001),"RPC above admitted gas")
    for attempt in range(3):
        try:check(int(call(4_000_000),16)==1,"exact static return");break
        except WorkerUnavailable:print("STATIC WORKER UNAVAILABLE; IDENTICAL RETRY",attempt+1,flush=True)
    else:raise WorkerUnavailable("static query unavailable")
    check(sdk.native_supply(f.ledger)["total"]==initial_supply,"native exact supply")
    head=state_head(f.ledger)
    history=NativeHistory(g,head["chain_id"],lambda h:f.seals[h-1],backend=StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    try:
        cold,_=history.advance(head["height"],head["block_id"])
        check(state_head(cold)==head and cold.state["compute"]["receipts"][transaction_id(item)]==record,"cold replay")
    finally:history.close()
    result={"source":source,"head":head,"requested_gas":4_000_000,"consumed_gas":record["evm"]["gas_used"],
            "refusals":negatives,"scope":"signed native TEST, synthetic capacity; not Ethereum full envelope or field qualification"}
    if output is not None:
        output.mkdir()
        (output/"genesis.json").write_bytes(canonical(g))
        for h,seal in enumerate(f.seals,1):(output/f"seal-{h}.json").write_bytes(canonical(seal))
        (output/"summary.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--source",required=True);p.add_argument("--output",type=Path)
    a=p.parse_args();print(json.dumps(exercise(a.source,a.output),indent=2,sort_keys=True))
