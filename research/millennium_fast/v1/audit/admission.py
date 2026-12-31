"""Recompute voluntary demand, authority and binding resource constraints, 2127–3026."""
import gzip, csv, json, sys, math
from pathlib import Path
from collections import Counter
from types import SimpleNamespace as R
ROOT=Path(__file__).resolve().parent
D=ROOT.parent/'research/data'
fields=('t opening quality opportunity rival price verified securityNeed securityUSD restoreUSD '
        'trust rejected want human ai enterprise willing budget offered plantCap owners gov available order_knowledge '
        'qualified safe recheck grid energy robots freight materials supply powerCap compute intelligence '
        'rights review cost effort scarcity oreLeft sample governanceUSD').split()
def audit(key,c):
    with gzip.open(D/(key+'.csv.gz'),'rt') as f:
        rec=csv.reader(f)
        header=next(rec)
        pos=[header.index(k) for k in fields]
        signature=header.index('event')
        bind=Counter()
        for t,cells in enumerate(rec):
            if t<1199:continue
            r=R(**dict(zip(fields,(int(cells[i] or 0) for i in pos))))
            if t==1199:
                first=r
                gov=r.gov
                prev=r
                operational=r.verified
                permits=0
                ore=c.ore
                restoration=not c.loss
                continue
            y=2027+t//12
            a=t-1200
            if t==3120:restoration=restoration and r.opening>=2000000
            withdrawal=3120<=t<3126 or t>=3120 and not restoration or c.pause and 720<=a%1200<840
            assert r.verified==int(not withdrawal and r.safe and r.opening>=r.securityNeed),(key,t)
            assert r.sample==(t+1 if r.verified else 0)
            assert r.restoreUSD==2000000*int(t==3120 and restoration)
            assert r.governanceUSD==300000*int(t==3600 and gov>=3)
            if t==3600 and gov>=3 and r.verified:gov-=2
            elif t>3600 and gov==1 and r.verified:gov=3
            assert gov==r.gov
            assert r.available==gov-int('roster-repaired' in cells[signature])
            trust=prev.trust+(70 if operational and prev.quality>9000 else -400)-600*prev.rejected//max(1,prev.want)
            assert r.trust==max(4000,min(9900,trust))
            operational=r.verified and (not gov or r.available>=3) and y not in (2517,2627,2628)
            assert r.quality==min(9950,first.quality+3*r.qualified)
            # Match documented binary64 price-curve rounding, independently test real-valued bounds.
            R0=first.rival
            assert r.rival==math.ceil((5000+(R0-5000)*900/(900+a))*100/100)
            assert r.price==r.rival-min(1000,r.rival//10)
            assert r.opportunity==math.floor(first.opportunity*(100+c.trend*a/(a+3200))*min(260,100+4*r.qualified)/10000)
            assert r.effort==math.ceil((3000+(first.cost-3000)*750/(750+a))*100/(100+7*r.qualified))
            assert r.scarcity==math.ceil(c.scarcity*(170 if 2447<=y<=2451 else 140 if 2727<=y<=2736 else 100)/100)
            agents=[r.opportunity*r.trust*w//10**6 if r.price<=r.rival+cap and r.quality>=floor else 0
                    for w,cap,floor in [(20,2000,8500),(35,-500,8800),(45,0,9200)]]
            assert agents==[r.human,r.ai,r.enterprise]
            assert r.willing==min(sum(agents),r.budget//r.price)
            assert r.grid==r.energy*(30 if 2727<=y<=2736 else 100)//100
            assert r.robots==r.plantCap*(30 if y==2207 else 103)//100
            assert r.supply==r.materials*(55 if 2447<=y<=2451 else 100)//100
            assert r.freight==r.materials*(20 if y==2447 else 60 if 2447<=y<=2451 else 110)//100
            caps=dict(demand=r.willing,plants=r.plantCap,compute=r.compute*r.intelligence//2,
                    energy=r.powerCap if not withdrawal else 0,feedstock=min(ore//2,r.supply),robotics=r.robots,
                    transport=r.freight,licensed=r.rights,review=r.review if operational else 0,
                    cash=(r.opening-r.securityUSD-r.restoreUSD)//r.cost)
            if r.price*r.quality//10000<=r.cost:caps['margin']=0
            assert min(caps.values())==r.offered,(key,t,caps)
            bind['outage' if withdrawal else 'risk' if not r.safe else 'security' if not r.verified else 'review_or_governance' if not operational else min(caps,key=caps.get)]+=1
            if r.order_knowledge:permits+=1
            assert r.recheck==(1+int(permits%5==0) if r.order_knowledge else 0)
            prev=r
            ore=r.oreLeft
    assert t==11999 and sum(bind.values())==10800
    return bind

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    config=json.loads((D/'inputs.json').read_bytes())
    table={key:audit(key,R(**(config['base']|c))) for key,c in config['scenarios'].items()}
    report=json.dumps(table,indent=2,sort_keys=True)+'\n'
    if '--write' in sys.argv:(ROOT/'binding.json').write_text(report)
    else:assert (ROOT/'binding.json').read_text()==report
    print('PASS 108,000 month-level eligibility and resource checks',table['fast'])
