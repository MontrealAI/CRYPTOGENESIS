"""Produce a feasible public range schedule as evidence of reachable supply for one pinned receiver."""

import argparse
import json
import os
from pathlib import Path
import warnings

# Enforce the original single-CPU contract before importing numerical providers.
for _var in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[_var]="1"


def witness(case):
    if case.get("schema")!="sovereign.civilization.recovery-case.v1" or len(case["receivers"])!=1:
        raise ValueError("one enrolled receiver is required")
    receiver,=case["receivers"]
    demand=sorted(set(receiver["want"])-set(receiver["have"]))
    if not demand:
        return {"status":"complete","requests":[]}
    routes=[]
    # Preserve all legal receiver-visible whole-member ranges, including paid intermediate bytes.
    for si,source in enumerate(case["offers"]):
        if not source["available"] or receiver["id"] not in source["recipients"]:
            continue
        members=sorted(source["members"],key=lambda x:x["offset"])
        for first in range(len(members)):
            covered=set()
            start=members[first]["offset"]
            for last in range(first,len(members)):
                m=members[last]
                if m["id"] in demand and (m["codec"]!="zstd-dict" or m["base"] in receiver["have"]):
                    covered.add(m["id"])
                end=m["offset"]+m["length"]
                charge=end-start+source["fixed_bytes"]
                if charge>source["wire_cap"] or charge>case["budget_bytes"]:
                    break
                if covered:
                    routes.append((si,start,end-start,charge,frozenset(covered)))
    unserved={"status":"infeasible","unserved":[{"receiver":receiver["id"],"target":t} for t in demand]}
    if not routes or not set(demand)<=set.union(set(),*(set(r[4]) for r in routes)):
        return unserved
    import numpy as np
    from scipy.optimize import Bounds,LinearConstraint,milp
    from scipy.sparse import lil_matrix

    source_count=len(case["offers"])
    matrix=lil_matrix((len(demand)+source_count+1,len(routes)),dtype=float)
    for j,(provider,_,_,charge,targets) in enumerate(routes):
        for target in targets:
            matrix[demand.index(target),j]=1
        matrix[len(demand)+provider,j]=charge
        matrix[-1,j]=charge
    lo=np.array([1]*len(demand)+[0]*(source_count+1))
    hi=np.array([np.inf]*len(demand)+[o["wire_cap"] for o in case["offers"]]+[case["budget_bytes"]])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="Unrecognized options detected.*threads",category=RuntimeWarning)
        result=milp(np.ones(len(routes)),integrality=np.ones(len(routes)),bounds=Bounds(0,1),
                    constraints=LinearConstraint(matrix.tocsc(),lo,hi),
                    options={"threads":1,"mip_rel_gap":0.0,"time_limit":20})
    if result.status==2:
        return unserved
    if result.status!=0 or result.x is None:
        raise RuntimeError("conventional feasibility witness was not certified within its limit")
    asked=[]; recovered=set(); use=[0]*source_count
    for chosen,(source,start,length,charge,covers) in zip(result.x,routes,strict=True):
        if chosen<=0.5:continue
        asked.append({"offer":case["offers"][source]["id"],"offset":start,"length":length,"recipients":[receiver["id"]]})
        recovered.update(covers);use[source]+=charge
    if not set(demand)<=recovered or sum(use)>case["budget_bytes"] or any(cost>s["wire_cap"] for cost,s in zip(use,case["offers"],strict=True)):
        raise ValueError("conventional solver schedule failed exact integer reachability verification")
    asked.sort(key=lambda r:(r["offer"],r["offset"],r["length"]))
    return {"status":"complete","requests":asked}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    a.output.write_text(json.dumps(witness(json.loads(a.case.read_bytes())),sort_keys=True,separators=(",",":"))+"\n")
