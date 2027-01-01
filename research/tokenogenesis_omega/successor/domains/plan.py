"""Three-plane continuity planner. No network, spending, identity enrollment or operation."""
from math import comb
from itertools import combinations,product
from functools import lru_cache
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json

def margin(n,q):
    return min(n-q,2*q-n-1)

def controllers(n,q,f):
    # Minimum possible mass of the f largest groups occurs in the balanced partition.
    for groups in range(1,n+1):
        a,b=divmod(n,groups)
        if min(groups,f)*a+min(f,b)<=margin(n,q):
            return groups
    return None

def loss(loads,q,p):
    terms=[Q(1)]
    for k in loads:
        out=[Q(0)]*(len(terms)+k)
        for i,v in enumerate(terms):
            out[i]+=v*(1-p)
            out[i+k]+=v*p
        terms=out
    return sum(terms[sum(loads)-q+1:])

def planes():
    p=Q(1,10)
    # 4/3, 3/2, 2/1. Each role has unit site load. Share the first 3 and 2 sites.
    v,w,a=[loss([1]*n,q,p) for n,q in ((4,3),(3,2),(2,1))]
    # With aligned sites, witness or archive loss also loses validation.
    return dict(disjoint_any=1-(1-v)*(1-w)*(1-a),disjoint_all=v*w*a,
                aligned_any=v,aligned_all=a,shared20=loss([4]*5,14,p),
                separate20=loss([1]*20,14,p))

@lru_cache(None)
def capacity(n,slack,p,h,e):
    # Return integer ratio for meeting threshold after one extra absence.
    if slack<=0:return 0,1
    d=p*h**e
    on=(p-1)*(h-1)**e
    off=d-on
    z=sum(comb(n,k)*off**k*on**(n-k) for k in range(slack))
    return z,d**n

def design(p,h,limit,rounds,overlap,common):
    if common:return dict(feasible=False,reason='common_event_union')
    answers=[];price=None
    for e in (1,10,100):
        draws=1000//e
        # Remove only choices whose own marginal risk already fails.
        def possible(tbl):
            for n,q,effective in tbl:
                a,b=capacity(n,n-effective,p,h,e)
                if (b-a)*draws*1000<=b:yield (n,q,a,b)
        def validators():
            for n in range(4,limit+1):
                q=2*n//3+1
                if margin(n,q)>=1:yield n,q,max(q,n-rounds+1)
        def witnesses():
            for n in range(3,9):
                for q in range(n//2+1,n+1):
                    if not overlap or margin(n,q)>=1:yield n,q,q
        v=list(possible(validators()))
        w=list(possible(witnesses()))
        a=list(possible((n,1,1) for n in range(2,7)))
        for (nv,qv,x,X),(nw,qw,y,Y),(na,_,z,Z) in product(v,w,a):
            staffed=nv+nw+na+3
            cost=1000*staffed+draws*(staffed+9)
            if price is not None and cost>price:continue
            D=X*Y*Z
            risk=(D-x*y*z)*draws
            if risk*1000>D:continue
            if cost!=price:answers=[];price=cost
            answers.append([e,nv,qv,nw,qw,na,staffed,cost,risk/D])
    if answers:return dict(feasible=True,winners=sorted(answers))
    return dict(feasible=False,reason='no_plan_within_bound')

def run():
    levels=[(1000,10000),(100,1000),(10,1000)]
    trials=[]
    for (p,h),limit,rounds,overlap,common in product(levels,(13,49),(4,49),(False,True),(False,True)):
        trials.append(dict(p_inverse=p,h_inverse=h,cap=limit,rounds=rounds,overlap=overlap,shared=common,
                           result=design(p,h,limit,rounds,overlap,common)))
    occupancy=[]
    for n in (4,13,20,32,49):
        q=2*n//3+1
        for f in sorted({1,2,3,margin(n,q),margin(n,q)+1}):
            occupancy.append([n,q,margin(n,q),f,controllers(n,q,f)])
    return dict(scope='conditional arithmetic only',spec=sha256(Path(__file__).with_name('plan.md').read_bytes()).hexdigest(),
        occupancy_columns='n q tolerated_seats f minimum_controllers'.split(),occupancy=occupancy,
        dependency={k:str(v) for k,v in planes().items()},winners_columns='epoch nv qv nw qw copies staffed envelope horizon_union'.split(),
        trials=trials)
if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
