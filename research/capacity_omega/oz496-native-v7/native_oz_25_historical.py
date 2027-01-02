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
        from sovereign_compute.isolated_vm import WorkerUnavailable
        before=f.ledger.state_commitment();h=f.ledger.height
        for attempt in range(3):
            try:
                if f.ledger.requires_certified_time:
                    f.include(item,timestamp=ANCHOR+h+1)
                else:f.include(item)
                return
            except WorkerUnavailable:
                check(f.ledger.height==h and f.ledger.state_commitment()==before,"unavailable worker changed state")
                print("UNCHANGED WORKER UNAVAILABLE; IDENTICAL RETRY",h+1,attempt+1,flush=True)
        raise WorkerUnavailable("exact unchanged retry exhausted")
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

    # New exhaustive deployment campaign of concrete contracts/libraries from
    # pinned unmodified OZ4.9.6 (not abstract/interface or all upstream tests).
    compiled_all=json.loads(out)
    defs={}
    for fpath,source_ast in compiled_all["sources"].items():
        for node in source_ast["ast"]["nodes"]:
            if node["nodeType"]=="ContractDefinition" and (node["contractKind"]=="library"
                    or node["contractKind"]=="contract" and not node.get("abstract",False)):
                defs[node["name"]]=(fpath,node["contractKind"],compiled[fpath][node["name"]])
    check(sum(k=="contract" for _,k,_ in defs.values())==25 and sum(k=="library" for _,k,_ in defs.values())==29,"exact corpus denominator")
    def encode(types,values):
        heads=[];tail=b""
        for typ,v in zip(types,values,strict=True):
            if typ in ("string","bytes","address[]","uint256[]"):
                heads.append(word(len(types)*32+len(tail)))
                if typ in ("address[]","uint256[]"):
                    tail+=word(len(v))+b"".join(word(z) for z in v)
                else:
                    raw=v.encode() if isinstance(v,str) else v
                    tail+=word(len(raw))+raw+b"\0"*((-len(raw))%32)
            elif typ=="address" or typ=="bytes32" or typ.startswith("uint"):
                heads.append(word(v))
            else:raise ValueError(typ)
        return b"".join(heads)+tail
    def fn(sig,types,vals):
        from ethereum.crypto.hash import keccak256
        return keccak256(sig.encode())[:4]+encode(types,vals)
    addrs={};records={};receipts={};receipt_heights={}
    def deploy_oz(name,args_):
        fpath,kind,art=defs[name]
        bc=art["evm"]["bytecode"]
        dr=art["evm"]["deployedBytecode"]
        check(not bc["linkReferences"],"unexpected link placeholder "+name)
        types=[a["type"] for a in next((a["inputs"] for a in art["abi"] if a["type"]=="constructor"),[])]
        raw=bytes.fromhex(bc["object"])+encode(types,args_)
        key,r,fee=deploy_raw(raw)
        if r["status"]!="committed":
            print("REFUSAL",name,r["status"],r.get("evm"),flush=True)
            raise AssertionError("deployment refused "+name)
        addr=r["evm"]["address"];actual=bytes.fromhex(f.ledger.state["compute"]["evm"][addr]["code"])
        expect=bytes.fromhex(dr["object"])
        aa=bytearray(actual);ee=bytearray(expect)
        for refs in dr.get("immutableReferences",{}).values():
            for ref in refs:
                start=ref["start"];n=ref["length"];aa[start:start+n]=ee[start:start+n]=b"\0"*n
        if kind=="library":
            # solc library guard embeds deployed self address, not source edit.
            check(actual[0]==expect[0]==0x73 and actual[1:21].hex()==addr,"library address self guard "+name)
            aa[1:21]=ee[1:21]=b"\0"*20
        check(aa==ee,"exact compiled runtime template "+name)
        addrs[name]=addr;receipts[key]=r;receipt_heights[key]=f.ledger.height
        records[name]={"kind":kind,"source":fpath,"height":f.ledger.height,"runtime":len(actual),"gas":r["evm"]["gas_used"],
           "init_sha256":sha256(raw).hexdigest(),"runtime_sha256":sha256(actual).hexdigest(),"receipt":key}
        print("DEPLOYED",name,records[name]["height"],records[name]["gas"],flush=True)
    # Prior independent exact-source library campaign is preserved; this successor concentrates 25 concrete contracts.
    configs={
      "CrossChainEnabledAMB":[owner],"PaymentSplitter":[[owner,recipient],[2,3]],
      "VestingWallet":[recipient,ANCHOR+1000,100],"TimelockController":[0,[owner],[owner],owner],
      "MinimalForwarder":[],"ERC1155":["ipfs://TEST/{id}"],"ERC1155PresetMinterPauser":["ipfs://TEST/{id}"],
      "ERC1155Holder":[],"ERC20":["LAB","LAB"],"ERC20PresetFixedSupply":["LAB","LAB",1000,owner],
      "ERC20PresetMinterPauser":["LAB","LAB"],"ERC721":["LAB","LAB"],"ERC721PresetMinterPauserAutoId":["LAB","LAB","ipfs://TEST/"],
      "ERC721Holder":[],"ERC777":["LAB","LAB",[]],"ERC777PresetFixedSupply":["LAB","LAB",[],1000,owner],
      "Escrow":[],"RefundEscrow":[recipient],"ERC1820Implementer":[],"ProxyAdmin":[]}
    for name,args_ in configs.items():deploy_oz(name,args_)
    for name,args_ in (("TokenTimelock",[addrs["ERC20PresetFixedSupply"],recipient,ANCHOR+1000]),
                      ("ERC1967Proxy",[addrs["ERC20"],b""]),
                      ("UpgradeableBeacon",[addrs["ERC20"]]),
                      ("TransparentUpgradeableProxy",[addrs["ERC20"],addrs["ProxyAdmin"],b""])):
        deploy_oz(name,args_)
    deploy_oz("BeaconProxy",[addrs["UpgradeableBeacon"],b""])
    check(len(records)==25,"complete historical concrete native deployments")
    # Actual original post-constructor behavior and negative controls.
    def q(name,sig,types=(),vals=()):
        return read(addrs[name],sig,types,vals)
    def c(name,sig,types,vals,value=0):
        addr=addrs[name];code=f.ledger.state["compute"]["evm"][addr]["code"]
        raw=fn(sig,types,vals)
        msg={"data":raw.hex(),"gas":2_000_000,"value":value,"reservation":dict(t,gas=2_000_000),"to":addr,"code":evm.code_commitment(code)}
        k,r,_=submit("evm_call",msg);receipts[k]=r;receipt_heights[k]=f.ledger.height
        return r["status"]
    check(q("PaymentSplitter","totalShares()")==5 and q("PaymentSplitter","shares(address)",("address",),(owner,))==2,
          "PaymentSplitter actual configured shares")
    check(q("VestingWallet","beneficiary()")==int(recipient,16) and q("VestingWallet","start()")==ANCHOR+1000,"VestingWallet actual schedule")
    check(q("TokenTimelock","beneficiary()")==int(recipient,16),"TokenTimelock actual beneficiary")
    check(q("UpgradeableBeacon","implementation()")==int(addrs["ERC20"],16),"beacon actual implementation")
    check(q("ERC1967Proxy","totalSupply()")==0 and q("BeaconProxy","totalSupply()")==0
          and q("TransparentUpgradeableProxy","totalSupply()")==0,"three original proxy delegate reads")
    check(c("UpgradeableBeacon","upgradeTo(address)",("address",),(addrs["ERC20PresetFixedSupply"],))=="committed"
          and q("UpgradeableBeacon","implementation()")==int(addrs["ERC20PresetFixedSupply"],16),"authorized original beacon upgrade")
    check(c("UpgradeableBeacon","upgradeTo(address)",("address",),(recipient,))=="reverted","invalid implementation refused")
    check(c("ProxyAdmin","upgrade(address,address)",("address","address"),(addrs["TransparentUpgradeableProxy"],addrs["ERC20PresetFixedSupply"]))=="committed","native signed ProxyAdmin upgrade")
    check(q("TransparentUpgradeableProxy","totalSupply()")==0,"proxy state persists across upgrade")
    check(c("Escrow","deposit(address)",("address",),(recipient,),29)=="committed"
          and q("Escrow","depositsOf(address)",("address",),(recipient,))==29,"escrow actual native value")
    check(c("Escrow","withdraw(address)",("address",),(recipient,))=="committed"
          and q("Escrow","depositsOf(address)",("address",),(recipient,))==0,"escrow settlement exact")
    check(c("ERC20PresetFixedSupply","transfer(address,uint256)",("address","uint256"),(recipient,11))=="committed"
          and q("ERC20PresetFixedSupply","balanceOf(address)",("address",),(recipient,))==11,"ERC20 native transfer")
    check(c("ERC721PresetMinterPauserAutoId","mint(address)",("address",),(owner,))=="committed"
          and q("ERC721PresetMinterPauserAutoId","ownerOf(uint256)",("uint256",),(0,))==int(owner,16),"ERC721 NFT mint")
    check(c("ERC1155PresetMinterPauser","mint(address,uint256,uint256,bytes)",("address","uint256","uint256","bytes"),(recipient,1,7,b""))=="committed"
          and q("ERC1155PresetMinterPauser","balanceOf(address,uint256)",("address","uint256"),(recipient,1))==7,"ERC1155 mint")
    check(c("ERC777PresetFixedSupply","send(address,uint256,bytes)",("address","uint256","bytes"),(recipient,13,b""))=="committed"
          and q("ERC777PresetFixedSupply","balanceOf(address)",("address",),(recipient,))==13,"ERC777 transfer")
    check(sdk.native_supply(f.ledger)["total"]==initial_supply,"native supply conserved")
    head=state_head(f.ledger)
    print("BEHAVIOR AND CONSERVATION PASS",head,flush=True)
    from sovereign_compute import native
    native.validate_snapshot(f.ledger,f.ledger.state,f.ledger.height)
    history=NativeHistory(g,head["chain_id"],lambda h:f.seals[h-1],backend=StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3"))
    try:
        # Recent receipt map is intentionally bounded. Authenticate each
        # historical receipt at its own certified height, not terminal cache.
        checked=0
        for h in range(1,head["height"]+1):
            expected=L.block_id(f.seals[h-1]["native_block"]["body"])
            cold,_=history.advance(h,expected)
            for k,r in receipts.items():
                if receipt_heights[k]==h:
                    got=N.verify_record_proof(N.record_proof(cold,"receipts",k),cold.state_commitment(),"receipts",k)
                    check(got==r,"cold exact historical receipt "+k);checked+=1
        check(state_head(cold)==head and checked==len(receipts),"cold exact terminal and all historical receipts")
    finally:history.close()
    result={"scope":"exact final installed 28df native signed TEST, 25 original historical OZ concrete deployments; synthetic capacity declaration; not full Ethereum or all upstream behavioral tests",
       "source":source,"head":head,"records":records,"native_supply":initial_supply,"checked_receipts":len(receipts),"result":"PASS"}
    if output is not None:
        output.mkdir()
        (output/"genesis.json").write_bytes(canonical(g))
        for h,seal in enumerate(f.seals,1):(output/f"seal-{h}.json").write_bytes(canonical(seal))
        (output/"summary.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);parser.add_argument('--oz-input',type=Path,required=True);parser.add_argument('--oz-output',type=Path,required=True);a=parser.parse_args()
    print(json.dumps(exercise('28dfd9c3105380e664f02aea4174e08075b7a060',a.output,a.oz_input,a.oz_output),sort_keys=True),flush=True)
