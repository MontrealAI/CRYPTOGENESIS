"""Find a minimum-transfer, separately metered recovery plan for one authenticated receiver."""

import argparse
import json
import os
from pathlib import Path
import re
import time
import warnings

SCHEMA = "sovereign.civilization.recovery-case.v1"
SHA = re.compile(r"[0-9a-f]{64}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def natural(value):
    return type(value) is int and value >= 0


def unique(items, name):
    require(isinstance(items, list) and all(isinstance(x, str) and x for x in items), name)
    require(len(set(items)) == len(items), name + " contains duplicates")
    return set(items)


def indexed(items, limit, name):
    require(isinstance(items, list) and len(items) <= limit and all(isinstance(x, dict) for x in items), name)
    unique([x.get("id") for x in items], name)
    return {x["id"]: x for x in items}


def ranges(case):
    require(case.get("schema") == SCHEMA and case.get("stage") == "parent", "single-receiver parent case required")
    require(natural(case["budget_bytes"]), "invalid wire budget")
    targets = indexed(case["targets"], 16, "targets")
    for row in targets.values():
        require(natural(row["bytes"]) and isinstance(row["sha256"], str) and SHA.fullmatch(row["sha256"]), "invalid target pin")
    endpoints = indexed(case["receivers"], 1, "receivers")
    require(len(endpoints) == 1, "one endpoint is required")
    rid, receiver = next(iter(endpoints.items()))
    have = unique(receiver["have"], "authenticated holdings")
    want = unique(receiver["want"], "owner request")
    require((have | want) <= targets.keys(), "unregistered target")
    missing = sorted(want - have)
    bits = {name: 1 << n for n, name in enumerate(missing)}
    offers = indexed(case["offers"], 16, "offers")
    ids, caps, options = [], [], []
    for label, offer in offers.items():
        size, fee, cap = (offer[k] for k in ("bytes", "fixed_bytes", "wire_cap"))
        require(all(natural(x) for x in (size, fee, cap)) and type(offer["available"]) is bool, "invalid source bounds")
        require(isinstance(offer["sha256"], str) and SHA.fullmatch(offer["sha256"]), "invalid source pin")
        audience = unique(offer["recipients"], "source audience")
        require(audience <= endpoints.keys(), "unknown receiver on source route")
        entries = offer["members"]
        require(isinstance(entries, list) and len(entries) <= 12, "invalid member inventory")
        prior, useful = 0, []
        for m in sorted(entries, key=lambda x: x["offset"]):
            start, length = m["offset"], m["length"]
            require(natural(start) and type(length) is int and length > 0 and prior <= start < start+length <= size,
                    "overlapping or out-of-bounds source member")
            prior = start + length
            require(m["id"] in targets and m["codec"] in ("raw", "zstd", "zstd-dict")
                    and isinstance(m["representation_sha256"], str) and SHA.fullmatch(m["representation_sha256"]),
                    "unknown target or representation")
            if m["codec"] == "raw":
                require(length == targets[m["id"]]["bytes"] and m["representation_sha256"] == targets[m["id"]]["sha256"],
                        "literal member differs from its owner commitment")
            eligible = True
            if m["codec"] == "zstd-dict":
                require(m.get("base") in targets, "unknown dictionary basis")
                eligible = m["base"] in have
            if eligible and m["id"] in bits:
                useful.append((start, prior, bits[m["id"]]))
        if not offer["available"] or rid not in audience or not useful:
            continue
        index = len(ids)
        ids.append(label)
        caps.append(cap)
        best = {}
        # Shrinking a range to its first/last required decodable member preserves all
        # useful contents. Headers and intervening unused or compressed bytes still count.
        for i, (start, _, _) in enumerate(useful):
            coverage = 0
            for _, end, bit in useful[i:]:
                coverage |= bit
                cost = end - start + fee
                if cost > min(cap, case["budget_bytes"]):
                    break
                row = (cost, start, end-start)
                if coverage not in best or row < best[coverage]:
                    best[coverage] = row
        for mask, (cost, start, length) in best.items():
            # This dominance rule compares choices on the very same capped source.
            if any(other != mask and (other | mask) == other and value[0] <= cost for other, value in best.items()):
                continue
            options.append((mask, cost, index, start, length))
    return rid, missing, ids, caps, options


class SearchLimit(Exception):
    pass


def exact_search(options, caps, budget, count):
    goal = (1 << count) - 1
    by_bit = [[i for i,row in enumerate(options) if row[0] & (1<<j)] for j in range(count)]
    if any(not rows for rows in by_bit):
        return None
    used, selected = [0] * len(caps), []
    best_cost, best_plan = budget + 1, None
    remembered = {}
    binding = [i for i,c in enumerate(caps) if c < budget]
    calls = 0
    end = time.monotonic()+0.75
    def visit(mask, cost):
        nonlocal best_cost, best_plan, calls
        calls += 1
        if calls % 128 == 0 and (calls > 20000 or time.monotonic() > end):
            raise SearchLimit
        if cost >= best_cost:
            return
        if mask == goal:
            best_cost, best_plan = cost, tuple(selected)
            return
        key = (mask, *(used[i] for i in binding))
        if remembered.get(key, budget+1) <= cost:
            return
        remembered[key] = cost
        chosen = None
        bound = 0
        for j, items in enumerate(by_bit):
            if mask & (1 << j):
                continue
            allowed = [i for i in items if cost + options[i][1] < best_cost and
                       used[options[i][2]] + options[i][1] <= caps[options[i][2]]]
            if not allowed:
                return
            bound = max(bound, min(options[i][1] for i in allowed))
            if chosen is None or len(allowed) < len(chosen):
                chosen = allowed
        if cost + bound >= best_cost:
            return
        chosen.sort(key=lambda i: (options[i][1] / (options[i][0] & ~mask).bit_count(), options[i][1], i))
        for i in chosen:
            cover, price, offer, _, _ = options[i]
            used[offer] += price
            selected.append(i)
            visit(mask | cover, cost + price)
            selected.pop()
            used[offer] -= price
    visit(0,0)
    return best_plan


def exact_milp(options, caps, budget, n):
    for environment in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[environment] = "1"
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import coo_matrix

    coefficients = [row[1] for row in options]
    # Large integers outside exact IEEE double representation stay on the integer route.
    require(max([budget,*caps,*coefficients]) <= (1 << 50), "numeric range outside calibrated HiGHS fallback")
    rows, cols, vals = [], [], []
    for col, (mask,cost,offer,_,_) in enumerate(options):
        for j in range(n):
            if mask & (1<<j):
                rows.append(j);cols.append(col);vals.append(1)
        rows.extend([n+offer,n+len(caps)]); cols.extend([col,col]); vals.extend([cost,cost])
    shape=(n+len(caps)+1,len(options))
    matrix=coo_matrix((vals,(rows,cols)),shape=shape).tocsc()
    lower=np.asarray([1]*n+[0]*(len(caps)+1))
    upper=np.asarray([float("inf")]*n+caps+[budget])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore",message="Unrecognized options detected.*threads",category=RuntimeWarning)
        sol=milp(c=np.asarray(coefficients,dtype=float),integrality=np.ones(len(options)),
                 bounds=Bounds(0,1),constraints=LinearConstraint(matrix,lower,upper),
                 options={"mip_rel_gap":0.0,"time_limit":20.0,"threads":1})
    if sol.status==2:
        return None
    if sol.status!=0 or sol.x is None:
        raise RuntimeError("integer optimizer did not prove a solution before its resource limit")
    result=[i for i,v in enumerate(sol.x) if v>0.5]
    if abs(sum(coefficients[i] for i in result)-sol.fun)>0.1:
        raise RuntimeError("integer solution disagrees with certified objective")
    return result


def solve(case):
    rid, missing, ids, caps, options = ranges(case)
    if not missing:
        return {"status":"complete","requests":[]}
    try:
        plan=exact_search(options,caps,case["budget_bytes"],len(missing))
    except SearchLimit:
        plan=exact_milp(options,caps,case["budget_bytes"],len(missing))
    if plan is None:
        return {"status":"infeasible","unserved":[{"receiver":rid,"target":key} for key in missing]}
    usage, restored, requests = [0]*len(caps), 0, []
    for i in plan:
        mask, cost, src, start, length = options[i]
        restored |= mask
        usage[src] += cost
        requests.append({"offer":ids[src],"offset":start,"length":length,"recipients":[rid]})
    require(restored==(1<<len(missing))-1 and sum(usage)<=case["budget_bytes"] and
            all(a<=b for a,b in zip(usage,caps,strict=True)),"selected plan failed exact integer replay")
    requests.sort(key=lambda row:(row["offer"],row["offset"],row["length"]))
    return {"status":"complete","requests":requests}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    result=solve(json.loads(args.case.read_bytes()))
    args.output.write_text(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n")
