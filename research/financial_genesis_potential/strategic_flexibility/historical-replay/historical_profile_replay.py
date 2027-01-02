"""Read-only exact-source dispatcher for historical strategic/necessity TEST research.

This is not a consensus upgrade or a live enrollment mechanism. No signing, wallet
storage, network operation, authorization or receipt translation is performed.
"""
from pathlib import Path,PurePosixPath
from hashlib import sha256
import argparse,json,os,subprocess,sys,tempfile

PROFILES={
    ("strategic-allocation-valueless-research-v1","043091885fbb1d79bb4953f19ae6ff90d97bb5439d3f66979816007ebd7650fa"): {
        "d62e12d5231a801055a6857c83c853f32d62070013b77e89e333d8a0e0b06b34":"original v1 3ca62834",
        "492e5beaec75016e6adb1213272bfcf2a42b44187c35f6e71ce660aa80ce2e59":"public bb48 + exact preaward patch (independently replayed H5/H10)",
    },
    ("strategic-allocation-valueless-research-v2","110e1a6357c527dce6cbb3e142559811887998d25f91e71dd9ad103e2a77a3df"): {
        "bc370cef6871ef2e72ac32a5ec96b76fea5441fa7a966ff22572fc308db3f5b3":"original v2 5c0edbde",
        "b0c5491749e9bce7c9ceafc0464bc0dfa3f04ee88e10c762475c56b56dfc9eb7":"public bb48 + exact strategic-v2 patch",
    },
    ("c1-native-valueless-decay-research-v2","5831d763f5f88d33dfbbfbd5b01eb937670a9ee24a6eb96381375cd3da1ab604"): {
        "afa0500e205ffdd1c9679f50f673a2fb7f2eafe99b1dd10efaf46d43f8367493":"original combined 61f55559",
        "3b9460dbe00a59ba1e38980c706eed02e2ca6d84f6169df5f8b52b6ba3c46b79":"public bb48/a5ca equivalent runtime closure",
    },
}
# Explicit research closure review completed for the v1 derived source (H5/H10 replay).
UNRUN=set()
DIRECTORIES=("cryptogenesis","qualification","sovereign_compute")
MAX_JSON=2*1024*1024 # exact admitted historical native codec envelope
REVIEWED_LOCAL_LIBCRYPTO="95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab"

def require(ok,message):
    if not ok:raise ValueError(message)
def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def hash_bytes(data):
    return sha256(data).hexdigest()
def unique_pairs(items):
    result={}
    for key,value in items:
        require(key not in result,"duplicate JSON member")
        result[key]=value
    return result
def decode(data):
    return json.loads(data,object_pairs_hook=unique_pairs,parse_constant=lambda c:(_ for _ in ()).throw(ValueError("non-finite JSON")))
def valid_digest(x):
    return type(x) is str and len(x)==64 and all(c in "0123456789abcdef" for c in x)
def bounded_read(root,name,limit):
    require(type(name) is str and "\\" not in name,"unsafe path")
    p=PurePosixPath(name)
    require(not p.is_absolute() and p.as_posix()==name and ".." not in p.parts and "." not in p.parts,"unsafe path")
    full=root.joinpath(*p.parts)
    require(full.resolve()==full and full.is_file(),"missing, nonregular or symlinked member "+name)
    with full.open("rb") as stream:
        data=stream.read(limit+1)
    require(len(data)<=limit,"oversized member "+name)
    return data

def profile(genesis):
    require(type(genesis) is dict and genesis.get("native_asset")=={"symbol":"TEST","decimals":9} and "financial_authority" not in genesis,"explicit valueless TEST without financial authority required")
    fields=set(genesis)&{"strategic_allocation_research","potential_research"}
    require(len(fields)==1,"exactly one historical research profile required")
    if "strategic_allocation_research" in fields:
        i=genesis["strategic_allocation_research"]["instrument"]
        pins=i["source_sha256"]
    else:
        i=genesis["potential_research"]
        pins=i["candidate_source_sha256"]
    require(type(pins) is dict and all(valid_digest(v) for v in pins.values()),"invalid enrolled source map")
    token=(i["profile"],hash_bytes(encoded(pins)))
    require(token in PROFILES,"unknown exact historical source profile")
    return token,pins

