"""Static procurement games. All prices are synthetic, no external calls or settlements.
Independent exhaustive buyer payoff calculations against TOKENOGENESIS #449.
"""
from itertools import combinations, product
from pathlib import Path
from collections import Counter
from random import Random
import csv,json,sys
from fractions import Fraction as F

ROOT=Path(__file__).resolve().parent
POLICIES=('pivot','fifo','small_first','reserved','public_plan','minimax')
def games():
    # #449, followed by held-out matched environments. No policy fitted on held-out bids.
    for batch in range(48):
        ix=range(6 if batch%8<6 else 2)
        yield 'PR449',batch,tuple(1+(7*i+3*batch)%5 for i in ix),tuple(1+(19*batch+7*i)%15 for i in ix)
    for mode in ('independent','large_premium','small_premium','common_shock','low_value'):
        rng=Random(30270101)
        for batch in range(48):
            U=tuple(rng.randint(1,5) for _ in range(6))
            gross=tuple(rng.randint(1,15) for _ in U)
            shock=rng.randint(0,15)
            vals={'independent':gross,'large_premium':tuple(3*u-2+v%3 for u,v in zip(U,gross)),
                  'small_premium':tuple(16-3*u+v%3 for u,v in zip(U,gross)),
                  'common_shock':tuple(max(0,min(15,shock+v%3-1)) for v in gross),
                  'low_value':tuple(v%6 for v in gross)}[mode]
            yield mode,batch,U,vals

def offers(U):
    # Deterministic tie resolution by fewer reservations, then earlier positions.
    return [s for n in range(len(U)+1) for s in combinations(range(len(U)),n) if sum(U[i] for i in s)<=8]

