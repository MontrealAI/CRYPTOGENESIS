"""Original Ethereum fixture runner. Requires verified official EEST archive and Geth.
Compares original expected Ethereum full transaction results, separately from
the native policy's limited legacy/no-access-list admission calculation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory

ARCHIVES={
    "tests@v21.0.3":("46bd48fb71a23da084218fe856fe442ab0c8d00c85c1c1aead0d2a965804fd24","391d8a05d5cb182542ac7e7330c858b6ee03f990"),
    "v4.5.0":("58afb92a0075a2cb7c4dec1281f7cb88b21b02afbedad096b580f3f8cc14c54c","7abf18e1ad5970232cf2646481024d8922194ec3"),
    "v5.4.0":("92cf1b47ad12fb27163261fc3c1cea5df72439cab507983d06b56c94f8741909","88e9fb8f10ed89805aa3110d0a2cd5dcadc19689"),
}
GETH="80059f4a313234c29efdf86b3eacb3b8abf20c432cb50a1d867f8e0f37f29ed8"
FAMILIES=("eip7825_transaction_gas_limit_cap","eip7623_increase_calldata_cost","eip3860_initcode")
CAP=1<<24

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def scan(archive,tag):
    """One deterministic state test each family/fork/outcome. No extraction
    of archive paths, no unbounded fixture members, no altered expected value."""
    chosen={}
    oversized=[]
    with tarfile.open(archive,"r|gz") as t:
        for entry in t:
            if not entry.isfile() or "state_tests/" not in entry.name or not entry.name.endswith(".json"):
                continue
            family=next((x for x in FAMILIES if x in entry.name),None)
            if family is None: continue
            if entry.size>16*1024*1024:
                oversized.append(entry.name)
                continue
            raw=t.extractfile(entry).read()
            member=hashlib.sha256(raw).hexdigest()
            for name,record in json.loads(raw).items():
                if not isinstance(record,dict) or "post" not in record or "transaction" not in record: continue
                for fork in ("Shanghai","Prague","Osaka"):
                    if fork not in record["post"]: continue
                    if family==FAMILIES[0] and fork not in ("Prague","Osaka"): continue
                    if family==FAMILIES[1] and fork not in ("Prague","Osaka"): continue
                    for i,expected in enumerate(record["post"][fork]):
                        err=expected.get("expectException")
                        key=(family,fork,"invalid" if err else "valid")
                        # Lexical member/case/index deterministic, one each.
                        order=(entry.name,name,i)
                        if key in chosen and chosen[key]["order"]<=order: continue
                        chosen[key]={"order":order,"member_sha256":member,
                          "member":entry.name,"name":name,"fork":fork,
                          "original_fixture_sha256":hashlib.sha256(json.dumps(record,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
                          "expected":expected,"selected_record":{**record,"post":{fork:[expected]}}}
    if not chosen: raise ValueError("no matching official fixture family")
    return chosen,oversized

def legacy_admission(row):
    """Limited independent arithmetic, never asserts whole Ethereum validity."""
    tx=row["selected_record"]["transaction"]
    post=row["expected"]; index=post["indexes"]; fork=row["fork"]
    if any(k in tx for k in ("accessLists","authorizationList","authorizationLists",
                              "blobVersionedHashes","maxFeePerBlobGas","maxPriorityFeePerGas","maxFeePerGas")):
        return {"status":"UNSUPPORTED-NATIVE-ENVELOPE"}
    try:
        data=bytes.fromhex(tx["data"][index["data"]].removeprefix("0x"))
        gas=int(tx["gasLimit"][index["gas"]],16)
    except (KeyError,ValueError,IndexError,TypeError):
        return {"status":"UNSUPPORTED-FIXTURE-SHAPE"}
    creating=tx.get("to","") in ("","0x",None)
    tokens=sum(1 if b==0 else 4 for b in data)
    intrinsic=21000+4*tokens+(32000+2*((len(data)+31)//32) if creating else 0)
    floor=21000+10*tokens if fork in ("Prague","Osaka") else 0
    reasons=[]
    if fork=="Osaka" and gas>CAP: reasons.append("EIP7825")
    if creating and len(data)>49152: reasons.append("EIP3860")
    if gas<max(intrinsic,floor): reasons.append("intrinsic/calldata-floor")
    err=post.get("expectException")
    # Only map errors that unambiguously fall inside the three tested rules.
    supported=("GAS_LIMIT_EXCEEDS_MAXIMUM","INITCODE_SIZE_EXCEEDED","INTRINSIC_GAS_TOO_LOW",
               "INTRINSIC_GAS_BELOW_FLOOR","GAS_LIMIT_BELOW_INTRINSIC")
    if err and not any(x in str(err) for x in supported):
        return {"status":"OUTSIDE-ADMISSION-SCOPE","fixture_error":err,"our_reasons":reasons}
    return {"status":"MATCH" if bool(err)==bool(reasons) else "MISMATCH",
            "gas":gas,"intrinsic":intrinsic,"floor":floor,"data_bytes":len(data),
            "fixture_error":err,"our_reasons":reasons}

def verify(archive,tag,geth):
    expected,source=ARCHIVES[tag]
    if digest(archive)!=expected or digest(geth)!=GETH: raise ValueError("wrong archive or exact reference binary")
    selected,oversized=scan(archive,tag)
    observations=[]
    with TemporaryDirectory() as work:
        for i,(key,row) in enumerate(sorted(selected.items())):
            p=Path(work)/f"official-{i}.json"
            p.write_text(json.dumps({row["name"]:row["selected_record"]}))
            run=subprocess.run([str(geth),"statetest",str(p)],capture_output=True,timeout=180)
            try: raw=json.loads(run.stdout)
            except (ValueError,TypeError): raw=None
            valid=isinstance(raw,list) and len(raw)==1 and raw[0].get("pass") is True and raw[0].get("fork")==row["fork"]
            root=raw[0].get("stateRoot") if valid else None
            expected_root=row["expected"].get("hash")
            root_match=(root.lower()==expected_root.lower()) if isinstance(root,str) and isinstance(expected_root,str) else None
            if root_match is False: valid=False
            admission=legacy_admission(row)
            observations.append({k:v for k,v in row.items() if k not in ("selected_record","order")} |
                                dict(family=key[0],result="MATCH" if valid and run.returncode==0 else "FAIL",
                                observed_root=root,expected_root=expected_root,root_match=root_match,
                                reference_exit=run.returncode,reference_rows=raw,legacy_admission=admission,
                                stderr=run.stderr.decode(errors="replace")[-3000:]))
    families={r["family"] for r in observations}
    required=set(FAMILIES if tag=="v5.4.0" else FAMILIES[1:])
    bad=[r["name"] for r in observations if r["result"]!="MATCH" or
         r["legacy_admission"]["status"]=="MISMATCH"]
    return {"scope":"official original Ethereum state/transaction fixture subsets evaluated with registered Geth; native policy arithmetic only where supported; NO native full transaction conformance",
      "archive_tag":tag,"archive_sha256":expected,"fixture_source":source,"geth_sha256":GETH,
      "covered_families":sorted(families),"missing_families":sorted(required-families),
      "oversized_skipped_members":oversized,"case_count":len(observations),
      "original_root_comparisons":sum(r["root_match"] is not None for r in observations),
      "cases":observations,"failures":bad,
      "result":"PASS-BOUNDED" if not bad and required<=families else "HOLD-OR-FAIL"}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--tag",choices=ARCHIVES,required=True)
    p.add_argument("--geth",type=Path,required=True)
    a=p.parse_args()
    result=verify(a.archive.resolve(),a.tag,a.geth.resolve())
    print(json.dumps(result,sort_keys=True,indent=2))
    raise SystemExit(0 if result["result"]=="PASS-BOUNDED" else 1)
