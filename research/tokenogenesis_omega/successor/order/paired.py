"""Additional, hypothetical pricing of paired appointments. No native changes."""
from collections import Counter
from itertools import product,combinations
from pathlib import Path
import sys,json
from economy import matrix,paired,I

def price(a,b,i):
    other=[j for j in I if j!=i]
    def optimum(k):
        return max(sum(a[j] if j in selected else b[j] for j in other) for selected in combinations(other,k))
    return optimum(3)-optimum(2)

def evaluate(key):
    stats=Counter()
    for j in range(64):
        m=matrix(key,j)
        picks=paired(m)
        for t in (0,2,4):
            a,b=m[t:t+2]
            x=[u-v for u,v in zip(a,b)]
            score=[(v,-i) for i,v in enumerate(x)]
            rank=sorted(score,reverse=True)
            base=[]
            for i in I:
                early=i in picks[t]
                c=price(a,b,i)
                assert c==rank[3 if early else 2][0]
                due=max(0,c if early else -c)
                util=(a[i] if early else b[i])-due
                assert util>=0
                base.append(util)
                alt=a[i] if i%2==0 else b[i]
                stats[['equal','better','worse'][0 if util==alt else 1 if util>alt else 2]]+=1
                stats['native_increment']=0
                stats['modeled_charges']+=due
                stats['max_charge']=max(stats['max_charge'],due)
                stats['welfare']+=due+util
                stats['customer_after_priority_charge']+=util
            for k in (1,2):
                for team in combinations(I,k):
                    free=sum(base[i] for i in team)
                    best=0
                    for bids in product(range(-15,16),repeat=k):
                        z=score.copy()
                        for i,r in zip(team,bids):z[i]=(r,-i)
                        s=sorted(z,reverse=True)
                        gain=-free
                        for i in team:
                            gain+=a[i]-max(0,s[3][0]) if z[i]>=s[2] else b[i]-max(0,-s[2][0])
                        best=max(best,gain)
                    stats[f'groups_{k}']+=1
                    stats[f'actions_{k}']+=31**k
                    stats[f'positive_{k}']+=int(best>0)
                    stats[f'largest_gain_{k}']=max(stats[f'largest_gain_{k}'],best)
    assert stats['positive_1']==0
    return dict(stats)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    z=json.loads(Path(sys.argv[1]).read_bytes())
    print(json.dumps(evaluate(z['chain']),indent=2,sort_keys=True))
