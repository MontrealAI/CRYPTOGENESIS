"""Finite research projection. No signing, ledger access, external effects, or runtime configuration."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import sys,json

FOLDER=Path(__file__).resolve().parent
ROOT=FOLDER.parent
sys.path.insert(0,str(ROOT))
from capital.policy import plan,recognize
from cover.cover import quote
from cover.duties import price,gain

def digest(p):return sha256(p.read_bytes()).hexdigest()
def bindings():
    for line in (FOLDER/'pins.sha256').read_text().splitlines():
        h,n=line.split()
        assert digest(ROOT/n)==h
    v=json.loads((ROOT/'settle/pair.json').read_bytes())
    fee=2*3+v['B_fees']['worker']+v['B_fees']['reviewer']
    reward=price(590,60,3,2,2,3,160)
    assert fee==15 and gain(reward,590,60,3,2,2,3)<=-600
    return reward,4*(reward+8)+3+1,fee

REWARD,DUTY,FEE=bindings()
H=8
BASE={'buyer':24000,'firm':1800,'security':810,'prior':160,'oldNetwork':70,'ready':12}
RULES=('decline','static','fraction90','payback')
def seed():
    return sha256(b''.join((FOLDER/f).read_bytes() for f in ('design.md','pins.sha256','coupled.py'))).hexdigest()
def cases():
    s=seed()
    for j,regime in enumerate(('growth','quiet','slowPay','supply','exit','dispute')):
        for i in range(4):
            path=[]
            for t in range(H):
                def rng(k,n):
                    return int(sha256(f'{s}/{j}/{i}/{t}/{k}'.encode()).hexdigest()[:12],16)%n
                stress=regime=='supply' and 2<=t<=5
                exit=regime=='exit' and t>=4
                customer=104+rng('ticket',27)-t*4
                available=(0 if i==0 else rng('thin',4)) if regime=='quiet' else 10+4*t+rng('orders',13)
                path.append(dict(pool=available,price=customer,alternative=7+rng('competing',12),benefit=customer+14+rng('value',17),
                    power=2 if stress or (i==1 and 2<=t<=4) else 1,lag=3 if regime=='slowPay' else 1+(i==3),
                    lead=1+(i==2),energy=4 if stress else 20+rng('power',17),compute=5 if stress else 20+rng('plant',18),
                    rights=not(i==2 and t==2),separate=not(i==3 and t==3),available=not exit,
                    staff=int(not stress),materials=int(not stress),capex=142+rng('installation',104),
                    accept=55+rng('quality',20) if regime=='dispute' else 83+rng('quality',17),
                    disputed=regime=='dispute' and t in (2,3),direct=21+rng('production',11)+(15 if stress else 0)))
            yield dict(regime=regime,sample=i,periods=path)

def simulate(case,rule):
    buyer=BASE['buyer']
    cash=BASE['firm']
    reserve=BASE['security']
    escrow=0
    pending=[]
    paid=set()
    ready=orders=final=refund=fees=royalty=benefit=spent=securityCost=investment=held=0
    installs=[]
    entries=[]
    last=-1
    carry=0
    for t,r in enumerate(case['periods']):
        reserve+=carry
        carry=0
        cash-=12
        received=0
        for rec in pending:
            if rec['due']!=t:continue
            if not r['available'] or rec['debated']:
                held+=rec['n']
                continue
            n=rec['good']
            returned=(rec['n']-n)*rec['ticket']
            refund+=returned
            buyer+=returned
            escrow-=rec['n']*rec['ticket']
            if n==0:continue
            # One certified batch of homogeneous paid lots. Settlement eligibility is external.
            claim=dict(id=str(rec['start']),buyer='buyer',worker='firm',reviewer='external',
                reproducer='observer',accepted=True,rights=True,final=True,unrelated=True,
                counterfactual=True,criteria_frozen=True,undisputed=True,gross=n*rec['ticket'],
                costs=n*rec['cost'],exposure=0,customer_value=n*rec['value'],alternative_net=n*rec['alt'])
            result=recognize(claim,paid)
            assert result['eligible']
            benefit+=result['incremental']
            paid.add(claim['id'])
            assert not recognize(claim,paid)['eligible']
            final+=n
            cash+=claim['gross']
            received+=claim['gross']
        def backed(term,n):
            q=quote(cash=reserve,held=70,liquid=100,power_floor=50,recovery=2,
                    horizon=term,duty=DUTY,variable=0,controls=True,assent=True)
            return q['required']+2*n<=q['usable']
        minimum=max(last-t+1,1)
        due=last>=t
        active=due or (r['available'] and backed(minimum,0))
        if active:assert backed(minimum,0)
        installed=10+10*sum(x<=t for x in installs)
        # Eligible demand rises only by activating additional members of the fixed outside pool.
        reachable=min(r['pool'],10+final//2)
        amount=r['direct']+8+FEE+4
        exposure=160+12*(7-t)
        n=0
        qualified=(active and r['available'] and r['rights'] and r['separate'] and
                   r['benefit']-r['price']>r['alternative'] and t+r['lag']<H)
        estimated=r['accept']*r['price']//100-amount
        if qualified and rule!='decline' and estimated>0:
            bound=min(installed,r['energy'],r['compute'],reachable,buyer//r['price'],(cash-exposure)//amount)
            term=max(minimum,1+r['lag'])
            n=next((k for k in range(bound,0,-1) if backed(term,k)),0)
        if n:
            last=max(last,t+r['lag'])
            buyer-=n*r['price']
            escrow+=n*r['price']
            orders+=n
            spent+=n*amount
            royalty+=n*4
            cash-=n*amount
            carry=n*FEE
            fees+=carry
            pending.append(dict(n=n,good=n*r['accept']//100,ticket=r['price'],value=r['benefit'],
                         start=t,due=t+r['lag'],debated=r['disputed'],cost=amount,alt=r['alternative']))
        if active:
            ready+=int(r['available'])
            actual=(DUTY+n)*r['power']
            reserve-=actual
            securityCost+=actual
            assert reserve>=70+2*DUTY*(2+max(0,last-t))
        slots=10+10*len(installs)
        earned=max(0,cash-1800)
        # Capacity is commissioned only after its physical lead. A later customer never owes us work.
        safe=(n>0 and not r['disputed'] and min(r['materials'],r['staff']) and
              min(r['energy'],r['compute'],reachable)>slots and t+r['lead']+r['lag']<H and
              earned>=r['capex'] and cash-exposure>=r['capex'])
        if type(rule) is int:vote=bool(rule>>t&1)
        elif rule=='fraction90':vote=9*earned>=10*r['capex']
        elif rule=='payback':
            vote=plan(cash=cash,earned=earned,protected=exposure,cost=r['capex'],materials=r['materials'],
                      staff=r['staff'],sites=1,energy=r['energy'],compute=r['compute'],orders=reachable,
                      slots=slots,margin_floor=max(0,estimated),life=max(0,H-t-r['lead']-r['lag']))
        else:vote=False
        build=int(bool(safe and vote))*r['capex']
        if build:installs.append(t+r['lead'])
        cash-=build
        investment+=build
        assert buyer>=0 and cash>=exposure and reserve>=70 and escrow>=0
        external=spent-fees+12*(t+1)+investment+securityCost
        assert buyer+escrow+cash+reserve+carry+external==24000+1800+810
        entries.append([reachable,installed,n,received,build,buyer,escrow,cash,reserve,carry,last,int(active)])
    assert not carry
    return dict(ready=ready,attempts=orders,settled=final,unresolved=held,escrow=escrow,refund=refund,
                spent=spent,royalty=royalty,review=8*orders,fees=fees,security_cost=securityCost,
                security_end=reserve,investment=investment,owner_net=cash-1800,customer_increment=benefit,
                network_adjusted=cash-1800+reserve-810,log=entries)

def run():
    data=[]
    for case in cases():
        outcomes={k:simulate(case,k) for k in RULES}
        # No module initiated in periods 6 or 7 can mature and earn by the last period.
        end,mask=max((simulate(case,k)['owner_net'],-k) for k in range(64))
        outcomes['hindsight']=simulate(case,-mask)
        assert all(end>=outcomes[k]['owner_net'] for k in ('static','fraction90','payback'))
        data.append({**case,'mask':-mask,'results':outcomes})
    summary={rule:{k:sum(d['results'][rule][k] for d in data) for k in rec if k!='log'} for rule,rec in outcomes.items()}
    return dict(seed=seed(),duty=DUTY,fee=FEE,logKeys='reachable installed admitted receipts capex buyer escrow firm security fees_next last_funded active'.split(),
                totals=summary,paths=data)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    print(json.dumps(run(),separators=(',',':')))