def source_inventory(root, manifest=None):
    root=Path(root).resolve()
    if manifest is None:
        names=subprocess.check_output(["git","-C",str(root),"ls-files","-z","--",*DIRECTORIES,"pyproject.toml"]).decode().split("\0")[:-1]
        new="cryptogenesis/strategic_allocation_research.py"
        if (root/new).is_file() and new not in names:names.append(new)
    else:
        require(type(manifest) is dict and all(valid_digest(v) for v in manifest.values()),"invalid source inventory")
        names=list(manifest)
    require(1318<=len(names)<=1319 and len(set(names))==len(names),"unknown source inventory count")
    data={}
    for name in names:
        p=PurePosixPath(name)
        require(name=="pyproject.toml" or len(p.parts)>=2 and p.parts[0] in DIRECTORIES,"source member outside admitted closure")
        data[name]=bounded_read(root,name,MAX_JSON)
    inv={n:hash_bytes(b) for n,b in data.items()}
    require(manifest is None or inv==manifest,"source file differs from its supplied inventory")
    return inv,data

def authenticate(genesis,inv):
    token,pins=profile(genesis)
    require(all(inv.get(n)==v for n,v in pins.items()),"enrolled source file differs")
    full=hash_bytes(encoded(inv))
    require(full in PROFILES[token] and full not in UNRUN,"unapproved exact runtime closure")
    return {"profile":token[0],"enrolled_source_map":token[1],"runtime_closure":full,
            "runtime_members":len(inv),"scope":PROFILES[token][full]}

def retained_history(root,expected):
    root=Path(root).resolve()
    require(valid_digest(expected),"independently held terminal head SHA256 required")
    genesis=bounded_read(root,"genesis.json",MAX_JSON)
    summary=bounded_read(root,"summary.json",MAX_JSON)
    record=decode(summary);head=record["head"]
    require(set(head)=={"chain_id","height","block_id","state_root"} and hash_bytes(encoded(head))==expected,
            "terminal head is not the independently held commitment")
    require(type(head["height"]) is int and head["height"]>=1,"invalid authenticated terminal height")
    # Strict scope to these historic archives. No scan of other files or key stores.
    data={"genesis.json":genesis,"summary.json":summary}
    for n in range(1,head["height"]+1):
        name=f"seal-{n}.json"
        data[name]=bounded_read(root,name,MAX_JSON)
    return decode(genesis),data

