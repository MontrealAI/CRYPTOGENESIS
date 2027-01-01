"""Second implementation of the accounting and admission checks.
Reads emitted data only, without invoking the JavaScript simulator. Python >=3.10.
"""
import argparse, csv, hashlib, io, json, math
from collections import Counter, deque
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace as Row

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data"
ATOMS = 10**9
BUYERS = 6_000_000_000_000_000
ACCOUNTS = "frontierAtoms securityAtoms ecosystemAtoms treasuryAtoms founderAtoms buyerAtoms sellerAtoms feesAtoms dutyAtoms".split()
STOCK = "plants compute energy materials rights review lanes knowledge".split()
COST = [150000,6000,7200,4800,2800,5000,2800000]
NUMERATORS = "addressable collections opex capex alphaNet ecosystem participants net chainNet outsideNet securityUSD instructions transactions blocks attempts accepted onchain disputed rejected verifications award stored traffic verified".split()
STRINGS = {"date","event","reason","technology"}
FRACTIONS = {"agiRatio","asiRatio","asiCalendar","asiWB","risk"}
def up(x,y):
    return -(-x//y)
def need(ok, reason):
    if not ok:
        raise ValueError(reason)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def close(a,b):
    return a is b or (a is not None and b is not None and math.isclose(a,b,rel_tol=1e-13,abs_tol=1e-27))
def read(blob):
    source = csv.reader(io.StringIO(blob.decode('utf8')))
    names = next(source)
    need(len(set(names))==len(names), "duplicate field")
    converter = [str if k in STRINGS else float if k in FRACTIONS else int for k in names]
    for line in source:
        need(len(line)==len(names), "ragged data")
        yield Row(**{k:fn(x) if x or fn is str else None for k, fn, x in zip(names, converter, line)})

@lru_cache(maxsize=None)
def committee(N,n,stress):
    # Exact finite-population tail, independent of the JS point-mass recurrence.
    if n < 4:
        return False, 1.
    bad = min(N,max(1,N//10)+N//50+(N//20 if stress else 0))
    lo = up(n,3)
    if n==N:
        total, unsafe = 1, int(bad>=lo)
    else:
        total = math.comb(N,n)
        hi = min(n,bad)
        lo = max(lo,n-(N-bad))
        # Integer recurrence descending from the extreme term.
        v = math.comb(bad,hi)*math.comb(N-bad,n-hi)
        unsafe = 0
        for j in range(hi,lo-1,-1):
            unsafe += v
            v = v*j*(N-bad-n+j)//((bad-j+1)*(n-j+1))
    # Exposure per election is the hypergeometric tail plus the shared shock.
    num = 1200*(unsafe*10**10+[0,1,10_000][stress]*total)
    den = 10**10*total
    return num*10**6<=den, min(1.,num/den)

def network(r, c, t, owners, opening, archive):
    stress=2 if c.failure=='corruption' and 40<=t<52 else c.stress
    n, q, size = r.n, r.q, c.batch*c.clear
    need(owners==r.owners and 0<=n<=owners and q==(2*n//3+1 if n else 0),'committee or quorum')
    need(r.eligible==owners+owners//4 and r.registered==r.eligible+r.eligible//5,'enrollment')
    if c.mode=='fixed49':
        need(n==min(49,owners),'fixed size')
    if c.mode=='all':
        need(n==owners,'all seats')
    safe,bound=committee(owners,n,stress)
    need(safe==r.safe and close(r.risk,bound),'risk envelope')
    need(r.signers==(q if r.blocks else 0),'signer threshold')
    cert=81724+max(0,q-3)*27239
    capacity=up((2600*n+5700+2*owners+14000*r.lanes+3*up(archive,10**9))*c.securityCost,100)
    outage = c.crisis and t==480 or c.failure=='loss' and t>=480 or c.failure=='power' and 40<=t<52
    available = safe and not outage and not(c.failure=='security' and 40<=t<52) and opening>=capacity
    need(r.verified==available and r.securityNeed==capacity and r.securityUSD==available*capacity,'security eligibility')
    need(r.restoreUSD==(min(2_000_000,opening) if c.crisis and t==480 else 0),'restoration funding')
    # Direct inequality at the reported frontier and the next integer.
    def feasible(T):
        groups=up(T,64)
        return T*(128+n)<=r.lanes*6400000 and 2*(T*size+groups*(q+2))<=r.lanes*240000 and T*(480+128*size)+groups*cert<=r.lanes*9_000_000_000
    if available:
        need(feasible(r.txCap) and not feasible(r.txCap+1),'non-maximal transaction frontier')
    else:
        need(r.txCap==r.signers==r.instructions==r.attempts==r.award==0,'unavailable service')
    need(r.instructions==r.onchain and r.operations==up(r.onchain,c.clear) and r.transactions==up(r.operations,c.batch) <= r.txCap and r.blocks==up(r.transactions,64),'batch shape')
    need(r.stored==480*r.transactions+128*r.onchain+cert*r.blocks<=r.lanes*9_000_000_000,'storage limit')
    need(r.stores==archive+r.stored and r.traffic==r.stored*(n+3),'archive or traffic')
    need(r.verifications==2*(r.onchain+r.blocks*(q+2))<=240000*r.lanes,'verification limit')
    return available and not(c.failure=='verifier' and 40<=t<52) and not(c.pause and 24<=t<108)

def demand(r,c,t,free,trust):
    need(r.trust==trust and r.price==min(94000,r.rival-1000)*c.price//100,'quote or trust')
    need(r.addressable==r.opportunity*r.rival and r.budget==min(free,r.opportunity*75000),'opportunity budget')
    for count,pct,premium,bar in zip((r.human,r.ai,r.enterprise),(20,35,45),(2000,-500,0),(8500,8800,9200)):
        expected=r.opportunity*pct*trust//1_000_000 if r.price<=r.rival+premium and r.quality>=bar else 0
        need(count==expected,'outside option')
    need(r.willing==min(r.human+r.ai+r.enterprise,r.budget//max(1,r.price)),'voluntary demand')

def audit(rows,c,require_complete=True):
    cash,free,liability=c.capital, BUYERS, 0
    protected=[500_000_000,200_000_000,150_000_000,97_800_000,52_200_000-c.wallet,c.wallet,0,0,0]
    ledger=[x*ATOMS for x in protected]
    stock=[100,1200,1250,1220,1200,1100,1,0]
    history=[]
    totals=Counter()
    trust, owners, archive, backlog, edition = 9800,4,0,0,1
    next_id, agi, calendar, book, peak, seats, lost_growth = 1,0,0,0,0,0,0
    trailing=deque(maxlen=12)
    chain=bytes(32)
    serials=[]
    checkpoints={}
    t=-1
    for t,r in enumerate(rows):
      try:
        need(r.t==t and r.date==f'{2027+t//12}-{t%12+1:02d}' and r.phase==int(t>=c.agi)+int(t>=c.asi),'clock')
        need(r.opening==cash and r.refund==liability and min(free,cash,liability)>=0,'opening or refund')
        free+=liability
        lagged=history[t-c.lag] if t>=c.lag else (0,[0]*8)
        book+=lagged[0]
        stock=[a+b for a,b in zip(stock,lagged[1])]
        need(r.matured==lagged[0] and r.capbook==book and stock==[getattr(r,x) for x in STOCK],'commissioning')
        need(r.intelligence==r.knowledge+r.frontier and r.cost==max(12000,54000-39000*(r.intelligence-1)//(r.intelligence+4)),'productive cost')
        demand(r,c,t,free,trust)
        service=network(r,c,t,owners,cash,archive)
        archive=r.stores
        peak=max(peak,r.owners)
        seats=max(seats,r.n)
        need(0<=r.available<=r.gov and r.gov in [0,2,3,4],'decision capacity')
        if r.edition!=edition:
            need(r.edition==edition+1 and r.verified and r.available>=3 and r.knowledge>=5*edition,'upgrade authority')
            edition=r.edition
        overhead=r.securityUSD+r.restoreUSD
        feasible=min(r.willing,10*r.plants,r.compute*r.intelligence//2,r.energy*c.power//100,r.materials,r.rights,r.review,(cash-overhead)//r.cost)
        if not service or r.price*r.quality//10000<=r.cost or c.failure=='rights' and 40<=t<52:
            feasible=0
        need(r.offered==feasible and r.want==feasible*4//5 and r.outside==feasible-r.want,'resources')
        need(r.feeAtoms==c.fee and r.unitAtoms==1000,'atom terms')
        slots=min(ledger[5]//(1000+c.fee), r.txCap*c.batch*c.clear)
        need(r.admitted==min(r.want,slots) and r.rejected==r.want-r.admitted and r.submitted==up(r.want,c.batch*c.clear),'admission')
        need(r.carryIn==min(backlog,r.want) and r.priorityServed==min(r.carryIn,r.admitted) and r.backlog==min(r.rejected,up(r.want,3)),'queue')
        backlog=r.backlog
        need(r.attempts==r.admitted+r.outside and r.attempts*r.price<=r.budget,'overcommitment')
        need(r.onchain==r.admitted*r.quality//10000 and r.offchain==r.outside*r.quality//10000,'acceptance')
        need(r.accepted==r.onchain+r.offchain and r.disputed==r.attempts-r.accepted,'claims')
        # Canonical half-open ranges. No loop over synthetic customers is needed.
        a=next_id
        b=a+r.onchain
        d=a+r.admitted
        e=d+r.offchain
        f=a+r.attempts
        need(a<=b<=d<=e<=f and r.first==a and r.last==f-1,'serial collision or gap')
        next_id=f
        evidence=(r.date,a,b,d,e,f,r.price,r.quality,r.feeAtoms,r.verified,r.q,r.blocks)
        chain=hashlib.sha256(chain+json.dumps(evidence,separators=(',',':')).encode()).digest()
        serials.append((r.date,a,b,d,e,f,chain.hex()))
        # Reconstruct allocations and aggregate monetary authority.
        duty=min(ledger[1]//10**6,r.n+3)*10**6 if r.verified else 0
        need(r.award==duty,'unearned duty')
        ledger[1]-=duty
        ledger[8]+=duty
        ledger[5]-=(b-a)*(1000+c.fee)
        ledger[6]+=(b-a)*1000
        ledger[7]+=(b-a)*c.fee
        need(min(ledger)>=0 and sum(ledger)==10**18 and ledger==[getattr(r,x) for x in ACCOUNTS],'ownership or atoms')
        # The customer pays before any work proceeds. The residual is held until next month.
        free-=(f-a)*r.price
        receipt=(b-a+e-d)*r.price
        liability=(d-b+f-e)*r.price
        need(free==r.buyers>=0 and r.collections==receipt and r.escrow==liability,'buyer ledger')
        need(r.variable==(f-a)*r.cost and r.opex==r.variable+overhead<=cash,'working capital')
        margin=receipt-r.opex
        need(r.margin==margin and r.ecosystem==max(0,margin)//20 and r.participants==max(0,margin)//10,'allocation')
        cash+=margin-r.participants-r.ecosystem
        need(r.alphaOperating==margin-r.ecosystem-r.participants,'retention')
        room=max(0,min(cash-(0 if c.rule=='fixed' else r.opex),r.alphaOperating*(65 if c.rule=='fixed' else c.reinvest)//100))
        need(0<=r.capex<=r.allowance==room,'funded capital')
        order=[getattr(r,'order_'+x) for x in STOCK]
        bid=min(800000000,1000000+(f-a)*150)
        bids={'acquire':up(bid*(96 if t%3==0 else 108),100),'partner':up(bid*(91 if t%7==2 else 116),100),'invent':bid}
        if order[-1]:
            need(c.science and order[-1]==1 and bids.get(r.technology)==min(bids.values()),'research selection')
        else:
            need(r.technology=='hold','unfunded technology')
        need(min(order)>=0 and r.capex==sum(x*y for x,y in zip(order,COST+[min(bids.values())])),'capital invoice')
        history.append((r.capex,order))
        cash-=r.capex
        need(r.cash==cash>=0 and r.net==margin-r.capex and r.alphaNet==r.alphaOperating-r.capex,'available cash')
        cost_share=r.capex*r.admitted//r.attempts if r.attempts else r.capex
        need(r.chainNet==(b-a)*r.price-r.admitted*r.cost-overhead-cost_share and r.outsideNet==r.net-r.chainNet,'channel economics')
        totals.update({k:getattr(r,k) for k in NUMERATORS})
        need(totals['capex']==r.wip+book and r.wip>=0,'work in progress')
        need(totals['net']==r.cum==cash-c.capital+totals['participants']+totals['ecosystem'],'distribution closure')
        need(BUYERS+c.capital==free+liability+cash+sum(totals[k] for k in ('opex','capex','ecosystem','participants')),'USD conservation')
        agi+=r.net if r.phase==1 else 0
        calendar=(calendar if t%12 else 0)+r.net
        trailing.append(r.net)
        flow=sum(trailing)
        need((r.agiNet,r.annual,r.ttm)==(agi,calendar,flow),'reference windows')
        need(close(r.agiRatio,agi/(15*10**15)) and close(r.asiRatio,flow/(128*10**18) if t>=c.asi+11 else None),'capture')
        need(close(r.asiWB,flow/(118618878739043*10**6) if t>=c.asi+11 else None),'GDP sensitivity')
        need(close(r.asiCalendar,calendar/(128*10**18) if t%12==11 and t>=c.asi+11 else None),'calendar')
        trust=max(4000,min(9900,trust+(70 if service and r.quality>9000 else -400)-600*r.rejected//max(1,r.want)))
        diff=max(4,r.onchain//12)-owners
        owners+=diff//4 if diff>0 else -((-diff)//20)
        if t in [0,5,6,23,24,35,36,39,40,51,52,120,407,479,480,481,599,600,601,602,1199]:
            checkpoints[t]=r
      except ValueError as err:
        raise ValueError(f'month {t} / {err}') from None
    if require_complete:
        need(t==1199 and r.wip==0,'horizon or unfinished orders')
    # January 2127 boundary: no sale, service, transfer, duty, investment or issuance.
    closing = free+liability
    need(closing==BUYERS-totals['collections'] and next_id==totals['attempts']+1,'final refund balance or serials')
    totals.update(cash=cash,escrow=liability,agiNet=agi,peakOwners=peak,peakN=seats)
    return totals,serials,checkpoints,(liability,closing,0,cash,chain.hex())

def as_csv(header, rows):
    s=io.StringIO()
    w=csv.writer(s,lineterminator='\n')
    w.writerow(header.split())
    w.writerows(rows)
    return s.getvalue().encode()

def run():
    setup=json.loads((DATA/'inputs.json').read_bytes())
    score=list(csv.DictReader((DATA/'scorecard.csv').read_text().splitlines()))
    need(list(setup['cases'])==[r['key'] for r in score],'scenario coverage')
    results={}
    marks={}
    closeout=[]
    artifacts={}
    mismatches={}
    for item in score:
        key=item['key']
        c=Row(**(setup['base']|setup['cases'][key]))
        blob=(DATA/(key+'.csv')).read_bytes()
        need(digest(blob)==item['sha256'],key+' input digest')
        try:
            totals,serials,pts,end=audit(read(blob),c)
        except ValueError as err:
            raise ValueError(key+' '+str(err)) from None
        for k,v in totals.items():
            need(int(item[k])==v,key+' total '+k)
        need(close(float(item['asiRatio']) if item['asiRatio'] else None,pts[1199].asiRatio),'summary flow')
        closeout.append((key,'2127-01',*end))
        results[key]=totals
        marks[key]=pts
        if key=='fast':
            artifacts['ranges.csv']=as_csv('month a b d e f commitment',serials)
            for field in ['first','admitted','onchain','offchain','disputed','buyerAtoms','sellerAtoms','feesAtoms','treasuryAtoms','securityAtoms','founderAtoms','award','cash','refund','escrow','chainNet','capex','matured','verifications','txCap','q','safe','edition','agiNet']:
                altered=Row(**vars(pts[0]))
                setattr(altered,field,getattr(altered,field)+1)
                try:
                    audit([altered],c,False)
                except ValueError as rejection:
                    mismatches[field]=str(rejection)
                else:
                    raise ValueError('undetected altered field '+field)
    artifacts['boundary.csv']=as_csv('scenario month escrow_refund_USD buyers_after_USD liability_USD alpha_cash_USD range_tip',closeout)
    f=marks['fast']
    for key in ['security','blackout','corruption','rights','verifier']:
        p=marks[key]
        need(vars(p[39])==vars(f[39]) and p[40].accepted==p[51].accepted==0 and 0<f[40].accepted,'shock '+key)
        need(p[52].owners<f[52].owners and p[52].cash<f[52].cash and p[52].accepted>0,'post-shock '+key)
        need(p[1199].cum<f[1199].cum,'shock outcome '+key)
    need(results['empty']['collections']==results['empty']['transactions']==0 and results['empty']['net']<0,'zero demand')
    need(results['low']['blocks']<results['fast']['blocks'] and results['low']['peakOwners']<results['fast']['peakOwners'],'demand to enrollment')
    need(marks['delay'][5].matured==0<f[5].matured and results['delay']['collections']<results['fast']['collections'],'commission delay')
    need(results['noResearch']['collections']<results['fast']['collections'] and marks['noResearch'][1199].knowledge==0,'knowledge impact')
    need(results['unbatched']['transactions']>results['fast']['transactions']>results['net']['transactions'],'batch effects')
    need(results['fixed49']['verified']<results['fast']['verified'] and results['fixed49']['net']<results['fast']['net'],'risk stop')
    need(results['zeroFee']['net']==results['fast']['net'] and marks['zeroFee'][1199].feesAtoms==0,'fee neutrality')
    need(f[480].accepted==0 and f[481].accepted>0 and marks['noRecovery'][481].accepted==marks['noRecovery'][1199].accepted==0,'site recovery')
    need(f[600].gov==2 and f[601].gov==3 and f[601].available==2 and f[602].available==3 and 'fresh-vote' in f[602].event,'vacancy versus presence')
    need(results['depleted']['rejected']>results['fast']['rejected'] and results['depleted']['net']<results['fast']['net'],'token funding')
    need(results['price']['net']<results['fast']['net'] and marks['price'][1199].accepted==0,'price compression')
    changes=[]
    for key,T in results.items():
        changes.append((key,)+tuple(T[k]-results['fast'][k] for k in ['net','collections','onchain','blocks','peakOwners','securityUSD','capex','verified']))
    artifacts['interventions.csv']=as_csv('scenario delta_net_USD delta_collections_USD delta_settled delta_blocks delta_peak_owners delta_security_USD delta_capex_USD delta_verified_months',changes)
    report={'scope':'CSV replay of aggregate authorization, capacity and accounting. No native identities or signatures inferred.',
            'verdict':'PASS', 'scenarios':len(results), 'monthly_rows':len(results)*1200,
            'rejected_mutations':mismatches,
            'model_sha256':digest((ROOT.parent/'model.js').read_bytes()),
            'policy_sha256':digest((ROOT.parent/'games/policy.js').read_bytes()),
            'inputs_sha256':digest((DATA/'inputs.json').read_bytes()),
            'scorecard_sha256':digest((DATA/'scorecard.csv').read_bytes()),
            'schedules_sha256':{k:digest(v) for k,v in artifacts.items()}}
    artifacts['coupling.json']=(json.dumps(report,indent=2)+'\n').encode()
    return artifacts

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,help='A new directory for regenerated evidence. Defaults to comparison with the preserved results.')
    args=p.parse_args()
    output=run()
    if args.out:
        args.out.mkdir()
    for name,content in output.items():
        if args.out:
            (args.out/name).write_bytes(content)
        else:
            need((ROOT/name).read_bytes()==content,'saved result mismatch '+name)
    print(output['coupling.json'].decode(),end='')
