"""Financial, strategic and administrative stress tests on explicit finite action sets."""
import csv, itertools as it, json, sys
from pathlib import Path
from collections import defaultdict

ROOT=Path(__file__).resolve().parent
DATA=ROOT.parent/'research/data'

def minimum(groups,k):
    """Minimum side-payment cost of simultaneously withholding at least k votes."""
    infinity=10**24
    row=[0]+[infinity]*k
    for load,cents in groups:
        before=row[:]
        for i,p in enumerate(before):
            t=min(k,i+load)
            row[t]=min(row[t],p+cents)
    return row[-1]

def committees():
    # A seat earns 2600. Private operating costs are partly fixed, partly avoidable.
    for n,controls,detection,continuation in it.product((4,49,115,232),('distinct','common','shared_failure'),(100,80,40),(0,50)):
        q=2*n//3+1
        k=n-q+1
        # Five correlated controllers split the threshold. In the last case no independent
        # reviewer sees omissions in these five groups. Controls do not mint new fees.
        clustered=[k//5+int(i<k%5) for i in range(min(k,5))] if controls!='distinct' else []
        loads=clustered+[1]*(n-sum(clustered))
        groups=[]
        for j,h in enumerate(loads):
            effort=(500,850,1200,1500)[j%4]
            det=0 if j<len(clustered) and controls=='shared_failure' else detection
            # Expected loss, in 1/10000 unit. Detection can deny prospective pay only.
            loss=det*(260000+continuation*(1900-effort))-effort*10000
            groups.append((h,h*max(0,loss)))
        total=minimum(groups,k)
        if n<=4:
            assert total==min(sum(v for h,v in g) for m in range(len(groups)+1)
                         for g in it.combinations(groups,m) if sum(h for h,v in g)>=k)
        if controls=='distinct':assert total==sum(sorted(v for _,v in groups)[:k])
        assert sum(loads)==n
        yield dict(n=n,q=q,control=controls,detect_pct=detection,rent_pct=continuation,
                   minimum_controllers=next(i for i in range(1,len(loads)+1) if sum(sorted(loads, reverse=True)[:i])>=k),
                   blocking_seats=k,cost_USD=total//10000,inducement_USD=50000,
                   sponsor_net_USD=max(0,50000-total//10000),zero_cost_seats=sum(h for h,v in groups if v==0))

def deviation(design,env):
    # One provider, a designated primary reviewer and a pre-funded final audit.
    # Omission of effort can save c or v. A joint deviation can earn external b.
    p,r,x=design
    c,v,d,b=env
    # One tick equals 1/400 of a unit. A lone supplier faces an honest reviewer.
    n=400*c-4*d*p
    a=400*v-d*x*r
    pair=400*(c+v+b)-d*x*(p+r)
    return max(n,a,pair)
def review():
    # Fixed quote 3 for escrow and rights. Full random-recheck insurance cost 8.
    # Demand from an outside buyer ends at 42, one less than the competitor's quote.
    designs=[(p,r,x) for p,r,x in it.product(range(11,27),range(4,13),range(5)) if p+r+2*x+3<=42]
    quoted=lambda z:z[0]+z[1]+2*z[2]+3
    train=list(it.product((6,10),(1,3),(80,100),(0,4)))
    hold=list(it.product((5,9,11),(1,2,4),(40,60,90),(0,3,8)))
    feasible=[z for z in designs if max(deviation(z,e) for e in train)<0]
    chosen=min(feasible,key=lambda z:(quoted(z),max(deviation(z,e) for e in train),z))
    alternatives=[z for z in designs if z[2]==0]
    score=lambda z,es:dict(strict=sum(deviation(z,e)<0 for e in es),weak=sum(deviation(z,e)<=0 for e in es),
                            largest_gain_cents=max(0,max(deviation(z,e) for e in es))/4)
    for z in designs:
        assert min(z[0]-11,z[1]-4)>=0
    # Independently enumerate two strategic roles and verify aggregate formula.
    for e in train+hold:
        c,v,d,b=e
        p,r,x=chosen
        utility=[]
        for omitted,skipped in ((1,0),(0,1),(1,1)):
            detect=d*(x if skipped else 4)
            ticks=400*(omitted*c+skipped*v+(omitted and skipped)*b)-detect*(p*omitted+r*skipped)
            utility.append(ticks)
        assert max(utility)==deviation(chosen,e)
    return dict(designs=len(designs),strict_training=len(feasible),training_cases=len(train),holdout_cases=len(hold),
                choice=chosen,prepaid_quote=quoted(chosen),training=score(chosen,train),holdout=score(chosen,hold),
                best_strict_holdout_hindsight=max(score(z,hold)['strict'] for z in designs),
                holdout_with_any_strict_design=sum(any(deviation(z,e)<0 for z in designs) for e in hold),
                strict_training_without_recheck=sum(max(deviation(z,e) for e in train)<0 for z in alternatives))

def strategic_office():
    # Optional routine veto. No formal approval is omitted, no office is created.
    # At date 0 independent officeholders each decide whether to add a redundant visit.
    # Fee per visit. Time-cost of 1 each. Enterprise loses 4 plus the charge per visit.
    rows=[]
    for fee in (0,1,2):
        utility={(f,g):((fee-1)*f,(fee-1)*g,12-(4+fee)*(f+g)) for f,g in it.product((0,1),repeat=2)}
        eq=[k for k,(u,v,w) in utility.items() if u>=utility[1-k[0],k[1]][0] and v>=utility[k[0],1-k[1]][1]]
        rows.append(dict(visit_fee=fee,equilibria=eq,aggregate_payoffs=[sum(utility[k]) for k in eq]))
    return rows

def finance():
    # Independently reconcile every matched comparison and intervention against raw integer totals.
    def load(f):
        with (DATA/(f+'.csv')).open() as inp:return list(csv.DictReader(inp))
    config=json.loads((DATA/'tournament.json').read_bytes())
    rows=load('tournament')
    tests=load('interventions')
    ranking=load('ranking')
    base=load('summary')[0]
    for row in [rows[0],tests[0]]:
        for k in set(base)&set(row):assert row[k]==base[k],(k,row[k],base[k])
    for z in rows+tests:
        assert int(z['net'])==int(z['collections'])-int(z['opex'])-int(z['capex'])
        assert int(z['net'])==int(z['alphaNet'])+int(z['participants'])+int(z['ecosystem'])
        assert int(z['accepted'])+int(z['disputed'])==int(z['attempts'])
        assert int(z['cash'])==10**9+int(z['alphaNet'])
        assert int(z['buyersAfterRefund'])==6*10**15-int(z['collections'])
        assert 0<=float(z['exposure'])<=1e-5
    assert len(tests)==len(config['interventions'])+1
    names={z['design']:z for z in tests[1:]}
    assert set(names)==set(config['interventions'])
    for z in tests:
        assert int(z['deltaNetUSD'])==int(z['net'])-int(base['net'])
        assert int(z['deltaAccepted'])==int(z['accepted'])-int(base['accepted'])
    for policy in ('noScience','noBuild','noCashBid','noRepair','depleted','shockCommon','securityUnfunded'):
        assert int(names[policy]['deltaNetUSD'])<0
    assert names['noOrbit']['peakW']=='0' and int(base['peakW'])>0
    n=0
    report={}
    for phase,key in [('training','training'),('holdout','held')]:
        designs=config['designs']
        scores=defaultdict(list)
        for world in config[key]:
            sample={r['design']:r for r in rows if r['world']==world and r['subset']==phase}
            assert set(sample)==set(designs)
            best=max(int(r['net']) for r in sample.values())
            values={k:(int(r['net']),int(r['accepted']),int(r['goodMonths']),-int(r['securityUSD'])) for k,r in sample.items()}
            for design,m in values.items():
                worse=any(p!=m and all(x>=y for x,y in zip(p,m)) for p in values.values())
                row=sample[design]
                assert int(row['pareto'])==1-int(worse) and int(row['regretUSD'])==best-m[0]
                scores[design].append((best-m[0],int(not worse)))
                n+=1
        results={r['design']:r for r in ranking if r['subset']==phase}
        assert set(results)==set(designs)
        for design,row in results.items():
            x=scores[design]
            assert int(row['worstRegretUSD'])==max(p for p,_ in x)
            assert int(row['wins'])==sum(p==0 for p,_ in x) and int(row['frontier'])==sum(y for _,y in x)
        level=min(int(z['worstRegretUSD']) for z in results.values())
        report[phase]=dict(minimax=[k for k,z in results.items() if int(z['worstRegretUSD'])==level],regret_USD=level)
    assert n==len(rows)==48
    return dict(cells=n,changes=len(tests)-1,**report)

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    results=dict(operators=list(committees()),service=review(),offices=strategic_office())
    if '--sub' in sys.argv:
        print(results['service']);sys.exit(0)
    results['tournament']=finance()
    data=json.dumps(results,indent=2,sort_keys=True)+'\n'
    if '--write' in sys.argv:(ROOT/'policy-results.json').write_text(data)
    else:assert (ROOT/'policy-results.json').read_text()==data
    print('PASS',results['service'],results['tournament'])
