"""Exact, read-only audit of every published scenario committee decision and duty expense.
Run from any directory with Python 3.11+. Uses no JS and no simulation source.
"""
import csv, json, math
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent/'data'
DEN = 10**10
DRAWS = 1200

@lru_cache(maxsize=None)
def committee(N,stress,mode):
    assert N>=4 and mode in ('adaptive','fixed49','all')
    shock=(0,1,10000)[stress]
    K=max(1,N//10)+N//50+(N//20 if stress else 0)
    if DRAWS*shock>10000: return (0,0,False,1)
    # Count subsets in integers. At native q the blocking threshold is ceil(n/3).
    # For n+1,n+2 after n=3a+1 the threshold stays fixed, the set only grows.
    # Thus no least-cost point is lost by checking just 4,7,10,... .
    grid=range(4,N+1,3) if mode=='adaptive' else [N if mode=='all' else min(N,49)]
    for n in grid:
        q=2*n//3+1
        a=n-q+1
        assert 2*q-n>=a
        if a>K: return (n,q,True,DRAWS*shock/DEN)
        b=n-a
        if mode!='adaptive' or n==4:
            exact=math.comb(K,a)*math.comb(N-K,b)
            total=math.comb(N,n)
        else:
            # Update the count at the exposure boundary and all n-subsets.
            exact=exact*(K-a+1)*(N-K-b+1)*(N-K-b+2)//(a*b*(b-1))
            total=total*(N-n+1)*(N-n+2)*(N-n+3)//(n*(n-1)*(n-2))
        budget=(10000-shock*DRAWS)*total
        if mode=='adaptive' and DRAWS*DEN*exact>budget: continue
        count=term=exact
        for j in range(a,min(n,K)):
            term=term*(K-j)*(n-j)//((j+1)*(N-K-n+j+1))
            count+=term
        ok=DRAWS*DEN*count<=budget
        if ok or mode!='adaptive':
            return (n,q,ok,min(1,DRAWS*(DEN*count+shock*total)/(DEN*total)))
    raise AssertionError('no candidate')

def trace(case,params):
    paid=stored=active=0
    expected_owners=4
    failed=[]
    risks=[]
    with (DATA/(case+'.csv')).open(encoding='utf8',newline='') as stream:
        for t,row in enumerate(csv.DictReader(stream)):
            value=lambda k:int(row[k])
            assert t==value('t') and value('owners')==expected_owners
            N=expected_owners
            crisis=params['failure']
            temporary=40<=t<52
            stress=2 if temporary and crisis=='corruption' else params['stress']
            n,q,ok,prob=committee(N,stress,params['mode'])
            assert (n,q,ok)==(value('n'),value('q'),value('safe')),(case,t,N)
            assert math.isclose(prob,float(row['risk']),rel_tol=2e-12),(case,t,N)
            if not ok: failed.append(t)
            assert value('registered')>=value('eligible')>=N>=n
            due=(n*2600+3*1900+N*2+value('lanes')*14000+3*((stored+10**9-1)//10**9))
            due=(due*params['securityCost']+99)//100
            assert value('securityNeed')==due
            lost=(params['crisis'] and t==480) or (t>=480 and crisis=='loss')
            operating=(ok and value('opening')>=due and not lost
                       and not (temporary and crisis in ('power','security')))
            assert operating==value('verified') and value('securityUSD')==due*operating
            assert value('signers')==(q if value('blocks') else 0)
            if operating:
                active+=1
                paid+=min(200_000_000_000-paid,n+3)
                risks.append(prob/DRAWS)
            else:
                assert value('award')==value('blocks')==value('instructions')==0
            assert value('dutyAtoms')==paid*10**6
            assert value('securityAtoms')+value('dutyAtoms')==200_000_000*10**9
            stored+=value('stored')
            assert stored==value('stores')
            delta=max(4,value('onchain')//12)-N
            expected_owners+=delta//4 if delta>=0 else -((-delta)//20)
    assert t==1199 and math.fsum(risks)<=1e-6
    return dict(case=case,months=t+1,active=active,excluded_by_risk=len(failed),
                active_exposure_bound=format(math.fsum(risks),'.11g'),paid_atoms=paid*10**6)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('assertions required')
    inputs=json.loads((DATA/'inputs.json').read_bytes())
    results=[trace(k,inputs['base']|p) for k,p in inputs['cases'].items()]
    print('PASS',sum(r['months'] for r in results),'monthly decisions,',
          committee.cache_info().currsize,'distinct sizing inputs')
    for r in results: print(*r.values())
