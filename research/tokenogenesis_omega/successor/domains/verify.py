"""Verify controller requirements, role dependence, and the minimum cost certificates. No producer imports."""
from pathlib import Path
from itertools import combinations,product
from fractions import Fraction as F
from functools import lru_cache
from hashlib import sha256
import json

def partition(n,upper):
    if not n:
        yield ()
        return
    for x in range(min(n,upper),0,-1):
        for rem in partition(n-x,x):
            yield (x,)+rem

def minimum(n,q,f):
    cap=min(n-q,2*q-n-1)
    if f>cap:return None
    # If the f largest groups fit the cap, every remaining group has size at most floor(cap/f).
    step=cap//f
    return f+(n-cap+step-1)//step

def verify_control(study):
    for n,q,k,f,d in study['occupancy']:
        assert q==2*n//3+1 and k==(n-1)//3 and minimum(n,q,f)==d
    checks=0
    for n in range(4,21):
        allparts=list(partition(n,n))
        for q in range(n//2+1,n+1):
            for f in range(1,n//3+2):
                least=min((len(p) for p in allparts if 2*q>n+sum(p[:f]) and n-sum(p[:f])>=q),default=None)
                assert minimum(n,q,f)==least
                checks+=1
    return checks

def verify_dependence(study):
    for kind,sets in [('aligned',[(0,1,2,3),(0,1,2),(0,1)]),('disjoint',[(0,1,2,3),(4,5,6),(7,8)])]:
        n=1+max(max(s) for s in sets)
        partial=total=0
        for down in product((0,1),repeat=n):
            missed=[sum(down[k] for k in group)>=2 for group in sets]
            weight=9**(n-sum(down))
            partial+=weight*any(missed)
            total+=weight*all(missed)
        assert F(partial,10**n)==F(study['dependency'][kind+'_any'])
        assert F(total,10**n)==F(study['dependency'][kind+'_all'])
    for n,label in [(5,'shared20'),(20,'separate20')]:
        m=[1]
        for _ in range(n):m=[9*a+b for a,b in zip(m+[0],[0]+m)]
        assert F(sum(m[6*n//20+1:]),10**n)==F(study['dependency'][label])

@lru_cache(None)
def distribution(p,h,e):
    # Different recurrence, adding one new seat at a time.
    denom=p
    alive=p-1
    for _ in range(e):
        alive*=h-1
        denom*=h
    vector=[1]
    layers={}
    unit=1
    for n in range(1,50):
        vector=[alive*a+(denom-alive)*b for a,b in zip(vector+[0],[0]+vector)]
        unit*=denom
        assert sum(vector)==unit
        prefix=0
        for z,c in enumerate(vector):
            prefix+=c
            # z random outages plus one further refusal must fit.
            if prefix*1000000>=(1000000-e)*unit:
                layers[n,z+1]=prefix,unit
    return layers

def allplans(p,h,cap,R,strong):
    out=[]
    examined=0
    for e in (100,10,1):
        layer=distribution(p,h,e)
        for n,w,a in product(range(4,cap+1),range(3,9),range(2,7)):
            q=(2*n+3)//3
            if n-q<1 or 2*q<=n+1:continue
            for qw in range(w//2+1,w+1):
                if strong and (2*qw<=w+1 or w-qw<1):continue
                examined+=1
                try:
                    A,X=layer[n,min(n-q,R-1)]
                    B,Y=layer[w,w-qw]
                    C,Z=layer[a,a-1]
                except KeyError:continue
                # Expand the disjoint events of first failed role.
                num=(X-A)*Y*Z+A*(Y-B)*Z+A*B*(Z-C)
                den=X*Y*Z
                if num*1000000<=den*e:
                    budget=(1000//e)*((n+w+a+3)*(e+1)+9)
                    out.append([e,n,q,w,qw,a,n+w+a+3,budget,(1000//e)*num/den])
    best=min((r[-2] for r in out),default=None)
    return sorted(r for r in out if r[-2]==best),examined

def verify():
    here=Path(__file__).resolve().parent
    j=json.loads((here/'results.json').read_bytes())
    assert j['spec']==sha256((here/'plan.md').read_bytes()).hexdigest()=='e30ccd032b3ac2502c3dedd373a974a8e18081cdd557efd98a1f8edcef83fb27'
    checks=verify_control(j)
    verify_dependence(j)
    expected=set(product([(10,1000),(100,1000),(1000,10000)],(13,49),(4,49),(False,True),(False,True)))
    evaluated=success=0
    for row in j['trials']:
        p,h,c,r,f,s=(row[k] for k in ('p_inverse','h_inverse','cap','rounds','overlap','shared'))
        expected.remove(((p,h),c,r,f,s))
        if s:
            assert 1000*F(1,100000)>F(1,1000)
            assert row['result']==dict(feasible=False,reason='common_event_union')
            continue
        plans,k=allplans(p,h,c,r,f)
        evaluated+=k
        assert row['result'].get('winners',[])==plans and row['result']['feasible']==bool(plans)
        success+=bool(plans)
    assert not expected
    return dict(status='PASS',scope='bounded economic comparisons only',partitions_checked=checks,
                scenarios=len(j['trials']),candidate_rows=evaluated,feasible_cells=success)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(verify(),indent=2))
