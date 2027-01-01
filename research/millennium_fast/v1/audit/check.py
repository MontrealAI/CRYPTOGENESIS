"""Read-only, second implementation. Integer stocks, disjoint serials and cost/review pipelines.
No JS execution or imports from the simulation. Python 3.11+.
"""
from collections import deque,Counter
import csv,gzip,io,json,math,hashlib,sys
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace as R
from math import comb

ROOT=Path(__file__).resolve().parent
D=ROOT.parent/'research'/'data'
C=ROOT.parent/'research'/'century'/'data'
PINS=json.loads((ROOT/'pins.json').read_bytes())['checks']
ACCOUNTS='frontier security ecosystem treasury founder buyer seller fees duty'.split()
A='plants compute energy materials rights review lanes knowledge orbit'.split()
COST=(150000,6000,7200,4800,2800,5000,2800000,0,14000)
MASS=(20,1,2,1,0,1,100,1000,14)
STR={'date','event','reason','technology'}
RAT={'agiRatio','asiRatio','asiWB','asiCalendar','risk'}
ATTR='collections opex capex accepted onchain attempts transactions disputed chainNet alphaNet net beneficiaryUSD participants ecosystem securityUSD verifications blocks rejected'.split()
def ceil(x,y):return -(-x//y)
def sha(data):return hashlib.sha256(data).hexdigest()
def close(a,b):return a is b or (a is not None and b is not None and math.isclose(a,b,rel_tol=2e-12,abs_tol=1e-26))

@lru_cache(None)
def risk(N,n,s):
    # Count unordered samples. Evaluate the tail by a recurrence in integer counts.
    if s==2:
        assert n==0
        return False,1.0
    assert 4<=n<=N and n%3==1
    m=max(1,N//10)+N//50+int(s!=0)*(N//20)
    q=1+2*n//3
    k=n-q+1
    assert 2*q-n>=k
    if m<k:return True,1200*s/10**10
    a=comb(N,n)
    e=b=comb(m,k)*comb(N-m,n-k)
    while k<min(m,n):
        b=b*(m-k)*(n-k)//((k+1)*(N-m-n+k+1))
        e+=b
        k+=1
    g=1200*(10**10*e+s*a)
    return g<=10**4*a, min(1,g/(a*10**10))

def network(r,owners,s,stores,lanes,t):
    n,q=r.n,r.q
    assert r.owners==owners and r.eligible==owners+owners//4 and r.registered==r.eligible+r.eligible//5
    assert q==(1+2*n//3 if n else 0) and r.signers==(q if r.blocks else 0)
    safe,bound=risk(owners,n,s)
    assert safe==r.safe and close(r.risk,bound)
    if t%1200==0:
        assert all(not risk(owners,j,s)[0] for j in range(4,n,3))
    due=2600*n+5700+owners*2+lanes*14000+3*ceil(stores,10**9)
    if t>=1200:
        assert r.riskCost==due
        due=ceil(due*r.scarcity,100)+r.renewalUSD+r.governanceUSD
    assert due==r.securityNeed and r.securityUSD==due*r.verified
    cert=81724+max(0,q-3)*27239
    def capacity(x):
        b=ceil(x,64)
        return ((128+n)*x<=6400000*r.lanes and 2*(x*64+b*(q+2))<=240000*r.lanes
                and (480+64*128)*x+b*cert<=9*10**9*r.lanes)
    if r.verified:
        assert safe and r.opening>=due
        assert capacity(r.txCap) and not capacity(r.txCap+1)
    else:
        assert r.txCap==r.admitted==r.award==r.stored==r.accepted==0
    assert r.submitted==ceil(r.want,64) and r.instructions==r.operations==r.onchain
    assert r.transactions==ceil(r.instructions,64)<=r.txCap and r.blocks==ceil(r.transactions,64)
    assert r.verifications==2*(r.instructions+r.blocks*(q+2))<=240000*r.lanes
    assert r.stored==480*r.transactions+128*r.instructions+cert*r.blocks<=9*10**9*r.lanes
    assert r.traffic==r.stored*(n+3) and r.stores==stores+r.stored
    return bound/1200 if r.verified else 0.

def accounting(r,prev,wallet,trail):
    assert r.first==prev.last+1 and r.last==prev.last+r.attempts
    assert r.refund==prev.escrow and r.opening==prev.cash and r.escrow==r.disputed*r.price
    assert r.buyers==prev.buyers+r.refund-r.collections-r.escrow>=0
    assert r.opportunity*r.rival==r.addressable and r.beneficiaryUSD==r.accepted*(r.rival-r.price)
    assert r.attempts*r.price<=r.budget<=prev.buyers+r.refund
    assert r.budget==min(prev.buyers+r.refund,r.opportunity*75000,r.customerFund if r.t>=1200 else 6*10**15)
    assert r.willing==min(r.human+r.ai+r.enterprise,r.budget//r.price)
    assert 0<=r.offered<=r.willing and r.want==r.offered*4//5 and r.outside==r.offered-r.want
    assert r.unitAtoms==1000 and r.feeAtoms==9
    slots=min(wallet[5]//1009,64*r.txCap)
    assert r.admitted==min(slots,r.want) and r.rejected==r.want-r.admitted
    assert r.carryIn==min(prev.backlog,r.want) and r.priorityServed==min(r.carryIn,r.admitted)
    assert r.backlog==min(r.rejected,ceil(r.want,3))
    assert r.attempts==r.outside+r.admitted and r.disputed==r.attempts-r.accepted>=0
    assert r.onchain==r.admitted*r.quality//10000 and r.offchain==r.outside*r.quality//10000
    assert r.accepted==r.onchain+r.offchain and r.collections==r.accepted*r.price
    assert r.opex==r.variable+r.securityUSD+r.restoreUSD<=r.opening and r.variable==r.attempts*r.cost
    assert r.margin==r.collections-r.opex
    assert r.ecosystem==max(0,r.margin)//20 and r.participants==max(0,r.margin)//10
    assert r.alphaOperating==r.margin-r.ecosystem-r.participants and 0<=r.capex<=r.allowance
    allowance=max(0,min(r.opening+r.alphaOperating-r.opex,85*r.alphaOperating//100))
    assert r.allowance==(allowance if r.t<1200 or r.permit else 0)
    assert r.alphaNet==r.alphaOperating-r.capex and r.cash==r.opening+r.alphaNet>=0
    assert r.net==r.alphaNet+r.ecosystem+r.participants and r.cum==prev.cum+r.net
    assigned=r.admitted*r.capex//r.attempts if r.attempts else r.capex
    assert r.chainNet==r.onchain*r.price-r.admitted*r.cost-r.securityUSD-r.restoreUSD-assigned
    assert r.net==r.chainNet+r.outsideNet
    assert r.annual==r.net+(prev.annual if r.t%12 else 0)
    assert r.ttm==sum(trail)+r.net
    assert r.agiNet==prev.agiNet+(r.net if r.phase==1 else 0)
    assert close(r.agiRatio,r.agiNet/15_000_000_000_000_000)
    assert close(r.asiRatio,r.ttm/128_000_000_000_000_000_000 if len(trail)==11 and all(p==2 for p in prev.phases) and r.phase==2 else None)
    assert close(r.asiWB,r.ttm/118_618_878_739_043_000_000 if r.asiRatio is not None else None)
    assert close(r.asiCalendar,r.asiRatio if r.t%12==11 else None)
    assert r.wip==prev.wip+r.capex-r.matured-(r.failedUSD or 0)>=0
    assert r.capbook==prev.capbook+r.matured
    assert r.award==min(wallet[1]//10**6,r.n+3)*10**6*r.verified
    new=[v+d for v,d in zip(wallet,[0,-r.award,0,0,0,-r.onchain*1009,r.onchain*1000,r.onchain*9,r.award])]
    assert new==[getattr(r,k+'Atoms') for k in ACCOUNTS] and sum(new)==10**18 and min(new)>=0
    return new

def inventory(r,prev,orders,origin,env,t):
    a=t-1200
    age=2027+t//12
    assert r.phase==origin.phase and r.frontier==origin.frontier
    assert r.batch==64 and r.qualified==int(r.release)+(prev.qualified or 0)
    assert r.epoch==(prev.epoch or 1)+int(r.renewalUSD>0 and r.verified)
    assert r.renewalUSD==5_000_000*int((prev.epoch or 1)<=a//1200)
    assert r.research==a*env.pace//(a+1800)
    assert r.qualified==r.knowledge-origin.knowledge and r.edition==origin.edition+r.qualified
    assert r.intelligence==r.knowledge+r.frontier and r.control==prev.control+int('succession-assumed' in r.event)
    assert r.kWhEach==ceil(100000,100+2*r.qualified)
    assert r.orbitW==1500*r.orbit and r.thermalW==8166*r.orbit
    assert r.orbit*1000<=28*24*r.orbitW//1000
    assert r.gridKWh==1000*r.grid and r.powerCap==(r.gridKWh+1000*r.orbit)*998//(1000*r.kWhEach)
    assert r.kWh==r.kWhEach*r.attempts+r.buildKWh<=r.gridKWh+1000*r.orbit
    assert r.kg==2*r.attempts+r.buildKg and r.buildKWh==20*r.buildKg
    ore=prev.oreLeft if t>1200 else env.ore
    assert r.oreLeft==ore-r.kg>=0
    assert 0<=r.buildKg<=r.factoryKg<=min(r.freight,r.robots)//10
    assert r.offered<=min(r.robots,r.freight,r.supply,r.plantCap,r.powerCap,r.rights,r.review,r.compute*r.intelligence//2)
    assert r.plantCap==10*r.plants and r.cost==ceil((r.effort+600)*r.scarcity,100)
    assert r.customerFund==(prev.buyers+prev.escrow)*env.willingness//4800==r.buyerForecast
    assert r.budget==min(r.customerFund,r.opportunity*75000,prev.buyers+prev.escrow)
    assert r.delegates==(r.available if r.verified and r.available>=3 else 0)
    assert r.permit==int(r.delegates>=3 and age not in (2517,2627,2628))
    if r.available<3 or not r.permit:
        assert r.capex==r.matured==r.release==0
        if r.gov:assert not r.accepted
    if age>=2287 and env.loss:assert not r.verified
    if r.recheck:assert r.order_knowledge==1 and r.research>3*(r.qualified)
    assert r.release==int('capability-proved' in r.event)
    assert r.order_knowledge==int(r.recheck!=0)
    if r.order_orbit:assert r.qualified and age>=2147
    stock=[getattr(prev,k) or 0 for k in A]
    delivered=failed=0
    if r.permit:
        while orders and orders[0][0]<=t:
            due,spend,rej,add=orders.pop(0)
            if rej:failed+=spend
            else:
                delivered+=spend
                stock=[u+v for u,v in zip(stock,add)]
    assert (delivered,failed)==(r.matured,r.failedUSD)
    if a>0 and not t%12:
        assert r.ageLoss==stock[2]//30 and r.retirement==stock[8]//40
        stock=[x-(0 if i==7 else x//(60 if i==6 else 40 if i==8 else 30)) for i,x in enumerate(stock)]
    assert stock==[getattr(r,k) for k in A]
    add=[getattr(r,'order_'+k) for k in A]
    assert min(add)>=0 and sum(x*y for x,y in zip(add,MASS))==r.buildKg
    quote=min(900000000+200*r.attempts,700000000+220*r.attempts,1200000000+185*r.attempts)
    assert sum(x*y for x,y in zip(add,COST))+quote*add[7]==r.capex
    for lo,hi,months in ((0,7,6),(7,8,180),(8,9,120)):
        if any(add[lo:hi]):
            item=[x if lo<=i<hi else 0 for i,x in enumerate(add)]
            spend=sum(x*y for x,y in zip(item,COST))+quote*item[7]
            orders.append((t+months,spend,lo==7 and r.recheck==2,item))
    orders.sort()
    assert sum(z[1] for z in orders)==r.wip

def trace(key,env,summary):
    prefix=getattr(env,'from',key)
    raw=gzip.decompress((D/(key+'.csv.gz')).read_bytes())
    original=gzip.decompress((C/(prefix+'.csv.gz')).read_bytes())
    assert sha(original)==PINS[prefix] and sha(raw)==summary['sha256']
    pre=original.splitlines()
    fields=len(pre[0].split(b','))
    for i,line in enumerate(io.BytesIO(raw)):
        if i>1200:break
        assert b','.join(line.split(b',',fields)[:fields])==pre[i]
    source=csv.reader(io.StringIO(raw.decode('utf-8')))
    names=next(source)
    assert len(set(names))==len(names)
    parse=[str if k in STR else float if k in RAT else int for k in names]
    prev=R(last=0,escrow=0,cash=10**9,buyers=6*10**15,backlog=0,annual=0,cum=0,agiNet=0,wip=0,capbook=0,stores=0,phases=[])
    wallet=[x*10**9 for x in [500000000,200000000,150000000,97800000,51200000,1000000,0,0,0]]
    owners=4
    totals=Counter()
    trips=[]
    trail=deque(maxlen=11)
    orders=[]
    outcomes={}
    totals['peakW']=0
    milestones={}
    burn=0
    spike=0
    failures=0
    for t,values in enumerate(source):
        try:
            assert len(names)==len(values)
            r=R(**{k:f(x) if x or f==str else None for k,f,x in zip(names,parse,values)})
            assert r.t==t and r.date==f'{2027+t//12}-{1+t%12:02d}'
            s=env.domains if t<1200 else r.stress
            if t>=1200:
                assert r.stress==(2 if 1920<=t<1923 else int(1920<=t<1956 or bool(env.domains)))
                inventory(r,prev,orders,origin,env,t)
                burn+=r.kWh
                failures+=r.failedUSD
            trips.append(network(r,owners,s,prev.stores,r.lanes if t<1200 else prev.lanes,t))
            if key=='fast' and t in (1200,3601,7500,11999):
                for field in ('cash','first','last','sellerAtoms','founderAtoms','securityAtoms','capbook','refund','escrow','feesAtoms','chainNet','admitted','onchain','ttm','participants','annual','wip','award','budget','collections','beneficiaryUSD','opex','disputed','alphaNet'):
                    q=R(**vars(r));setattr(q,field,getattr(q,field)+1)
                    try:accounting(q,prev,wallet,trail)
                    except AssertionError:totals['mutations']+=1
                    else:raise ValueError('Alteration missed: '+field)
                for field in ('stores','traffic','q','signers','safe','risk','txCap','stored','securityUSD','verifications','blocks','registered'):
                    q=R(**vars(r));setattr(q,field,getattr(q,field)+1)
                    try:network(q,owners,s,prev.stores,prev.lanes,t)
                    except AssertionError:totals['mutations']+=1
                    else:raise ValueError('Alteration missed: '+field)
            wallet=accounting(r,prev,wallet,trail)
            r.phases=(prev.phases+[r.phase])[-11:]
            trail.append(r.net)
            for k in ATTR:totals[k]+=getattr(r,k)
            assert r.cash+totals['opex']+totals['capex']+totals['participants']+totals['ecosystem']+r.buyers+r.escrow==6*10**15+10**9
            assert totals['net']==r.cum and totals['collections']==6*10**15-r.buyers-r.escrow
            if t==1199:origin=r
            delta=max(4,r.onchain//12)-owners
            owners+=delta//4 if delta>=0 else -((-delta)//20)
            totals['goodMonths']+=r.verified
            for metric,num in [('peakW',r.orbitW or 0),('peakN',r.n),('peakOwners',r.owners),('peakAccepted',r.accepted)]:
                totals[metric]=max(totals[metric],num)
            if r.orbitW and 'firstOrbit' not in outcomes:outcomes['firstOrbit']=r.date
            if r.accepted:outcomes['lastSale']=r.date
            if r.event or t in (1199,1200,3126,3601,3602,11999):
                milestones[t]=(r.accepted,r.verified,r.gov,r.available,r.event,r.cum,r.owners)
            prev=r
        except Exception as err:
            raise RuntimeError((key,t)) from err
    assert t==11999
    for k in (*ATTR,'goodMonths','peakW','peakN','peakOwners','peakAccepted'):
        assert int(summary[k])==totals[k],(key,k,summary[k],totals[k])
    for k in ('lastSale','firstOrbit'):assert summary[k]==outcomes.get(k,'')
    assert int(summary['cash'])==r.cash and int(summary['buyersAfterRefund'])==r.buyers+r.escrow
    assert int(summary['escrow'])==r.escrow and int(summary['wip'])==r.wip
    assert int(summary['ttm'])==r.ttm and int(summary['oreLeft'])==r.oreLeft and int(summary['qualified'])==r.qualified
    exposure=math.fsum(trips)
    assert close(float(summary['exposure']),exposure) and exposure<=1e-5
    return dict(months=t+1,prefix_sha256=sha(original),series_sha256=sha(raw),net=r.cum,net_on_chain=totals['chainNet'],
                after_refund=r.buyers+r.escrow,escrow_at_close=r.escrow,open_projects=r.wip,
                conditional_exposure=format(exposure,'.13g'),asset_recheck_losses=failures,
                post_century_kWh=burn,peak_orbit_W=totals['peakW'],detected_changes=totals['mutations']),milestones

def run():
    config=json.loads((D/'inputs.json').read_bytes())
    summary={r['key']:r for r in csv.DictReader((D/'summary.csv').open())}
    assert len(summary)==10 and set(summary)==set(config['scenarios'])
    evidence={}
    events={}
    for key,vals in config['scenarios'].items():
        evidence[key],events[key]=trace(key,R(**(config['base']|vals)),summary[key])
        print('PASS',key,evidence[key]['months'],flush=True)
    fast,loss=events['fast'],events['loss']
    assert fast[3120][0]==loss[3120][0]==0 and fast[3126][0]>0==loss[3126][0]
    assert fast[3600][2:4]==(1,1) and fast[3601][2:4]==(3,2) and fast[3602][2:4]==(3,3)
    assert 'fresh-vote' in fast[3602][4] and not fast[3601][0]
    assert all(events['empty'][k][0]==0 for k in events['empty'])
    assert fast[11999][5]>loss[11999][5]
    assert sum(r['months'] for r in evidence.values())==120000
    doc=json.dumps(evidence,indent=2,sort_keys=True)+'\n'
    if '--write' in sys.argv:(ROOT/'evidence.json').write_text(doc)
    else:assert (ROOT/'evidence.json').read_text()==doc
    print('PASS 120,000 transitions and',sum(x['detected_changes'] for x in evidence.values()),'isolated mutations')

if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    run()
