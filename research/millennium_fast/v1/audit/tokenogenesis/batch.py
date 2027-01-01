"""F02 isolated model, no network. Python 3.10+. Run python3 -B batch.py."""
from collections import Counter
from itertools import combinations, product
from pathlib import Path
import hashlib
import json

def choose(jobs, omit=None):
    # 0/1 dynamic programming. Objective, then fewest jobs, then earlier indices.
    dp=[(0,0,())]*9
    for i,(u,v) in enumerate(jobs):
        if i==omit:
            continue
        for k in range(8,u-1,-1):
            score,n,key=dp[k-u]
            dp[k]=max(dp[k],(score+v-u,n-1,key+(-i,)))
    return dp[-1][0],tuple(-i for i in dp[-1][2])

def metrics(jobs, winners, pay, ceiling):
    units=sum(jobs[i][0] for i in winners)
    cash=sum(pay.values())
    value=sum(jobs[i][1] for i in winners)
    assert units<=8 and value-units<=ceiling
    return Counter(blocks=1,orders=len(winners),units=units,surplus=value-units,
                   idle=int(not winners),fees=cash,underfunded=max(0,units-cash),
                   small=sum(jobs[i][0]==1 for i in winners),gap=ceiling-value+units,
                   customer=value-cash,seller=cash-units,deficit_batches=int(cash<units))

def challenge(jobs, options, members, base):
    # Independently enumerate feasible sets. Within each membership class, changing
    # only these reports adds the same number to every score. Keep first maximizer.
    best={}
    for rank,(team,score) in enumerate(options):
        mask=tuple(i in team for i in members)
        prior=best.get(mask)
        if prior is None or prior[0]<score:
            best[mask]=(score,-rank)
    classes=[(score-sum(jobs[i][1] for i in members if i in options[-r][0]),r,mask)
             for mask,(score,r) in best.items()]
    largest=0
    example=None
    for bids in product(range(16),repeat=len(members)):
        outcomes=[(s+sum(b for yes,b in zip(mask,bids) if yes),r,mask) for s,r,mask in classes]
        value,rank,selected=max(outcomes)
        gains=[]
        for index,i in enumerate(members):
            utility=0
            if selected[index]:
                absent=max(s for s,_,mask in outcomes if not mask[index])
                price=absent-value+bids[index]
                assert jobs[i][0]<=price<=bids[index]
                utility=jobs[i][1]-price
            gains.append(utility-base[i])
        if bids==tuple(jobs[i][1] for i in members):
            assert all(g==0 for g in gains)
        if sum(gains)>largest:
            largest=sum(gains)
            example=dict(members=members,reports=bids,utility_changes=gains,winners=options[-rank][0])
    return largest,example

def run():
    here=Path(__file__).resolve().parent
    adjacent=next((r for r in (here,here.parent/'lab',here.parent) if (r/'terms.py').exists()),None)
    controls=None
    if adjacent is not None:
        assert hashlib.sha256((adjacent/'terms.py').read_bytes()).hexdigest()=='6060a84e9432c02ab12ae0a3492ce33a9fe70bcae6f72566ee2ee0752b5bf18b'
        controls=json.loads((adjacent/'terms.json').read_text())['queue']
    stats={k:Counter() for k in ['flat','meter','adaptive','oracle','idle','vcg']}
    checks=Counter()
    rebated=Counter()
    rotated=Counter()
    batches=[]
    rate=2
    maximum=0
    witness=None
    for t in range(48):
        jobs=[(1+(7*i+3*t)%5,1+(19*t+7*i)%15) for i in range(6 if t%8<6 else 2)]
        ids=range(len(jobs))
        opts=[(w,sum(jobs[i][1]-jobs[i][0] for i in w))
              for n in range(len(jobs)+1) for w in combinations(ids,n)
              if sum(jobs[i][0] for i in w)<=8]
        winners,ceiling=max(opts,key=lambda z:z[1])
        assert choose(jobs)==(ceiling,winners)
        payments={i:choose(jobs,i)[0]-ceiling+jobs[i][1] for i in winners}
        assert all(jobs[i][0]<=p<=jobs[i][1] for i,p in payments.items())
        utility=[jobs[i][1]-payments[i] if i in winners else 0 for i in ids]
        row=dict(batch=t,jobs=jobs,winners=winners,payments=payments,customer=utility,
                 surplus=ceiling,adaptive_rate=rate,orders={})
        for mode,c in stats.items():
            left=8
            chosen={}
            for i,(u,v) in enumerate(jobs):
                fare=3 if mode=='flat' else u*rate if mode=='adaptive' else u
                if mode in ('oracle','vcg'):
                    if i in winners:
                        chosen[i]=payments[i] if mode=='vcg' else u
                elif mode!='idle' and left>=u and v>=fare:
                    chosen[i]=fare
                    left-=u
            record=metrics(jobs,chosen,chosen,ceiling)
            row['orders'][mode]=list(chosen)
            c.update(record)
            if mode=='adaptive':
                change=rate*abs(record['units']-4)//4//8
                rate+=max(1,change) if record['units']>4 else -change
            if mode=='meter':
                for i in ids:
                    diff=utility[i]-(jobs[i][1]-jobs[i][0] if i in chosen else 0)
                    checks['better' if diff>0 else 'worse' if diff<0 else 'tie']+=1
                checks['strict_welfare_improvements']+=int(record['gap']>0)
        for size in (1,2):
            for members in combinations(ids,size):
                gain,example=challenge(jobs,opts,members,utility)
                checks[f'groups_{size}']+=1
                checks[f'reports_{size}']+=16**size
                checks[f'profitable_{size}']+=int(gain>0)
                checks[f'max_gain_{size}']=max(checks[f'max_gain_{size}'],gain)
                if gain>maximum:
                    maximum=gain
                    witness=dict(batch=t,**example)
        # Optional distribution comparison on the fixed roster only.
        # Every accepted buyer pays at least cost, so floor excess is nonnegative.
        rebates=[]
        rotating=[]
        for i in ids:
            possible=[]
            for b in range(16):
                altered=jobs.copy()
                altered[i]=(jobs[i][0],b)
                optimum,team=choose(altered)
                excess=sum(choose(altered,j)[0]-optimum+altered[j][1]-altered[j][0]
                           for j in team)
                possible.append(excess)
            q,r=divmod(min(possible),len(jobs))
            rebates.append(q)
            rotating.append(q+int((i-t)%len(jobs)<r))
        row['rebates']=rebates
        record=metrics(jobs,winners,payments,ceiling)
        record['rebates']=sum(rebates)
        record['seller']-=sum(rebates)
        record['customer']+=sum(rebates)
        assert record['seller']>=0
        assert record['seller']+record['customer']==ceiling
        rebated.update(record)
        row['rotating']=rotating
        extra=sum(rotating)-sum(rebates)
        record['rebates']+=extra
        record['seller']-=extra
        record['customer']+=extra
        assert record['seller']>=0
        assert record['seller']+record['customer']==ceiling
        rotated.update(record)
        batches.append(row)
    if controls is not None:
        for mode,values in controls.items():
            assert all(stats[mode][key]==v for key,v in values.items())
    assert checks['max_gain_1']==0
    assert stats['vcg']['gap']==stats['vcg']['underfunded']==0
    return dict(scope='F02 chain NOT RUN',totals=stats,rebated=rebated,rotated=rotated,tests=checks,maximum_example=witness,batches=batches)

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps(run(),separators=(',',':')))