# This exact code executes only after its source closure and detached head are authenticated.
WORKER=r'''
import sys,json,pathlib,hashlib
source,root,expected,lib=sys.argv[1:]
sys.path.insert(0,source)
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head
from qualification.unified_network import StandardCrypto
from cryptogenesis import sdk
from cryptogenesis.codec import loads
p=pathlib.Path(root)
read=lambda n:loads((p/n).read_bytes())
g=read("genesis.json");s=read("summary.json");head=s["head"]
digest=lambda x:hashlib.sha256(json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).hexdigest()
if digest(head)!=expected:raise ValueError("staged head differs")
h=NativeHistory(g,head["chain_id"],lambda n:read(f"seal-{n}.json"),backend=StandardCrypto(memory_library=lib))
try:
    l,blocks=h.advance(head["height"],head["block_id"])
    transactions=[tx for block in blocks for tx in block["body"]["transactions"]]
    receipts=0
    if state_head(l)!=head:raise ValueError("native root/head differs")
    if "strategic_allocation_research" in g:
        if l.state["strategic_allocation_research"]!=s["state"] or sdk.native_supply(l)!=s["circulation"]:
            raise ValueError("strategic reconciliation differs")
        personal=g["strategic_allocation_research"]["instrument"]["personal"]
        if l.state["accounts"][personal]["balance"]!=s["personal"] or s["personal"]!=52200000*10**9:
            raise ValueError("protected personal holding differs")
        for lot,claim in l.state["strategic_allocation_research"]["claims"].items():
            if claim["status"]!="paid":continue
            matches=[tx for tx in transactions if tx["body"]["kind"]=="strategic_test_action"
                and tx["body"]["payload"]["action"]=="settle"
                and tx["body"]["payload"]["input"]=={"lot":lot,"proof":claim["instruction"]}]
            if len(matches)!=1:raise ValueError("original earned settlement receipt must occur exactly once")
            receipts+=1
        account=personal
    else:
        if sdk.native_supply(l)!=s["supply"] or l.state["accounts"]["Owner"]["balance"]!=s["founder_balance"] or s["founder_balance"]!=52200000*10**9:
            raise ValueError("necessity reconciliation differs")
        from cryptogenesis import potential_research as policy
        for ref in ("SEC","ECO"):
            matches=[tx for tx in transactions if tx["body"]["kind"]=="potential_test_action"
                and tx["body"]["payload"]["action"]=="settle"
                and tx["body"]["payload"]["input"]==policy.BOOK[ref]["receipt"]]
            if len(matches)!=s["retained_"+ref+"_receipt_matches"]:raise ValueError("original necessity receipt mismatch")
            receipts+=len(matches)
        account="Supplier"
    proof=sdk.balance_proof(l,account)
    verified=sdk.verify_balance_proof(proof,chain_id=head["chain_id"],height=head["height"],tip=head["block_id"],
                                     state_root=head["state_root"],account=account)
    if int(verified)!=l.state["accounts"][account]["balance"]:raise ValueError("wallet balance proof differs from native state")
    if account=="Supplier" and verified!=str(s["wallet_balance_proof"]):raise ValueError("retained wallet proof differs")
    print(json.dumps({"verified_height":l.height,"personal_preserved":True,"native_supply":sdk.native_supply(l),
        "terminal_verified":True,"settlement_receipts":receipts,"wallet_balance_proof_verified":True,"scope":"historical keyless TEST replay; no activation or authority"}))
finally:h.close()
'''

def checked_libcrypto(lib,expected):
    require(valid_digest(expected),"independently reviewed local library SHA256 required")
    binary=Path(lib).resolve().read_bytes()
    require(hash_bytes(binary)==expected,"local cryptographic dependency differs")
    return binary

def dispatch(source,history,expected,lib,manifest=None,lib_pin=REVIEWED_LOCAL_LIBCRYPTO):
    g,records=retained_history(history,expected)
    inv,data=source_inventory(source,manifest)
    result=authenticate(g,inv)
    binary=checked_libcrypto(lib,lib_pin)
    # Execute only the verified captured bytes, not the mutable caller checkout.
    with tempfile.TemporaryDirectory(prefix="sovereign-historical-") as d:
        stage=Path(d).resolve()
        for folder,files in (("source",data),("history",records)):
            for n,b in files.items():
                dest=stage/folder/n
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(b)
        lib=stage/"libcrypto.so.3"
        lib.write_bytes(binary)
        worker=subprocess.run([sys.executable,"-IBS","-c",WORKER,str(stage/"source"),str(stage/"history"),expected,str(lib)],
            check=True,capture_output=True,text=True,timeout=300,env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"})
    result["crypto_library_sha256"]=lib_pin
    result["replay"]=decode(worker.stdout)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True,type=Path)
    p.add_argument("--history",required=True,type=Path)
    p.add_argument("--head-sha256",required=True)
    p.add_argument("--libcrypto",default="/lib/x86_64-linux-gnu/libcrypto.so.3")
    p.add_argument("--libcrypto-sha256",default=REVIEWED_LOCAL_LIBCRYPTO,help="externally reviewed local libcrypto pin, not a source of trust by itself")
    p.add_argument("--source-inventory",type=Path)
    a=p.parse_args()
    manifest=decode(a.source_inventory.read_bytes()) if a.source_inventory else None
    print(json.dumps(dispatch(a.source,a.history,a.head_sha256,a.libcrypto,manifest,a.libcrypto_sha256),sort_keys=True,indent=2))
