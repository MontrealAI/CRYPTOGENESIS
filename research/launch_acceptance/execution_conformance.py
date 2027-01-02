"""SOVEREIGN execution conformance supplement, research only.
Run from an exact CRYPTOGENESIS checkout with the registered EELS/JS toolchains.
Never points at live RPC, executes only disposable local message projections.
Results distinguish interpreter conformance from native admission and full tx.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import urllib.request
from urllib.parse import urlsplit

BASE = "773b254d5b6702645566a241e036ad6ef5d23d1b"
DRAFT = "35b0eeace3c00d2b01db73881b9b41ab1641a177"
EEST_OLD = "7abf18e1ad5970232cf2646481024d8922194ec3"
EEST_OSAKA = "10eaa63d5da2f50b63d4359968f36542212f9f50"
EXEC_APIS = "074c220c6a19b89f5c75642c23a44e036c35a60c"
GETH_SHA = "80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8"
LOCK = "3985ee76263adda45178276b35a09697dfd9684dd31d18568ea83ab131d51ed8"
TARGET = "44" * 20
ZERO = "00" * 32
CAP = 1 << 24
REVERT_DATA = ("08c379a0" + "00"*31 + "20" + "00"*31 + "0a" +
               "75736572206572726f72" + "00"*22)

def word(n):
    return f"{n:064x}"

def cases():
    """Independent authored supplement to official pinned source tests.
    Tuple (name, runtime, calldata, gas, static, known old worker limit, storage).
    No official fixture execution is inferred merely from these derived cases.
    """
    rows = [
        ("gas-low", "602a60005260206000f3", "", 17, False, False, {}),
        ("gas-exact", "602a60005260206000f3", "", 18, False, False, {}),
        ("gas-room", "602a60005260206000f3", "", 19, False, False, {}),
        ("sstore-read", "602a60005560005460005260206000f3", "", 100000, False, False, {}),
        ("sstore-delete", "600060005560005460005260206000f3", "", 100000, False, False, {ZERO:word(1)}),
        ("sstore-log-rollback", "602a60005560006000a060206000fd", "", 100000, False, False, {}),
        ("revert-abi-bytes", "366000600037366000fd", REVERT_DATA, 100000, False, False, {}),
        ("static-sstore", "602a60005500", "", 100000, True, False, {}),
        ("static-log", "60006000a000", "", 100000, True, False, {}),
        ("log-order", "602a600052600160206000a1600260206000a160206000f3", "", 100000, False, False, {}),
        ("return-at-16KiB", "6140006000f3", "", 200000, False, False, {}),
        ("return-over-16KiB", "6140016000f3", "", 200000, False, True, {}),
        ("logs-at-64", "60006000a0"*64+"00", "", 200000, False, False, {}),
        ("logs-over-64", "60006000a0"*65+"00", "", 200000, False, True, {}),
        ("slots-at-96", "6001605f5500", "", 100000, False, False,
                           {word(i):word(1) for i in range(95)}),
        ("slots-over-96", "600160605500", "", 100000, False, True,
                           {word(i):word(1) for i in range(96)}),
        ("calldata-at-49152", "3660005260206000f3", "ff"*49152, 100000, False, False, {}),
        ("declare-at-2M", "00", "", 2_000_000, False, False, {}),
    ]
    return rows

def checked_repo(repo):
    rev=subprocess.check_output(["git","-C",str(repo),"rev-parse","HEAD"],text=True).strip()
    if rev not in (BASE,DRAFT):
        raise ValueError("wrong source; use exact approved predecessor or #465 head")
    for name in ("qualification/osaka_candidate/reference.mjs",
                 "qualification/osaka_candidate/package-lock.json",
                 "sovereign_compute/forks.py", "sovereign_compute/fork_worker.py"):
        # Must reproduce exact tracked predecessor bytes, even in draft checkout.
        local=(repo/name).read_bytes()
        expected=subprocess.check_output(["git","-C",str(repo),"show",f"{BASE}:{name}"])
        if local!=expected:
            raise ValueError("modified predecessor source: "+name)
    return rev

def message_run(repo,geth):
    rev=checked_repo(repo)
    sys.path.insert(0,str(repo))
    from sovereign_compute import evm, forks
    from qualification.osaka_candidate import compare as ref
    here=repo/"qualification/osaka_candidate"
    if sha256((here/"package-lock.json").read_bytes()).hexdigest()!=LOCK:
        raise ValueError("wrong EthereumJS dependency lock")
    if json.loads((here/"node_modules/@ethereumjs/vm/package.json").read_bytes())["version"]!="10.1.3":
        raise ValueError("wrong EthereumJS version")
    if sha256(geth.read_bytes()).hexdigest()!=GETH_SHA:
        raise ValueError("wrong exact registered Geth evm")
    origin=evm.native_address(1)
    test_ptr=[]
    for label,code,data,gas,static,old_limit,storage in cases():
        q=ref.proposal(code,data=data,gas=gas,static=static)
        q["accounts"][TARGET]["storage"]=storage
        slots=sorted({ZERO,word(95),word(96),*storage})
        test_ptr.append((label,q,old_limit,slots))
    reference_input=[dict(name=label,request=q,addresses=[origin,TARGET],slots=slots)
                     for label,q,old_limit,slots in test_ptr]
    outputs=ref.client_run(["node",str(here/"reference.mjs")],data=reference_input)
    outputs.check_returncode()
    other=json.loads(outputs.stdout)
    observations=[]
    for label,q,old_limit,slots in test_ptr:
        # Geth run input has no static-call option in this registered adapter.
        # Use EthereumJS independently for static cases; do not miscompare.
        geth_result=None
        if not q["static"]:
            with TemporaryDirectory() as work:
                geth_result,proc=ref.geth(geth,q,Path(work))
            if geth_result is None:
                raise ValueError(f"missing Geth execution receipt: {label}")
        lookup=q["accounts"] | {origin:q["sender"]}
        query=dict(chain="0000000000000001"+"00"*24,tip=ZERO,actor=1,height=1,
                   static=q["static"],message=q["message"])
        # No admission bypass in signed ledger; this deliberately tests BARE worker.
        # Syntax/protocol admission is tested separately below.
        actual,access=forks._exchange(forks.OSAKA,query,lookup.get)
        expected=other[label]
        if actual=={"limit":True}:
            status=("KNOWN-LEGACY-LIMIT" if old_limit and expected["receipt"]["outcome"]=="success" and (geth_result is None or geth_result==ref.projection(expected["receipt"]))
                    else "UNEXPECTED-WORKER-LIMIT")
            observations.append(dict(name=label,status=status,reference=expected,
                                     actual=actual,geth=geth_result,accesses=len(access)))
            continue
        receipt=actual["receipt"]
        world=dict(q["accounts"])
        for addr,change in actual["records"].items():
            if change is None: world.pop(addr,None)
            else: world[addr]=change
        actual_target=world.get(TARGET)
        expected_target=expected["accounts"][TARGET]
        expected_target=dict(expected_target,storage={k:v for k,v in expected_target["storage"].items()
                                                        if v!=ZERO})
        # Deliberately exclude origin nonce: it is native envelope authority, not
        # a classical signed Ethereum transaction. Still compare origin balance.
        status=("MATCH" if receipt==expected["receipt"] and actual_target==expected_target
                and actual["balances"].get(origin,q["sender"]["balance"])==expected["accounts"][origin]["balance"]
                and not (set(world)-{TARGET}) and not old_limit
                and (geth_result is None or ref.projection(receipt)==geth_result) else "MISMATCH")
        observations.append(dict(name=label,status=status,receipt=receipt,reference_receipt=expected["receipt"],
              target=actual_target,reference_target=expected_target,geth=geth_result,accesses=len(access)))
    admission=[]
    for label,gas,data,allowed in [("gas-at-old-cap",2_000_000,"",True),
        ("gas-over-old-cap",2_000_001,"",False),("gas-at-osaka-tx-cap",CAP,"",False),
        ("calldata-at-old-cap",100000,"00"*49152,True),("calldata-over-old-cap",100000,"00"*49153,False)]:
        msg=dict(to=TARGET,code=evm.code_commitment("00"),data=data,gas=gas,value=0)
        try:
            evm.declared("evm_call",msg)
            accepted=True
            error=None
        except ValueError as exc:
            accepted=False; error=str(exc)
        admission.append(dict(name=label,expected=allowed,accepted=accepted,match=accepted==allowed,error=error))
    bad=[r["name"] for r in observations if r["status"] not in ("MATCH","KNOWN-LEGACY-LIMIT")]
    result={"scope":"bare EELS 2.20 Osaka worker vs EthereumJS 10.1.3 and Geth 1.17.11 (non-static); no native envelope, full tx, or block qualification",
             "source":rev,"source_lock":LOCK,"geth_sha256":GETH_SHA,"profile":forks.OSAKA,
             "profile_specification":forks.specification(forks.OSAKA),
             "cases":observations,"admission":admission,"unexpected":bad,
             "known_gaps":[r["name"] for r in observations if r["status"]=="KNOWN-LEGACY-LIMIT"],
             "result":"PASS-BOUNDED" if not bad and all(r["match"] for r in admission) else "FAIL"}
    return result

class RPC:
    def __init__(self,url):
        parsed=urlsplit(url)
        if parsed.scheme!="http" or parsed.hostname not in ("127.0.0.1","localhost","::1") or parsed.username:
            raise ValueError("disposable loopback Anvil only")
        self.url=url;self.counter=0
    def __call__(self,method,params=()):
        self.counter+=1
        body=json.dumps(dict(jsonrpc="2.0",id=self.counter,method=method,params=list(params))).encode()
        req=urllib.request.Request(self.url,body,headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req,timeout=45) as res:
            out=json.load(res)
        if out["id"]!=self.counter:
            raise ValueError("RPC id mismatch")
        return out
    def result(self,m,p=()):
        x=self(m,p)
        if "error" in x: raise ValueError(f"{m}: {x['error']}")
        return x["result"]

def anvil_run(url):
    """Full transaction *reference* probe, not native PQ or validator admission.
    Use isolated Anvil, Osaka fork, NO external network, disposable accounts.
    Refuse unsupported version/fork rather than changing its semantics.
    """
    r=RPC(url)
    version=r.result("web3_clientVersion")
    if "anvil" not in version.lower() or "1.3.1" not in version or int(r.result("eth_chainId"),16)!=31337:
        raise ValueError("wrong local reference")
    info=r.result("anvil_nodeInfo")
    if "osaka" not in json.dumps(info).lower():
        return {"result":"HOLD","reason":"Anvil reference does not independently advertise Osaka","version":version,"node_info":info}
    sender=r.result("eth_accounts")[0]
    target="0x"+TARGET
    empty="0x"+"55"*20
    r.result("anvil_setCode",[target,"0x00"])
    r.result("anvil_setCode",[empty,"0x"])
    evidence=[]
    def send(name,params,expected):
        response=r("eth_sendTransaction",[{"from":sender,**params}])
        receipt=r.result("eth_getTransactionReceipt",[response["result"]]) if "result" in response else None
        observed="refused" if receipt is None else ("success" if int(receipt["status"],16)==1 else "reverted")
        evidence.append(dict(name=name,expected=expected,observed=observed,match=observed==expected,
                             response=response,receipt=receipt))
        return receipt
    for g in (CAP-1,CAP,CAP+1):
        send("EIP7825-"+str(g),{"to":target,"gas":hex(g)},"success" if g<=CAP else "refused")
    for n in (49152,49153):
        init="60016000f3"+"00"*(n-5)
        send("EIP3860-"+str(n),{"data":"0x"+init,"gas":hex(8_000_000)},"success" if n<=49152 else "refused")
    for n in (24576,24577):
        init=f"61{n:04x}6000f3"
        send("EIP170-"+str(n),{"data":"0x"+init,"gas":hex(8_000_000)},"success" if n<=24576 else "reverted")
    for n in (0,32,256):
        data="00"*n
        cap=21000+10*n
        send("floor-minus-one-"+str(n),{"to":empty,"data":"0x"+data,"gas":hex(cap-1)},"refused")
        receipt=send("floor-exact-"+str(n),{"to":empty,"data":"0x"+data,"gas":hex(cap)},"success")
        if receipt is not None:
            evidence[-1]["match"] &= int(receipt["gasUsed"],16)==cap
    # Fixture-derived ABI revert exact data. This is local full JSON-RPC,
    # not execution-apis historical test fixture database.
    r.result("anvil_setCode",[target,"0x366000600037366000fd"])
    revert=r("eth_call",[{"from":sender,"to":target,"gas":"0x186a0","data":"0x"+REVERT_DATA},"latest"])
    evidence.append(dict(name="RPC-revert-data",expected="code3 + original bytes",response=revert,
                         match=revert.get("error",{}).get("code")==3 and
                           revert.get("error",{}).get("data")=="0x"+REVERT_DATA))
    return {"scope":"disposable Anvil reference transactions only (not SOVEREIGN)",
            "source_pins":[EEST_OLD,EEST_OSAKA,EXEC_APIS],"version":version,
            "node_info":info,"evidence":evidence,
            "result":"PASS-BOUNDED" if all(x["match"] for x in evidence) else "FAIL"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path)
    p.add_argument("--geth",type=Path)
    p.add_argument("--anvil")
    p.add_argument("--catalog",action="store_true")
    a=p.parse_args()
    if a.catalog:
        print(json.dumps([(x[0],len(x[1])//2,len(x[2])//2,x[3],x[4],x[5],len(x[6])) for x in cases()],indent=2))
        return
    if bool(a.repo)==bool(a.anvil): p.error("select exactly one reference path")
    if a.repo and not a.geth: p.error("--repo requires exact --geth executable")
    result=message_run(a.repo.resolve(),a.geth.resolve()) if a.repo else anvil_run(a.anvil)
    print(json.dumps(result,sort_keys=True,indent=2))
    if result["result"]!="PASS-BOUNDED":
        sys.exit(1)

if __name__=="__main__":
    main()
