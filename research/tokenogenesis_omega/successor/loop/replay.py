"""Rebuild each balance from all previous economic events. No imports from the producer."""
from pathlib import Path
from collections import Counter
import hashlib, json, copy

HERE=Path(__file__).resolve().parent
def pin(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def profile(p,rule,adjust=False):
    jobs=[]
    builds=[]
    trace=[]
    owed=0
    end=-1
    activePeriods=0
    avoided=0
    for t,s in enumerate(p['periods']):
        buyer=24000
        escrow=0
        income=expenses=eligible=due=customer=held=returned=0
        for u in jobs:
            buyer-=u['gross']
            expenses+=u['cost']
            if u['due']>t or u['blocked']:
                escrow+=u['gross']
                if u['due']<=t:held+=u['n']
            else:
                income+=u['receipt']
                eligible+=u['cleared']
                buyer+=u['gross']-u['receipt']
                returned+=u['gross']-u['receipt']
                customer+=u['benefit']
                if u['due']==t:due+=u['receipt']
        capital=sum(x[1] for x in builds)
        throughput=10*(1+sum(x[0]<=t for x in builds))
        requested=min(s['pool'],10+eligible//2)
        cash=1800+income-expenses-capital-12*(t+1)
        paid=sum(x['n'] for x in jobs)
        network=810+15*paid-owed
        assert buyer+escrow+cash+network+expenses+capital+12*(t+1)+owed-15*paid==26610
        available=network-70-2*136
        operation=end>=t or (s['available'] and available>=136)
        activePeriods+=int(operation and s['available'])
        cost=s['direct']+27
        profit=s['price']*s['accept']//100-cost
        orders=[0]
        if operation and s['available'] and s['rights'] and s['separate'] and rule!='decline':
            for n in range(1,min(requested,throughput,s['energy'],s['compute'])+1):
                if s['benefit']<=s['price']+s['alternative'] or profit<=0:continue
                if buyer<n*s['price'] or cash<n*cost+160+12*(7-t):continue
                if t+s['lag']>=8:continue
                if max(end+1-t,s['lag']+1)*136+2*n>available:continue
                orders.append(n)
        volume=max(orders)
        if adjust:
            def expected(n):return (n*s['accept']//100)*s['price']-n*cost
            # At positive cost only the lowest quantity in each acceptance class is relevant.
            smallest={}
            for n in orders:smallest.setdefault(n*s['accept']//100,n)
            volume=max(smallest.values(),key=expected)
            assert volume==max(orders,key=expected)
            avoided+=orders[-1]-volume
        if volume:
            c=volume*s['accept']//100
            date=t+s['lag']
            blocked=s['disputed'] or not p['periods'][date]['available']
            end=max(date,end)
            jobs.append(dict(n=volume,gross=volume*s['price'],cost=volume*cost,due=date,blocked=blocked,
                             cleared=c,receipt=c*s['price'],benefit=c*(s['benefit']-s['alternative']-s['price'])))
        cash-=volume*cost
        escrow+=volume*s['price']
        buyer-=volume*s['price']
        if operation:
            total=s['power']*(68+volume)
            owed+=total
            network-=total
            assert network>=342+136*max(0,end-t)
        possible=min(s['compute'],s['energy'],requested)-10*(1+len(builds))
        life=8-t-s['lead']-s['lag']
        affordable=(volume and life>0 and possible>0 and cash>=1800+s['capex']
                    and not s['disputed'] and min(s['staff'],s['materials'])>0)
        decision={ 'fraction90':(cash-1800)*9//10>=s['capex'],
                   'payback':profit*life*min(10,possible)>s['capex']}.get(rule,False)
        if type(rule) is int:decision=bool((rule>>t)&1)
        amount=s['capex'] if affordable and decision else 0
        if amount:builds.append((t+s['lead'],amount))
        assert cash-amount>=160+12*(7-t) and buyer>=0
        trace.append([requested,throughput,volume,due,amount,buyer,escrow,cash-amount,network,15*volume,end,int(operation)])
    assert not volume and end<8
    owner=cash-amount-1800
    return dict(log=trace,ready=activePeriods,attempts=paid,settled=eligible,unresolved=held,
                escrow=escrow,refund=returned,spent=expenses,royalty=4*paid,review=8*paid,fees=15*paid,
                security_cost=owed,security_end=network,investment=capital,owner_net=owner,
                customer_increment=customer,network_adjusted=owner+network-810),avoided

def variations(paths):
    out=copy.deepcopy(paths)
    anchor=pin(HERE/'results.json')+pin(HERE/'resizing.md')
    for i,p in enumerate(out):
        for t,x in enumerate(p['periods']):
            def wiggle(label,band):
                key=f'{anchor}/{i}/{t}/{label}'.encode()
                return int.from_bytes(hashlib.sha256(key).digest(),'big')%(2*band+1)-band
            x['pool']=max(0,x['pool']+wiggle('pool',3)) if x['pool'] else 0
            delta=wiggle('value',18)
            x['price']+=delta
            x['benefit']+=delta
            x['accept']=max(0,min(100,x['accept']+wiggle('grade',12)))
            x['capex']+=wiggle('budget',60)
    return out

def compare(paths):
    metrics={'fraction90':Counter(),'resized90':Counter()}
    changes=[]
    for i,p in enumerate(paths):
        a,_=profile(p,'fraction90')
        b,n=profile(p,'fraction90',True)
        for k,x in zip(metrics,[a,b]):
            metrics[k].update({j:t for j,t in x.items() if j!='log'})
        changes.append([i,p['regime'],n,b['owner_net']-a['owner_net'],b['customer_increment']-a['customer_increment'],
                        b['settled']-a['settled'],b['network_adjusted']-a['network_adjusted']])
    return dict(totals=metrics,changes=changes)

def verify():
    for line in (HERE/'frozen.sha256').read_text().splitlines():
        h,n=line.split()
        assert pin(HERE/n)==h
    data=json.loads((HERE/'results.json').read_bytes())
    assert data['fee']==15 and data['duty']==68
    sums={k:Counter() for k in data['totals']}
    for p in data['paths']:
        best,mask=max((profile(p,m)[0]['owner_net'],-m) for m in range(64))
        assert p['mask']==-mask and p['results']['hindsight']['owner_net']==best
        for k,obs in p['results'].items():
            check,_=profile(p,k if k!='hindsight' else -mask)
            assert check==obs,(k,p['sample'],p['regime'])
            sums[k].update({name:value for name,value in check.items() if name!='log'})
    assert sums==data['totals'] and len(data['paths'])==24
    return dict(cash_observations=24*8*5,schedules=24*64,primary=compare(data['paths']),
                sensitivity=compare(variations(data['paths'])))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(verify(),indent=1,sort_keys=True))
