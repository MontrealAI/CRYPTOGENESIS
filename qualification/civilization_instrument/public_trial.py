"""Operate the parent on only public examples and authenticate the actual decoded bytes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import zstandard as zstd
from qualification.civilization_instrument.parent import solution

ROOT=Path(__file__).resolve().parents[2]
ARCHIVE=ROOT/"evidence/civilization-instrument/training-objects.zip"


def h(b): return sha256(b).hexdigest()


def main(out):
    out.mkdir(parents=True,exist_ok=True)
    with ZipFile(ARCHIVE) as z:
        selected=["domain-seals-00000001.json","domain-seals-00000002.json","domain-head.json","populated-head.json"]
        raw={n:z.read(n) for n in selected}
    basis,wish,small,other=selected
    dictionary=zstd.ZstdCompressionDict(raw[basis],dict_type=zstd.DICT_TYPE_RAWCONTENT)
    delta=zstd.ZstdCompressor(level=5,dict_data=dictionary).compress(raw[wish])
    compressed=zstd.ZstdCompressor(level=5).compress(raw[wish])
    headers, packs = [], {}
    def offer(name, fee, rows):
        body=bytearray();m=[]
        for target,codec,data in rows:
            if body: body.extend(b"\0"*19)
            item={"id":target,"codec":codec,"offset":len(body),"length":len(data),"representation_sha256":h(data)}
            if codec=="zstd-dict":item["base"]=basis
            m.append(item);body.extend(data)
        packs[name]=bytes(body)
        headers.append({"id":name,"sha256":h(body),"bytes":len(body),"available":True,"fixed_bytes":fee,
                        "wire_cap":len(body)+fee*len(rows),"recipients":["field-team"],"members":m})
    offer("literal-archive",311,[(n,"raw",raw[n]) for n in selected])
    offer("compressed-service",157,[(wish,"zstd",compressed),(small,"raw",raw[small]),(other,"raw",raw[other])])
    offer("stored-delta-service",101,[(wish,"zstd-dict",delta),(small,"raw",raw[small]),(other,"raw",raw[other])])
    case={"schema":solution.SCHEMA,"case_id":"public-parent-operation","stage":"parent","budget_bytes":1000000,
          "receivers":[{"id":"field-team","have":[basis],"want":[wish,small,other]}],
          "targets":[{"id":k,"sha256":h(v),"bytes":len(v)} for k,v in raw.items()],"offers":headers}
    def run(c):
        plan=solution.solve(c)
        if plan["status"]!="complete":return {"status":plan["status"],"unserved":plan["unserved"]}
        decoded={n:raw[n] for n in c["receivers"][0]["have"]}; body_bytes=framing=0;received={}
        for request in plan["requests"]:
            o=next(o for o in c["offers"] if o["id"]==request["offer"]); blob=packs[o["id"]]
            assert h(blob)==o["sha256"] and o["available"]
            start=request["offset"];stop=start+request["length"]; payload=blob[start:stop]
            body_bytes+=len(payload);framing+=o["fixed_bytes"]
            for m in o["members"]:
                if not (start<=m["offset"] and m["offset"]+m["length"]<=stop):continue
                stored=payload[m["offset"]-start:m["offset"]-start+m["length"]]
                assert h(stored)==m["representation_sha256"]
                if m["codec"]=="zstd-dict":
                    if m["base"] not in c["receivers"][0]["have"]:continue
                    base=zstd.ZstdCompressionDict(decoded[m["base"]],dict_type=zstd.DICT_TYPE_RAWCONTENT)
                    decoded[m["id"]]=zstd.ZstdDecompressor(dict_data=base).decompress(stored)
                elif m["codec"]=="zstd":
                    decoded[m["id"]]=zstd.ZstdDecompressor().decompress(stored)
                else:
                    decoded[m["id"]]=stored
                assert decoded[m["id"]]==raw[m["id"]]
        with tempfile.TemporaryDirectory() as tmp:
            for n in c["receivers"][0]["want"]:
                p=Path(tmp)/n;p.write_bytes(decoded[n]);received[n]=h(p.read_bytes())
        return {"status":"complete","request_count":len(plan["requests"]),"requests":plan["requests"],
                "payload_bytes":body_bytes,"framing_bytes":framing,"wire_bytes":body_bytes+framing,
                "receiver_outputs_sha256":received}
    first=run(case)
    cap=deepcopy(case);cap["budget_bytes"]=first["wire_bytes"]-1
    unavailable=deepcopy(case);unavailable["offers"][2]["available"]=False
    no_base=deepcopy(case);no_base["receivers"][0]["have"]=[]
    warm=deepcopy(case);warm["receivers"][0]["have"]=selected
    report={"primary":first,"one_byte_below":run(cap),"parent_source_unavailable":run(unavailable),"basis_absent":run(no_base),
            "all_held":run(warm),"raw_target_bytes":sum(len(raw[n]) for n in case["receivers"][0]["want"]),
            "whole_public_source_bytes":ARCHIVE.stat().st_size,"examples":"constructor-operated public training only"}
    assert report["one_byte_below"]["status"]=="infeasible" and report["all_held"]["wire_bytes"]==0
    assert report["basis_absent"]["wire_bytes"]>=first["wire_bytes"] and report["parent_source_unavailable"]["wire_bytes"]>=first["wire_bytes"]
    rid,need,_,caps,options=solution.ranges(case)
    milp=solution.exact_milp(options,caps,case["budget_bytes"],len(need))
    assert milp is not None and sum(options[i][1] for i in milp)==first["wire_bytes"]
    report["scipy_HiGHS_exact_primary_bytes"]=first["wire_bytes"]
    rng=random.Random(412653)
    matched=0
    for i in range(80):
        x=deepcopy(case)
        x["offers"][rng.randrange(3)]["available"]=bool(rng.randrange(2))
        x["receivers"][0]["have"]=[n for n in selected if rng.randrange(4)==0]
        x["receivers"][0]["want"]=[n for n in selected if rng.randrange(2)]
        for offer in x["offers"]:
            offer["fixed_bytes"]=rng.choice([0,17,1000])
            offer["wire_cap"]=rng.choice([1000,70000,1000000])
        x["budget_bytes"]=rng.choice([100,600,10000,60000,800000])
        _,items,_,limits,candidates=solution.ranges(x)
        if not items:
            assert run(x)["wire_bytes"]==0
        elif candidates:
            route=solution.solve(x);oracle=solution.exact_milp(candidates,limits,x["budget_bytes"],len(items))
            assert (oracle is None)==(route["status"]=="infeasible")
            if oracle is not None:assert run(x)["wire_bytes"]==sum(candidates[i][1] for i in oracle)
        else:assert solution.solve(x)["status"]=="infeasible"
        matched+=1
    report["public_varied_cases_checked"]=matched
    mal=deepcopy(case);mal["offers"][0]["members"][0]["representation_sha256"]="0"*64
    try:solution.solve(mal)
    except ValueError:report["malformed_raw_pin_refused"]=True
    else:raise ValueError("accepted incorrect raw representation")
    for name,data in (("public-parent-case.json",case),("public-parent-operation.json",report)):
        (out/name).write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:report[k] for k in ("raw_target_bytes","public_varied_cases_checked","scipy_HiGHS_exact_primary_bytes")}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
