"""Frozen prospective generator and decision experiment. Independent ledgers per path."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
from policy import AFTER,NET,BASE,decide

HERE=Path(__file__).resolve().parent
NAMES=('fast','slower','stalled','supply','margin','absence')
RULES=('static','fixed90','fixed100','capacity','payback','trailing')
def seed():
    return hashlib.sha256(b''.join((HERE/f).read_bytes() for f in
        ('protocol.md','policy.py','market.py'))).hexdigest()

def draw(s,*labels):
    return int(hashlib.sha256(('/'.join([s,*map(str,labels)])).encode()).hexdigest()[:12],16)

def episodes(s):
    for i in range(24):
        block=i//8
        u=lambda k,n:draw(s,'V3',i,k)%n
        start=(2,15,48)[block]+u('start',8)
        yield dict(name=f'capital-{i}',agi_month=start,asi_month=start+(13,35,65)[block]+u('end',9),months=72,
            physical_scale_bps=(10000,100,2000,7000)[i%4],demand_scale_bps=2000+u('reach',13001),
            price_scale_bps=4500+u('price',10001),cost_scale_bps=6000+u('cost',11001),
            evidence_scale_bps=6500+u('evidence',3501),sov_turnover_bps=(9999,9800,9500)[i%3],
            stress=bool(i%2),qualification_hold_months=1+u('delay',4))

def markets(s):
    for i in range(96):
        regime=NAMES[i//16]
        tape=[]
        for t in range(8):
            n=lambda k,b:draw(s,'physical',i,t,k)%b
            demand={'fast':16*2**t,'slower':14+5*t,'stalled':19-2*t,'supply':24+18*t,
                    'margin':28+10*t,'absence':0 if t>0 else 12}[regime]
            shock=regime=='supply' and 2<=t<=5
            price={'fast':90-7*t,'margin':85-10*t}.get(regime,76)+n('bid',9)
            wage=8+n('wage',6)
            materials=4+n('inputs',4)
            power=3+n('power',3)
            qa=3+n('review',2)
            recovery=2+n('remedy',3)
            fee=2
            cost=wage+materials+power+qa+recovery+fee
            energy=8+n('outage',6) if shock else 24+n('energy',48)
            compute=12 if shock else 22+n('compute',43)
            orders=demand*(70+n('competition',31))//100
            # Customer utility exceeds a costed conventional outside option or demand is excluded.
            customer=price+15+n('benefit',30)
            alternative=12+n('best',10)
            rights=n('rights',20)!=0
            independent=n('control',20)!=0
            prepared=rights and independent and customer-price>alternative
            quality=68+n('quality',31)
            contest=n('dispute',19)
            lag=1+n('collection',3)
            build=102+n('build',120)
            # commission lead, committed all-inclusive installation, hardware and end-of-life cost
            lead=1+n('permit',3)
            tape.append(dict(demand=demand,orders=orders if prepared else 0,energy=energy,compute=compute,
                rights=rights,independent=independent,customer=customer,alternative=alternative,price=price,
                wage=wage,materials_unit=materials,power_unit=power,qa=qa,remedy=recovery,fee=fee,cost=cost,
                royalty=price//10,quality=quality,contest=contest,lag=lag,build=build,lead=lead,
                staff=int(n('staff',8)!=0),materials=int(not shock and n('materials',7)!=0),
                sites=1+n('sites',7)))
        yield dict(index=i,regime=regime,tape=tape)

def physical(path,rule,trace=False):
    cash=1600
    outstanding=480
    builds=[]
    incoming=[0]*12
    history=[]
    log=[]
    costs=accepted=tried=settled=credits=variable=gross=royalty=review=fees=benefit=0
    for t,r in enumerate(path['tape']):
        cash+=incoming[t]
        gross+=incoming[t]
        outstanding-=60
        cash-=60
        capacity=10+10*sum(start<=t for start in builds)
        limit=min(capacity,r['energy'],r['compute'],r['orders'],(cash-outstanding)//r['cost'])
        margin=r['quality']*(100-r['contest'])*(r['price']-r['royalty'])//10000-r['cost']
        attempts=limit if margin>0 and t+r['lag']<8 else 0
        good=attempts*r['quality']//100
        actual=good*(100-r['contest'])//100
        amount=actual*(r['price']-r['royalty'])
        incoming[t+r['lag']]+=amount
        outlay=r['cost']*attempts
        cash-=outlay
        tried+=attempts
        accepted+=good
        settled+=actual
        credits+=actual*r['price']
        royalty+=actual*r['royalty']
        variable+=outlay
        review+=attempts*r['qa']
        fees+=attempts*r['fee']+60
        benefit+=actual*(r['customer']-r['price']-r['alternative'])
        slots=10*(1+len(builds))
        facts=dict(cash=cash,earned=max(0,cash-1600),protected=outstanding,cost=r['build'],
                   materials=r['materials'],staff=r['staff'],sites=r['sites']-len(builds),
                   energy=r['energy'],compute=r['compute'],orders=r['orders'],slots=slots,
                   margin_floor=max(0,margin),life=max(0,8-t-r['lead']-r['lag']))
        safe=(min(r['materials'],r['staff'],facts['sites'],facts['life'],margin)>0 and
              min(r['energy'],r['compute'],r['orders'])>slots and
              min(cash-outstanding,cash-1600)>=r['build'])
        realized=incoming[t]-60-outlay
        if type(rule) is int:
            vote=bool(rule & (1<<t))
        elif rule in ('payback','trailing'):
            vote=decide(rule,facts,history)
        else:
            vote={'static':False,'fixed90':realized*9>=r['build']*10,
                  'fixed100':realized>=r['build'],
                  'capacity':attempts==capacity and realized>=r['build'] and
                      cash-outstanding-r['build']>=60+attempts*r['cost']}[rule]
        invest=r['build'] if safe and vote else 0
        if invest:builds.append(t+r['lead'])
        history.append(facts)
        cash-=invest
        costs+=invest
        assert cash>=outstanding and cash==1600+gross-variable-costs-60*(t+1)
        if trace:
            log.append([capacity,attempts,good,actual,incoming[t],outlay,invest,cash,outstanding])
    assert credits==gross+royalty and 0<=settled<=accepted<=tried
    return dict(net=cash-1600,builds=len(builds),capex=costs,attempted=tried,passed=accepted,
                settled=settled,collections=credits,royalty=royalty,costs=variable,review=review,
                service=fees,customer_gain=benefit,**({'log':log} if trace else {}))

def experiment():
    s=seed()
    results=[]
    for path in markets(s):
        candidates={k:physical(path,k,True) for k in RULES}
        oracle,mask=max((physical(path,m)['net'],-m) for m in range(256))
        candidates['oracle']=physical(path,-mask,True)
        assert all(x['net']<=oracle for x in candidates.values())
        results.append({**path,'bestMask':-mask,'outcomes':candidates})
    return dict(seed=s,rows=results)

if __name__=='__main__':
    if not __debug__:raise RuntimeError("enable assertions")
    print(json.dumps(experiment(),separators=(',',':')))
