"""Exact combinatorial feasibility bounds, assuming correct PVSS and common certified dealer set.
Not a cryptographic implementation or a network-liveness proof.
"""
from itertools import combinations
import json
def sets(n,k): return [frozenset(x) for x in combinations(range(n),k)]
def check(n,f,o,t,q):
    # Worst-case Byzantine holders F and disjoint unavailable honest holders O.
    # Dealer set is frozen BEFORE openings by existing predecessor consensus.
    # This does not evaluate adaptive corruption or whether the network reaches agreement.
    privacy=t>f
    available=t<=n-f-o
    dealer_honest=q>f
    dealer_available=q<=n-f-o
    return privacy and available and dealer_honest and dealer_available
def exhaustive(n,f,o,t,q):
    ids=set(range(n))
    for A in sets(n,f):
        for O in map(frozenset,combinations(ids-A,o)):
            H=ids-A-O
            if len(A)>=t or len(H)<t or len(H)<q:return False
            for Q in sets(n,q):
                if Q<=A:return False
    return True
def main():
    tests=0;counter=0;minima=[]
    for n in range(1,11):
        for f in range(n+1):
            for o in range(n-f+1):
                for t in range(1,n+1):
                    for q in range(1,n+1):
                        exact=exhaustive(n,f,o,t,q)
                        expected=check(n,f,o,t,q)
                        assert exact==expected,(n,f,o,t,q)
                        tests+=1
                        counter+=not exact
    for f in range(0,21):
        for o in range(0,11):
            n=2*f+o+1
            t=q=f+1
            assert check(n,f,o,t,q)
            if n>1:
                assert not any(check(n-1,f,o,i,j) for i in range(1,n) for j in range(1,n))
            minima.append(dict(byzantine=f,additional_offline=o,minimum_holders=n,threshold=t,minimum_dealers=q))
    summary={
      "scope":"conditional combinatorial bounds only; ideal confidential verifiable shares, common pre-open certified dealer set, static adversary, independent holders; no cryptographic or liveness proof",
      "exhaustive_models":tests,"infeasible_models":counter,
      "checked_minimal_sizes":len(minima),"minimum_holders_formula":"2*f+o+1",
      "examples":[v for v in minima if (v['byzantine'],v['additional_offline']) in [(0,0),(1,0),(1,1),(2,0),(2,1),(3,2)]],
      "all_minimum_settings":minima}
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
