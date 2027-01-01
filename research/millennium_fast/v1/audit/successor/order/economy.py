"""F02: fixed-roster timing utilities. Does not submit an order or affect a queue."""
from collections import Counter
from hashlib import sha256
from itertools import combinations,product
from pathlib import Path
import json,sys
I=tuple(range(6))
TEAMS=list(combinations(I,3))
def matrix(seed,j):
    if j<0:return [[(11*t+7*i+1)%16 for i in I] for t in I]
    out=[]
    for t in I:
        a=sha256(f'{seed}/{j}/{t}'.encode()).digest()[:6]
        out.append([[v%16,(12 if i<2 else 0)+v%4,(12 if i>=4 else 0)+v%4,15][j%4] for i,v in enumerate(a)])
    return out

def best(v):
    return sorted(I,key=lambda i:(-v[i],i))[:3]
def merit(v,s):
    return sum(v[i] for i in s)
def paired(values):
    answer=[]
    for t in (0,2,4):
        a,b=values[t:t+2]
        chosen=best([u-v for u,v in zip(a,b)])
        other=[i for i in I if i not in chosen]
        exact=max(merit(a,w)+merit(b,set(I)-set(w)) for w in TEAMS)
        assert exact==merit(a,chosen)+merit(b,other)
        answer.extend((chosen,other))
    return answer

def trade(v):
    """Compute exact gain over truthful bids. Check by separately enumerating who wins."""
    result=Counter()
    ranked=sorted(I,key=lambda i:(-v[i],i))
    winners=ranked[:3]
    fourth=v[ranked[3]]
    result.update(clearing_revenue=3*fourth,bid_revenue=merit(v,winners))
    for k in (1,2):
        for coalition in combinations(I,k):
            baseline=sum(v[i]-fourth for i in coalition if i in winners)
            u=d=0
            for offers in product(range(16),repeat=k):
                b=list(v)
                for i,o in zip(coalition,offers):b[i]=o
                order=sorted(I,key=lambda i:(-b[i],i))
                price=b[order[3]]
                accepted=set(order[:3])
                x=y=0
                for i in coalition:
                    if i in accepted:
                        x+=v[i]-price
                        y+=v[i]-b[i]
                u=max(u,x-baseline)
                d=max(d,y)
            # Alternate derivation. Choose which coalition members take early positions.
            # Remaining independent agents set the price of the next slot.
            maxu=maxd=0
            for h in range(1,k+1):
                for won in combinations(coalition,h):
                    # A nonwinning coalition member must still submit zero or more.
                    # The roster tie rule may force it to win at zero.
                    losing=set(coalition)-set(won)
                    schedule=sorted(((0 if i in losing else -v[i],i) for i in I if i not in won))
                    if any(i in losing for _,i in schedule[:3-h]):continue
                    negative,competitor=schedule[3-h]
                    price=-negative
                    if all(price+(i>competitor)<=15 for i in won):
                        excess=sum(v[i]-price for i in won)
                        maxu=max(maxu,excess)
                        maxd=max(maxd,excess-sum(i>competitor for i in won))
            assert (u,d)==(maxu-baseline,maxd), (v,coalition,u,d,maxu,maxd)
            if k==1:assert u==0
            for name,gain in [('fourth',u),('own',d)]:
                result[f'profit_{name}_{k}']+=int(gain>0)
                result[f'max_{name}_{k}']=max(gain,result[f'max_{name}_{k}'])
            result[f'groups_{k}']+=1
            result[f'reports_{k}']+=16**k
    return result

def evaluate(seed,j,native):
    values=matrix(seed,j)
    policies={'fifo':[I[:3]]*6,'rotate':[I[t%2::2] for t in I],
              'paired':paired(values),'informed':[best(v) for v in values]}
    if native:policies['native']=native
    scores={}
    top=sum(max(merit(v,s) for s in TEAMS) for v in values)
    for name,seq in policies.items():
        count=[sum(i in q for q in seq) for i in I]
        assert sum(count)==18
        earned=sum(merit(v,q) for v,q in zip(values,seq))
        # One-burst omission, no double spending. Measure value delayed and
        # counterfactual upper willingness to pay for a discretionary priority.
        early=max(max(v[i] for i in q) for v,q in zip(values,seq))
        late=max(max(v[i] for i in I if i not in q) for v,q in zip(values,seq))
        scores[name]=dict(welfare=earned,gap=top-earned,first=count,spread=max(count)-min(count),
                          small=sum(count[:2]),max_delay_loss=early,max_side_offer=late,
                          max_batch_loss=earned and max(merit(v,q) for v,q in zip(values,seq)))
        if name=='informed':assert earned==top
    assert scores['paired']['welfare']>=scores['rotate']['welfare']
    assert scores['paired']['spread']==scores['rotate']['spread']==0
    return scores
def run(origin,observed=None):
    native=[r['choices']['native'] for r in observed['rows']] if observed else None
    agg=Counter()
    results=[]
    for j in range(-1,64):
        scores=evaluate(origin,j,native)
        stats=Counter()
        for v in matrix(origin,j):
            for k,n in trade(v).items():
                if k.startswith('max'):stats[k]=max(n,stats[k])
                else:stats[k]+=n
        results.append(dict(j=j,scores=scores,game=dict(stats)))
        if j>=0:
            for k,n in stats.items():
                if k.startswith('max'):agg[k]=max(n,agg[k])
                else:agg[k]+=n
    totals={}
    for name in scores:
        u=[v['scores'][name] for v in results[1:]]
        totals[name]={k:sum(x[k] for x in u) for k in ('welfare','gap','small')}
        totals[name].update({k:max(x[k] for x in u) for k in ('spread','max_delay_loss','max_side_offer','max_batch_loss','gap') if k!='gap'})
        totals[name]['max_gap']=max(x['gap'] for x in u)
        totals[name]['regimes']=[sum(x['welfare'] for x in u[i::4]) for i in range(4)]
    return dict(chain=origin,observations=results,confirmation=totals,confirmation_game=dict(agg))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    meta=json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(run(meta['chain'],meta),separators=(',',':'),sort_keys=True))
