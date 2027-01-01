"""A short, independently checkable lower bound for each primary quote.

Run after check_slates.py on the same stream. A certificate proves only the
minimum gross for this group, conditional on a feasible quoted vector and the
precise cost, audit and premium model. It cannot certify an incomplete menu.
"""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
import sys


def bounds(row, offer):
    if row["X"] != 153:
        raise ValueError("primary premium required")
    m = row["m"]
    pp = [m["providers"][i] for i in offer["ids"]]
    b, P, audit = m["bribe"], m["power"], m["audit"]
    D, rem = divmod(P * audit, 100)
    if rem or D <= 0:
        raise ValueError("nonintegral slope")
    # A homogeneous subset of deviators provides a necessary inequality.
    constants = {
        "fabricate": [100*(p["cost"]+p["outside"]) + 6*P for p in pp],
        "censor": [20*p["cost"]+100*(p["outside"]+b) + 6*P for p in pp]
    }

    def required(indices):
        bonus = {"fabricate": (len(indices)>=2)*m["cartel"],
                 "censor": (len(indices)>=2)*b + (len(indices)>=3)*row["X"]}
        intercept = max(sum(c[i] for i in indices) + 100*bonus[k] for k,c in constants.items())
        return (intercept + 100 + D - 1)//D

    slots = range(4)
    L = [max(offer["floors"][i],required([i])) for i in slots]
    T = [required([j for j in slots if j!=i]) for i in slots]
    original = max(sum(L),(sum(T)+2)//3,max(a+t for a,t in zip(L,T)))
    if original == offer["total"]:
        return None
    # The selected pair appears twice in the sum of these three constraints,
    # as does every seat outside that pair. Thus 2*S >= B_ij + T_i + T_j.
    for i,j in combinations(slots,2):
        B = required((i,j))
        bound = (B + T[i] + T[j] + 1)//2
        if bound == offer["total"] > original:
            return dict(seed=row["seed"],index=row["index"],t=m["t"],ids=offer["ids"],
                        old_lower=original, pair=[i,j], pair_floor=B,
                        triples_omitting_each=[T[i],T[j]], twice_gross_lower=B+T[i]+T[j],
                        improved_lower=bound, attained_by=offer["pay"])
    raise ValueError("bounds do not match this quote, use a full integer check")


def verify(path):
    digest = sha256()
    proofs = []
    counts = Counter()
    with open(path,"rb") as stream:
        for line in stream:
            digest.update(line)
            row = json.loads(line)
            counts["periods"] += 1
            for offer in row["slates"]:
                if sum(offer["pay"]) != offer["total"]:
                    raise ValueError("inconsistent gross")
                certificate = bounds(row,offer)
                counts["slates"] += 1
                if certificate:
                    proofs.append(certificate)
                else:
                    counts["original_tight"] += 1
    if counts["periods"] != 4608 or counts["slates"] != 15730:
        raise ValueError("incomplete primary stream")
    return dict(status="PASS",stream_sha256=digest.hexdigest(),counts=dict(counts),
                additional_certificates=proofs,scope="lower bounds only, pair with check_slates.py")


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1]),indent=2,sort_keys=True))
