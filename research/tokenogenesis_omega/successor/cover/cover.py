"""Robust finite availability terms. All sources & units hypothetical. Pure calculation."""
from collections import Counter
from pathlib import Path
from itertools import product
import hashlib,json,sys
H=12
def quote(*,cash,held,liquid,power_floor,recovery,horizon,duty,variable,controls,assent):
    """Return maximum affordable new term, never an authorization. Integer cash."""
    positive=(power_floor,horizon,duty)
    if (any(type(v)!=int or v<=0 for v in positive) or
        any(type(v)!=int or v<0 for v in (cash,held,recovery,liquid,variable)) or
        not 0< power_floor <=100 or liquid>100 or controls is not True or assent is not True):
        return None
    if held>cash:return None
    free=(cash-held)*liquid//100
    readiness=(duty*100+power_floor-1)//power_floor
    call=(variable*100+power_floor-1)//power_floor
    buffer=recovery*readiness
    n=min(horizon,max(0,free-buffer)//(readiness+call))
    return dict(periods=n,usable=free,per_period=readiness+call,contingency=buffer,
                required=horizon*(readiness+call)+buffer,
                missing=max(0,horizon*(readiness+call)+buffer-free),authorized=0)

def load(path):
    rows=[json.loads(s) for s in Path(path).read_text().splitlines()]
    assert len(rows)%12==0
    markets=[]
    for j in range(0,len(rows),12):
        a=[]
        for k,r in enumerate(rows[j:j+12]):
            m=r['m'];assert m['t']==k and m['power'] in (50,100)
            valid=[(q['total'],q['cost'],q['key'],q['floor'],int(q['ids']==r['fixed'])) for q in r['slates']
                   if m['value']*100>(q['total']+60)*m['power']]
            a.append((m['income'],m['value'],100//m['power'],sorted(valid)))
        markets.append(a)
    return markets

def menu(rows,rule,payer):
    options=[x for x in rows if x[0]+24<=payer and (rule!='fixed' or x[-1])]
    if not options:return None
    if rule=='first':return min(options,key=lambda x:(x[3],x[0],x[1],x[2]))
    return options[0]

def run(markets,rule='choice',method='roll',support=120,recovery=2,share=100,lag=0,review=144,exit_at=12):
    """Prepaid readiness, with no capacity or income promise for a following term."""
    stats=Counter(periods=0,orders=0,full=0,all_orders=0,ready_no_orders=0,retained=0,
                  sponsor=0,review=0,fees=0,uncollected=0,minimum_buffer=0,insolvencies=0,absent=0,liquid_end=0)
    if recovery is None:return dict(stats,unbounded_refusals=len(markets))
    for path in markets:
        security=support
        buffer=20*recovery
        sponsor=800
        reviewer=review
        releases=[0]*(H+lag+1)
        active=orders=0
        if method=='term' and security < 22*H+buffer:
            stats['liquid_end']+=security
            continue
        for i,(income,value,fx,options) in enumerate(path):
            security+=releases[i];releases[i]=0
            sponsor+=income
            if i>=exit_at:
                stats['absent']+=1
                break
            if security<20+buffer:break
            eligible=menu(options,rule,sponsor) if reviewer>=12 and security>=22+buffer else None
            if eligible:
                price,real=eligible[:2]
                sponsor-=price+24
                reviewer-=12
                releases[i+1+lag]+=60*share//100
                stats.update(orders=1,sponsor=price+24,review=12,fees=60,retained=value-real-1)
                orders+=1
            security-=(10+int(bool(eligible)))*fx
            stats.update(periods=1,retained=-10)
            active+=1
            if security<buffer:stats['insolvencies']+=1
            assert sponsor>=0 and reviewer>=0 and security>=buffer
        stats.update(full=int(active==H),all_orders=int(orders==H),ready_no_orders=int(active==H and not orders),
            liquid_end=security,minimum_buffer=buffer*int(active>0),uncollected=sum(releases))
    return dict(stats)

def solve(path):
    # Offline bound: retain every reachable non-dominated cash state for each count.
    # This bound assumes no payment lag beyond next period and immediate usable share of 100%.
    frontier={(800,120,0)}
    longest=0;peak=0
    for i,(income,value,fx,opts) in enumerate(path):
        nxt=set()
        for s,z,n in frontier:
            if z<60:continue
            s+=income
            nxt.add((s,z-10*fx,n))
            q=menu(opts,'choice',s)
            if z>=62 and q:nxt.add((s-q[0]-24,z-11*fx+60,n+1))
        if not nxt:break
        frontier=nxt
        longest=i+1;peak=max(x[2] for x in frontier)
    return longest,peak

def run_all(file):
    markets=load(file)
    primary={k:run(markets,rule=k) for k in ('fixed','first','choice')}
    cap=[solve(path) for path in markets]
    grid={f'{s}/{r}/{a}/{l}':run(markets,support=s,recovery=r,share=a,lag=l)
          for s,r,a,l in product([0,60,120,240,304],[0,2,5,None],[0,50,100],[0,2])}
    full={s:run(markets,method='term',support=s) for s in (120,280,303,304)}
    return dict(markets=len(markets),cases=grid,primary=primary,full=full,
                oracle=dict(periods=sum(a for a,b in cap),orders=sum(b for a,b in cap),full=sum(a==12 for a,b in cap)),
                no_review=run(markets,review=2),exit=run(markets,exit_at=3))
if __name__=='__main__':
    assert __debug__
    print(json.dumps({name:run_all(path) for name,path in zip(('original','fresh'),sys.argv[1:],strict=True)},sort_keys=True,indent=1))
