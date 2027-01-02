"""Equivalence against finite original enumeration, plus actual sustained bound."""
from types import SimpleNamespace
from random import Random
from time import monotonic
from qualification.distributed_peer import Peer
from cryptogenesis.codec import MAX_INT
rng=Random(318)
validators=("A","B","C","D")
props=("p-B","p-A","p-C")
p=Peer.__new__(Peer);p.rules=SimpleNamespace(proposals=props,state={"validators":dict.fromkeys(validators)})
cases=0
for limit in range(1,25):
    p.round_limit=limit
    for trial in range(40):
        p.inbox={}
        for _ in range(rng.randrange(0,200)):
            phase=rng.choice(("prevote","precommit","timeout","application"))
            number=rng.randrange(-2,limit+4)
            c=rng.choice(props+("unknown",))
            v=rng.choice(validators+("unknown",))
            p.inbox[(phase,number,c,v)]={}
        # Actual former consensus only retains positions where proof() can
        # give a quorum. No proof may arise from an unrecognized role.
        def proved(r,c):
            return sum(("precommit",r,c,v) in p.inbox for v in validators)>=3
        baseline=[(r,c) for r in range(limit+1) for c in props if proved(r,c)]
        newer=[(r,c) for r,c in p._decision_positions() if proved(r,c)]
        assert baseline==newer,(limit,trial,baseline,newer)
        cases+=1
p.round_limit=MAX_INT-1
p.inbox={("precommit",MAX_INT-2,"p-C","A"):{},
         ("precommit",0,"p-B","A"):{},("precommit",0,"p-A","D"):{},
         ("precommit",MAX_INT,"p-A","A"):{},("precommit",-1,"p-A","B"):{},
         ("prevote",1,"p-A","B"):{},("precommit",2,"unknown","B"):{},
         ("precommit",2,"p-C","unknown"):{}}
t=monotonic();assert list(p._decision_positions())==[(0,"p-B"),(0,"p-A"),(MAX_INT-2,"p-C")]
assert monotonic()-t<1
print({"finite_equivalence_cases":cases,"sustained_bound_observed":MAX_INT-1,"bad_kind_role_candidate_and_round_excluded":True})