def plan(U,opts):
    def score(s,k):
        # Public prior #1: uniform 1..15; #2: values 3u; #3: values 16-3u.
        return sum(((15-U[i])*(16-U[i])//2,30*U[i],15*max(0,16-4*U[i]))[k] for i in s)
    scores={s:tuple(score(s,k) for k in range(3)) for s in opts}
    tops=[max(x[k] for x in scores.values()) for k in range(3)]
    def criterion(s):
        losses=[F(m-v,max(1,m)) for m,v in zip(tops,scores[s])]
        return max(losses),sum(losses)
    return {'public_plan':max(opts,key=lambda s:scores[s][0]),'minimax':min(opts,key=criterion)}

def calc(U,V):
    opts=offers(U)
    W=[sum(V[i]-U[i] for i in row) for row in opts]
    optimum=max(W)
    winners=opts[W.index(optimum)]
    utilities=[optimum-max(w for s,w in zip(opts,W) if i not in s) for i in range(len(U))]
    prices={i:V[i]-utilities[i] for i in winners}
    assert all(U[i]<=prices[i]<=V[i] for i in winners)
    reservations=plan(U,opts)
    def fifo(order,requests):
        result=[]
        places=8
        for i in order:
            if requests[i] and U[i]<=places:
                result.append(i)
                places-=U[i]
        return result
    ids=range(len(U))
    orders={'fifo':list(ids),'small_first':sorted(ids,key=U.__getitem__)}
    reservations['reserved']=fifo(ids,[True]*len(U))
    def take(rule,r):
        return (fifo(orders[rule],r) if rule in orders else [i for i in reservations[rule] if r[i]])
    def benefits(selected):
        return tuple((v-u if i in selected else 0) for i,(u,v) in enumerate(zip(U,V)))
    asks=tuple(v>=u for v,u in zip(V,U))
    utility={'pivot':utilities}
    request_outcome={r:tuple(take(r,asks)) for r in POLICIES[1:]}
    for rule,selected in request_outcome.items():
        utility[rule]=benefits(selected)
    wins=dict(request_outcome,pivot=winners)
    results={rule:Counter(orders=len(s),units=sum(U[i] for i in s),buyer=sum(utility[rule]),
              welfare=sum(V[i]-U[i] for i in s),large_orders=sum(U[i]>=4 for i in s),
              idle=int(not s)) for rule,s in wins.items()}
    for rule,x in results.items():
        assert x['welfare']<=optimum and x['units']<=8
        x['seller']=x['welfare']-x['buyer']
        assert x['seller']>=0
    for count in (1,2):
        for team in combinations(ids,count):
            # For pivot, a buyer earns optimum minus optimum absent that buyer,
            # then adjust for a false bid. Enumerate each winner set independently.
            cohort = [None]*4
            for s,w in zip(opts,W):
                flag=sum(1<<j for j,i in enumerate(team) if i in s)
                net=w-sum(V[i] for i in team if i in s)
                if cohort[flag] is None or net>cohort[flag][0]:
                    cohort[flag]=(net,-opts.index(s))
            a=cohort[0][0]
            b=cohort[1][0]
            first=team[0]
            if count==1:
                # Actual surplus if served at the critical price or declined.
                changes=[(V[first]+b-a if x+b>a or (x+b==a and cohort[1][1]>cohort[0][1]) else 0) for x in range(16)]
            else:
                second=team[1]
                c=cohort[2][0]
                d=cohort[3][0] if cohort[3] else -1000
                rank=[v[1] if v else -10000 for v in cohort]
                changes=[]
                for x,y in product(range(16),repeat=2):
                    scores=[a,b+x,c+y,d+x+y]
                    best=max(scores)
                    mask=scores.index(best) if scores.count(best)==1 else max(range(4),key=lambda j:(scores[j],rank[j]))
                    total=(best-max(a,c+y)+V[first]-x if mask&1 else 0)+(best-max(a,b+x)+V[second]-y if mask&2 else 0)
                    changes.append(total)
            baseline=sum(utilities[i] for i in team)
            assert changes[V[first] if count==1 else 16*V[first]+V[second]]==baseline
            gain=max(changes)-baseline
            for rule,x in results.items():
                if rule in orders:
                    # Posted offers have only two distinct actions.
                    m=[]
                    for choices in product((True,False),repeat=count):
                        r=list(asks)
                        for j,i in enumerate(team):r[i]=choices[j]
                        u=benefits(take(rule,r))
                        m.append(sum(u[i]-utility[rule][i] for i in team))
                    g=max(m)
                elif rule=='pivot':g=gain
                else:
                    # Verify the separability proof on every considered team.
                    g=max(sum((V[i]-U[i] if flag and i in reservations[rule] else 0)-utility[rule][i]
                           for i,flag in zip(team,choice)) for choice in product((True,False),repeat=count))
                    assert not g
                assert g>=0 and (count>1 or g==0)
                x['teams'+str(count)]+=1
                x['gains'+str(count)]+=int(g>0)
                x['max'+str(count)]=max(g,x['max'+str(count)])
                x['tested'+str(count)]+=16**count if rule=='pivot' else 2**count
    return results,winners,prices

def buyer_games():
    original=json.loads((ROOT/'tokenogenesis/batch.json').read_bytes())
    table={}
    for name,t,u,v in games():
        scores,w,p=calc(u,v)
        if name=='PR449':
            row=original['batches'][t]
            assert row['jobs']==[list(z) for z in zip(u,v)]
            assert row['winners']==list(w) and row['payments']=={str(k):v for k,v in p.items()}
        for key,vv in scores.items():
            a=table.setdefault((name,key),Counter())
            for k,x in vv.items():a[k]=max(a[k],x) if k.startswith('max') else a[k]+x
    ref=table['PR449','pivot']
    assert (ref['welfare'],ref['teams2'],ref['gains2'],ref['max2'],ref['tested1'],ref['tested2'])==(1001,552,68,11,3840,141312)
    assert table['PR449','fifo']['welfare']==870
    for (name,rule),row in table.items():
        row['loss']=table[name,'pivot']['welfare']-row['welfare']
        row['pareto']=int(not any(v['welfare']>=row['welfare'] and v['gains2']<=row['gains2'] and v['large_orders']>=row['large_orders'] and (
             v['welfare']>row['welfare'] or v['gains2']<row['gains2'] or v['large_orders']>row['large_orders'])
             for (n,k),v in table.items() if n==name))
    return [dict(environment=n,rule=k,**v) for (n,k),v in table.items()]

def emit(name,rows):
    import io
    s=io.StringIO()
    w=csv.DictWriter(s,fieldnames=rows[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    b=s.getvalue().encode()
    if '--write' in sys.argv:(ROOT/name).write_bytes(b)
    else:assert (ROOT/name).read_bytes()==b,name

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    rows=buyer_games()
    emit('buyers.csv',rows)
    print('PASS',len(rows),'environment × rule comparisons. Pivot first and second order tests',sum(r['tested1']+r['tested2'] for r in rows if r['rule']=='pivot'))
