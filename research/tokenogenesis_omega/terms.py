"""Run with pinned CRYPTOGENESIS at the front of PYTHONPATH. Read-only fixtures."""
from fractions import Fraction
from itertools import combinations, product
from collections import Counter
from types import SimpleNamespace
from pathlib import Path
from hashlib import sha256
import json
from cryptogenesis.ledger import Ledger, LedgerError
from cryptogenesis import sov_constitution as law
from qualification import frontier_capture_model as model

def money():
    expected=dict(zip(['frontier-reserve','network-security','ecosystem','treasury','founder'],
                      [500000000,200000000,150000000,97800000,52200000]))
    assert law.DECIMALS==9 and law.OPENING_ATOMS==10**18
    assert {k:law.OPENING_ATOMS*p//10000 for k,p in law.ALLOCATION_BPS}=={k:v*10**9 for k,v in expected.items()}
    assert sum(expected.values())==10**9
    seats={f'seat-{i}':f'provider-{i}' for i in range(4)}
    splits=intervals=0
    for share in (0,1,2500,5000,7777,10000):
        obj=SimpleNamespace(_genesis={'native_fees':{'collector':'c'},'validator_economics':{'share_bps':share}})
        for cursor,carry in product(range(4),[0,1,5000,9999]):
            state=dict(validator_payees=seats,reward_cursor=cursor,fee_fraction=carry)
            paid=Counter()
            for n,fee in enumerate((0,1,7,3,10**12,13,1),1):
                z=Ledger.split_fee(obj,state,fee)
                assert sum(z.values())==fee
                paid.update(z)
                amount,remainder=divmod(sum(paid.values())*share+carry,10000)
                assert state['fee_fraction']==remainder
                assert sum(paid[p] for p in seats.values())==amount
                assert all(paid[p]==amount//4+int((i-cursor)%4<amount%4) for i,p in enumerate(seats.values()))
                splits+=1
        for cost,cap,fees,steady in product((0,1,10,34),(0,1,10,34),range(201),(False,True)):
            facts=dict(interval='window',gross_fee_floor_atoms=str(fees),operators={
                k:dict(routine_cost_atoms=str(cost),recovery_cost_atoms='0',reserve_cap_atoms=str(cap))
                for k in seats})
            ok=not (steady and cap) and cost<=fees*share//40000+cap
            try: result=law._interval(facts,set(seats),share,fee_only=steady)
            except LedgerError: assert not ok
            else: assert ok and result==('window',4*cap)
            intervals+=1
    # Already encumbered 40 stays unavailable. Delay/price cases use separate purchasing power and cash.
    paths={}
    for inflow in (0,25,40,80):
        for power in (100,50,10):
            for recovery in (0,70):
                cash=160
                for t in range(12):
                    cash+=inflow
                    due=(40+(recovery if t==2 else 0))*100//power
                    if cash-40<due:break
                    cash-=due
                    assert cash>=40
                else:t=12
                paths[f'{inflow}/{power}/{recovery}']=t
    return dict(supply=expected,fee_prefixes=splits,intervals=intervals,consecutive=paths)

def trade():
    # Unitary identical conforming service, independent costs, bid cap 6, ties by index.
    out={}
    for mode in ('first','second'):
        c=Counter()
        for costs in product(range(1,7),repeat=3):
            def profit(bids):
                order=sorted(range(3),key=lambda i:bids[i])
                price=bids[order[0 if mode=='first' else 1]]
                return [price-costs[i] if i==order[0] else 0 for i in range(3)]
            base=profit(costs)
            assert min(base)>=0
            for size in (1,2):
                gain=0
                for members in combinations(range(3),size):
                    for b in product(range(1,7),repeat=size):
                        bids=list(costs)
                        for i,x in zip(members,b): bids[i]=x
                        p=profit(bids)
                        gain=max(gain,sum(p[i]-base[i] for i in members))
                c[f'positive_{size}']+=int(gain>0)
                c[f'max_{size}']=max(c[f'max_{size}'],gain)
        out[mode]=dict(c)
    assert out['second']['max_1']==0 and out['second']['max_2']>0
    return out

def queue():
    # Immutable request size and value private. Single expiring batch, eight resource units.
    # Benchmark knows true values. No real mempool or consensus behavior is presumed.
    rows={k:Counter() for k in ['flat','meter','adaptive','oracle','idle']}
    price=2
    for t in range(48):
        jobs=[(1+((i*7+t*3)%5),1+((t*19+i*7)%15)) for i in range(6 if t%8<6 else 2)]
        def score(w): return sum(jobs[i][1]-jobs[i][0] for i in w)
        feasible=[w for n in range(len(jobs)+1) for w in combinations(range(len(jobs)),n)
                  if sum(jobs[i][0] for i in w)<=8]
        best=max(feasible,key=score)
        for k,c in rows.items():
            fares=[3 if k=='flat' else u*(price if k=='adaptive' else 1) for u,v in jobs]
            if k=='oracle': chosen=list(best)
            elif k=='idle': chosen=[]
            else:
                chosen=[];left=8
                for i,(u,v) in enumerate(jobs):
                    if left>=u and v>=fares[i]:chosen.append(i);left-=u
            used=sum(jobs[i][0] for i in chosen)
            cash=sum(fares[i] for i in chosen)
            c.update(blocks=1,orders=len(chosen),units=used,surplus=score(chosen),
                     idle=int(not chosen),fees=cash,underfunded=max(0,used-cash),
                     small=sum(jobs[i][0]==1 for i in chosen),gap=score(best)-score(chosen))
            if k=='adaptive':
                step=price*abs(used-4)//4//8
                price+=max(1,step) if used>4 else -step
            assert score(chosen)<=score(best) and used<=8
    return {k:dict(v) for k,v in rows.items()}

def existing():
    # Exercise actual ordinary Job transitions at stated boundaries. No cryptographic substitution.
    m=model
    d=m.native_state(m.State())
    terms=dict(job=m.JOB,spec=m.SPEC,evidence=m.EVIDENCE[0])
    for h,a,p,x in [(1,'commission',m.SPONSOR,m.commission()),(2,'submit',m.WORKER,terms),
                    (3,'review',m.REVIEWER,dict(terms,approve=True,verdict=m.VERDICTS[0])),
                    (5,'refund',m.SPONSOR,dict(job=m.JOB))]:
        m.apply_native(d,h,m.Intent(a,p,x))
    assert d['accounts'][m.WORKER]['balance']==0 and d['accounts'][m.SPONSOR]['balance']==13
    return dict(refund=5,paid=0,**m.counterexamples())

# Key = a prospectively admitted right, never a free-form invoice label.
# Separate uses can share underlying evidence. A signed agreement and independent facts are inputs.
RIGHTS=('delivery','licence')
def step(state,key,action,backstop):
    i=RIGHTS.index(key)
    old=state[i]
    if action=='fund' and old=='free':new='locked'
    elif action=='submit' and old=='locked':new='filed'
    elif action=='confirm' and old=='filed':new='proved'
    elif action=='dispute' and old in ('filed','proved','ready'):new='held'
    elif action=='final_review' and old=='held':new='resolved'
    elif action=='absence' and old=='filed':new='waiting'
    elif action=='replacement_confirms' and old=='waiting' and backstop:new='proved'
    elif action=='window_closed' and old=='proved':new='ready'
    elif action=='close_unstarted' and old=='locked':new='returned'
    elif action=='settle' and old in ('ready','resolved'):new='paid'
    else:return state
    s=list(state);s[i]=new
    return tuple(s)

def claims(backstop):
    # Principal 5 each, fully encumbered from independent subaccounts.
    # Maximum review resources outside principal: 2 primary, 2 dispute, optionally 2 replacement each.
    events=('fund','submit','confirm','dispute','final_review','absence','replacement_confirms',
            'window_closed','close_unstarted','settle','self_confirm','silence','rename','retry')
    start=('free','free')
    seen={start};todo=[start];edges=0
    while todo:
        s=todo.pop()
        for i,a in product(range(2),events):
            t=step(s,RIGHTS[i],a,backstop); edges+=1
            assert t[1-i]==s[1-i]
            if t[i]=='paid' and s[i]!='paid': assert s[i] in ('ready','resolved') and a=='settle'
            if t[i]=='returned' and s[i]!='returned':assert s[i]=='locked' and a=='close_unstarted'
            if s[i] in ('paid','returned') or a in ('self_confirm','silence','rename','retry'):assert t==s
            if a=='fund' and s[i]!='free':assert s==t
            paid=5*t.count('paid'); free=5*(t.count('free')+t.count('returned'))
            reserved=5*sum(k in {'locked','filed','proved','waiting','held','ready','resolved'} for k in t)
            assert free+paid+reserved==10
            if t not in seen:seen.add(t);todo.append(t)
    assert ('paid','paid') in seen and ('held','paid') in seen
    w=('waiting','paid')
    for a in ['replacement_confirms','window_closed','settle']:w=step(w,RIGHTS[0],a,backstop)
    assert (w==('paid','paid'))==backstop
    return dict(states=len(seen),steps=edges,with_absence=list(w),required=10+2*(4+2*int(backstop)))

def verdicts():
    # 1 buyer, 1 worker, independent reviewer. Basis points of true fulfillment.
    rows=[]
    for p,h,c in product([0,50,100],[0,50,100],[0,1,2]):
        # Objective value: fulfill (+12−5) or undeserved acceptance (−5 correction cost).
        # Ordinary and protected buyer payoffs conditional on service.
        ordinary=12-(100-h)*5/100
        worker=(100-h)*5/100-3
        assert min(ordinary,worker+3)>=0
        rows.append(dict(fulfilment_pct=p,withholding_pct=h,review_cost=c,
          worker_if_fulfilled=worker,protected_worker=2,
          blind_expected_net=(7*p-5*(100-p))/100,review_expected_net=7*p/100-c))
    # 29 future rent, permanent loss only when observed with probability d, gain 100.
    incentives=[]
    for d,delta in product((10,50,100),(50,80,95,99)):
        loss=Fraction(29*d*delta,100*(100-delta))
        incentives.append([d,delta,str(100-loss),loss>100])
    return dict(rows=rows,repeated=incentives)

if __name__=='__main__':
    assert sha256(Path(__file__).with_name('terms.md').read_bytes()).hexdigest()=='52399a78f3361bb85d26a54d4b8973fc054ef6f665a76e82a397a1acde9420fd'
    print(json.dumps(dict(money=money(),trade=trade(),queue=queue(),ordinary=existing(),
       rights=[claims(False),claims(True)],participation=verdicts()),indent=2))
