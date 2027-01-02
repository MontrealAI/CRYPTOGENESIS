"""Original OZ4.9.6 ERC777 through the signed v6/v7 native TEST profile.
Exact canonical ERC1820 reference predeployment is separately GOVERNED, not
Ethereum raw-envelope deployment. All capacities are synthetic laboratory
assumptions. No actual SOV or real contract issuance.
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
from sovereign_compute import capacity_v7_renewal as Y, erc1820_predeploy as Registry, prague_client
from erc777_fixture import abi, data, hook_runtime, creation, word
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

def exercise(source,output,oz_input,oz_output):
    backend,seats,keys,g=B.material(StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    O.policies(g)
    g["native_asset"]={"symbol":"TEST","decimals":0}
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
        l=f.ledger; prior=R.predecessor(l.state[R.FIELD]["active"],component)
        terms={"component":component,"successor":desc,"previous":digest("evolution-capability-v1",prior),
               "constitution":C.pin(),"parent":l.tip,"state_root":l.state_commitment(),"height":l.height+1}
        body=l.transaction(R.KIND,"governance",terms,valid_for=1)
        approvals={k:wallet.sign_message(backend,keys[k],L.tx_message(body)) for k in sorted(l.state["governors"])[:l.quorum]}
        review=wallet.sign_message(backend,reviewers[R.authority(component)],L.proof_message(body))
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

    def args(action,gas,raw,**more):
        return {"data":raw.hex(),"gas":gas,"value":0,"reservation":dict(t,gas=gas),**more}
    def deploy_raw(raw,gas=3_000_000):
        return submit("evm_create",args("evm_create",gas,raw))
    def call_raw(addr,raw,gas=2_000_000):
        code=f.ledger.state["compute"]["evm"][addr]["code"]
        return submit("evm_call",args("evm_call",gas,raw,to=addr,code=evm.code_commitment(code)))
    def read(addr,sig,types=(),vals=()):
        code=f.ledger.state["compute"]["evm"][addr]["code"]
        r=prague_client.query(f.ledger,OWNER,addr,evm.code_commitment(code),data(sig,types,vals).hex(),gas=500_000)
        check(r["outcome"]=="success","read failed "+sig)
        return int(r["output"],16)
    src=oz_input.read_bytes(); out=oz_output.read_bytes()
    check(sha256(src).hexdigest()=="b00d18dfab36e8813368a18e3f4dbcab1b981d51c2005c56ce3d4102eeffd95a","exact compiler input")
    check(sha256(out).hexdigest()=="73862e61242e86b30e5c3833a2c1dee7a63b7fbd8537b9bc1b4da1e787807b66","exact compiler output")
    sources=json.loads(src)["sources"];compiled=json.loads(out)["contracts"]
    prefix="@openzeppelin/contracts/token/ERC777/"
    artifacts=[]
    for fn,name,pin in (("ERC777.sol","ERC777","756b39685c5eb9c314c19ec0df0c94daf8937a90898e5c92fcb6e42bd9b5b0c6"),
                        ("presets/ERC777PresetFixedSupply.sol","ERC777PresetFixedSupply","6ee7893572d1f0c036ec73805b121a6cf92fd8f9ec0ebd9bbe6bbde55e7d2a82")):
        check(sha256(sources[prefix+fn]["content"].encode()).hexdigest()==pin,"official unmodified source")
        artifacts.append(compiled[prefix+fn][name]["evm"])
    plain,preset=artifacts
    owner=evm.native_address(f.ledger.state["accounts"][OWNER]["compute_id"])
    recipient=evm.native_address(f.ledger.state["accounts"]["sponsor-1"]["compute_id"])
    plain_init=bytes.fromhex(plain["bytecode"]["object"])+abi(("string","string","address[]"),("TEST777","T7",[]))
    preset_init=bytes.fromhex(preset["bytecode"]["object"])+abi(("string","string","address[]","uint256","address"),("TEST777","T7",[],1000,owner))
    # Exact same original bytecode before registry: refusal is preserved.
    failed_key,failed,_=deploy_raw(plain_init)
    check(failed["status"]=="reverted" and failed["evm"]["outcome"]=="reverted","missing registry refusal must be observed")
    check(Registry.ADDRESS not in f.ledger.state["compute"]["evm"],"unexpected registry before approval")

    # Prospective v7 retains v6 receipt policy while changing native fee rates.
    renewed=deepcopy(reservation); renewed["first_activation"]=p["activation_height"]
    renewed["policy"].update(predecessor=policy.commitment(desc),activation_height=f.ledger.height+1,
                              rates=dict(p["rates"],gas=2))
    next_desc=R.descriptor(Y.PROFILE,source,prague.dependencies(),Y.specification(renewed),
                           digest("capacity-v6-measurement",renewed["measurement"]),reservation=renewed)
    include(motion(next_desc))
    registry=R.descriptor(Registry.IMPLEMENTATION,source,prague.dependencies(),Registry.specification(),Registry.evidence())
    negatives.append(refusal(lambda:R._edge("verification",R.active(f.ledger.state,"verification"),registry),"registry-cross-domain"))
    snap=deepcopy(f.ledger.state);snap["compute"]["evm"][Registry.ADDRESS]=Registry.record()
    negatives.append(refusal(lambda:Registry.requirements(f.ledger,snap),"registry-existing-address"))
    packet=motion(registry,Registry.COMPONENT)
    negatives.append(refusal(lambda:f.ledger.prepare_block([dict(packet,approvals={})],timestamp=ANCHOR+f.ledger.height+1),"registry-no-quorum"))
    before_state=deepcopy(f.ledger.state["compute"]["evm"])
    before_supply=sdk.native_supply(f.ledger)["total"]
    include(packet)
    l=f.ledger
    rec=l.state["compute"]["evm"][Registry.ADDRESS]
    check(rec["code"]==Registry.CODE and rec["nonce"]==1 and rec["balance"]==0 and len(rec["storage"])==0,"canonical registry bytes/state")
    check(sdk.native_supply(l)["total"]==before_supply and set(l.state["compute"]["evm"])==set(before_state)|{Registry.ADDRESS},"predeploy changes another balance or address")
    check(all(l.state["compute"]["evm"][k]==v for k,v in before_state.items()),"predeploy mutates predecessor")
    negatives.append(refusal(lambda:motion(registry,Registry.COMPONENT),"registry-repeat"))

    plain_key,plain_receipt,plain_fee=deploy_raw(plain_init)
    check(plain_receipt["status"]=="committed","original ERC777 failed")
    plain_addr=plain_receipt["evm"]["address"]
    preset_key,preset_receipt,preset_fee=deploy_raw(preset_init)
    check(preset_receipt["status"]=="committed","original ERC777 preset failed")
    token=preset_receipt["evm"]["address"]
    for address,artifact in ((plain_addr,plain),(token,preset)):
        check(f.ledger.state["compute"]["evm"][address]["code"]==artifact["deployedBytecode"]["object"],"exact compiler runtime")
    check(read(token,"totalSupply()")==1000 and read(token,"balanceOf(address)",("address",),(owner,))==1000,"original preset initial mint")
    check(read(plain_addr,"totalSupply()")==0,"base ERC777 supply")
    # Registry really contains original constructor registrations.
    from ethereum.crypto.hash import keccak256
    for address in (plain_addr,token):
        for interface in ("ERC777Token","ERC20Token"):
            check(read(Registry.ADDRESS,"getInterfaceImplementer(address,bytes32)",("address","bytes32"),
                       (address,keccak256(interface.encode()).hex()))==int(address,16),"constructor registration")
    hook_key,hook_receipt,_=deploy_raw(creation(hook_runtime()))
    blank_key,blank_receipt,_=deploy_raw(creation(b"\x00"))
    hook=hook_receipt["evm"]["address"];blank=blank_receipt["evm"]["address"]
    check(hook_receipt["status"]==blank_receipt["status"]=="committed","hook fixture create")
    reg_key,registered,_=call_raw(hook,data("register()",(),()))
    check(registered["status"]=="committed" and read(Registry.ADDRESS,"getInterfaceImplementer(address,bytes32)",("address","bytes32"),
          (hook,keccak256(b"ERC777TokensRecipient").hex()))==int(hook,16),"hook registered")
    def send(to,amount,payload=b""):
        return call_raw(token,data("send(address,uint256,bytes)",("address","uint256","bytes"),(to,amount,payload)))
    send_key,sent,fee=send(hook,11,b"hello")
    check(sent["status"]=="committed","real recipient callback send")
    slots=f.ledger.state["compute"]["evm"][hook]["storage"]
    check(int(slots.get(word(0).hex()),16)==11 and int(slots.get(word(1).hex()),16)==1,"recipient callback writes")
    refuse_key,refused,_=send(blank,7)
    check(refused["status"]=="reverted" and read(token,"balanceOf(address)",("address",),(blank,))==0,"unregistered contract must refuse")
    eoa_key,eoa,_=send(recipient,17)
    burn_key,burned,_=call_raw(token,data("burn(uint256,bytes)",("uint256","bytes"),(3,b"")))
    check(eoa["status"]==burned["status"]=="committed","EOA send/burn")
    balances={name:read(token,"balanceOf(address)",("address",),(addr,)) for name,addr in
              (("owner",owner),("recipient",recipient),("hook",hook),("blank",blank))}
    check(balances=={"owner":969,"recipient":17,"hook":11,"blank":0} and read(token,"totalSupply()")==997,"token arithmetic")
    check(sdk.native_supply(f.ledger)["total"]==initial_supply,"native conservation")
    # Fold the actual original registry admission into the pre-existing archive.
    # Six EVM admissions plus v7 plus registry = eight journal rows; ninth
    # unrelated signed verification fixture triggers the 16-row fold.
    for i in range(9):include(motion(R.descriptor(f"erc1820-archive-fixture-{i}",source,ev,ev,ev),"verification"))
    check(f.ledger.state[R.FIELD]["archive"]["active"][Registry.COMPONENT]==registry,"registry archive lineage")
    check(f.ledger.state["compute"]["receipts"][failed_key]==failed,"original refusal changed")
    check(f.ledger.state["compute"]["receipts"][old_key]==old,"v5 historical receipt changed")
    head=state_head(f.ledger)
    from sovereign_compute import native
    native.validate_snapshot(f.ledger,f.ledger.state,f.ledger.height)
    history=NativeHistory(g,head["chain_id"],lambda h:f.seals[h-1])
    try:
        cold,_=history.advance(head["height"],head["block_id"])
        check(state_head(cold)==head,"cold certified replay differs")
        check(cold.state["compute"]["receipts"][preset_key]==preset_receipt and cold.state["compute"]["receipts"][send_key]==sent
              and cold.state["compute"]["receipts"][refuse_key]==refused and cold.state["compute"]["receipts"][failed_key]==failed,"cold exact receipts")
        check(cold.state["compute"]["evm"][Registry.ADDRESS]["code"]==Registry.CODE,"cold canonical registry")
    finally:history.close()
    result={"scope":"isolated common-admin native TEST compatibility predeploy, not EIP raw envelope; synthetic capacity evidence",
       "source":source,"head":head,"native_supply":initial_supply,"registry":Registry.reference(),"balances":balances,
       "token_supply":997,"hook_amount":11,"hook_calls":1,"original_without_registry":failed,"base_erc777":plain_receipt,
       "preset":preset_receipt,"recipient_send":sent,"unregistered_refusal":refused,"checks":negatives,"result":"PASS"}
    output.mkdir()
    (output/"genesis.json").write_bytes(canonical(g))
    for h,seal in enumerate(f.seals,1):(output/f"seal-{h}.json").write_bytes(canonical(seal))
    (output/"summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path);parser.add_argument("--source",required=True)
    parser.add_argument("--oz-input",type=Path,required=True);parser.add_argument("--oz-output",type=Path,required=True)
    a=parser.parse_args()
    if subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()!=a.source:raise ValueError("exact candidate checkout required")
    print(json.dumps(exercise(a.source,a.output,a.oz_input,a.oz_output),indent=2,sort_keys=True))
