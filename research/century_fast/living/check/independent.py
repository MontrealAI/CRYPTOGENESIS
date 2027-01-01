"""Read-only independent checks of the distributed economic observations.

Run python3 -IB independent.py [data] [--legacy DIR] [--fast FILE]
with Python 3.11+ and Node 18+. JSON is emitted on stdout. No network.
Use --legacy with the older appendix constrained/ directory to independently
confirm each prior 1,200-month series from its raw records.
All monthly exports are required. Earlier checks used four full monthly archives plus 32 prefixes. Original controlled columns are
also compared against pinned predecessor digests in both modes. --fast
optionally verifies the actual v1 FAST file. The verifier never signs, loads
private identities, or treats a hash as a cryptographic signature.
"""
from collections import deque
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import argparse, csv, gzip, json, math, subprocess

HERE=Path(__file__).resolve().parent
GEN=6_000_000_000_000_000
YEAR='accepted collections capex opex alphaNet net onchain instructions blocks securityUSD evidenceUSD verified addressable'.split()
END='cum cash owners n escrow buyers knowledge'.split()
BPS='costBps energyBps computeBps demandBps qualityBps reviewBps rightsBps materialsBps priceBps'.split()
ADDED=('active deferred started evidenceUSD setupPaid lag agiMonth asiMonth '.split()+BPS+
       'energySlots computeSlots reviewSlots rightsSlots materialSlots frameBlocked oversized riskBound activeMonths buyerAffordable'.split())
ASSETS=dict(plants=100,compute=1200,energy=1250,materials=1220,rights=1200,review=1100,lanes=1,knowledge=0)
ATOM='frontierAtoms securityAtoms ecosystemAtoms treasuryAtoms founderAtoms buyerAtoms sellerAtoms feesAtoms dutyAtoms'.split()
RAW={'fast-v1','fast-power','fast-overlap','fast-measured'}
# Source snapshots from the immutable v1 scorecard and paired disclosure wire.csv.
WIRE='cd42536735280058c00407e8bc56ff2ddd8ca1fa3bb14afc42488f267d47d145'
LOCK={
 "abundant-monthly": "29731f41788246bef419eea85c7b4789f067c8aae897f1539992ccab0915c4c2",
 "all-monthly": "4a267ddcf2b27d613a8c9bafcec04bc0e423b28f53be9c020b9097ea568d0780",
 "blackout-monthly": "12f81fd1705cc29e246bcc6d0730f1e13e92d538ce8cdf78fdb4507b059dc03c",
 "correlated-monthly": "d46bf30034361eb53413b5fc4eda4490a6e98a8256edf6c1358eabbae960c48d",
 "corruption-monthly": "e567b1619e97d4e51c4e8c451e2e3777922e3c1d5652055559826e922c059033",
 "decline-monthly": "ccf4c7a1e30d2b457fa1262bcce24629edc3fb2fd7389041490ff3cb0e73bf47",
 "delay-monthly": "2c018ca37e06a028a3277fc71555fbe2de4c44b24149336c058e1479cfc4b24b",
 "depleted-monthly": "826ba8332020be094c685d01dc2715b227797a2f639b9e70c867b04321cbc255",
 "earlier-monthly": "5919bd9e2ec1640ec005fd72dd35f8189475573dc324c9b783759556f4abcc55",
 "empty-monthly": "956ef5c4b8ce7a268e75897ee83d0054c11754b8318af8e53f7cb105efe65433",
 "fast-monthly": "cd7665db1d7759e7c90f4b217daffc79d9681aac88f814d38433f951f3e8de67",
 "fast-persistent": "25104698ec321a9e721a6d4338ed99348d7ca68e13696861e08abfdbd2b69310",
 "fast-v1": "cd4dce7ea32d4b851cf07127d1f68946b98b7d0b26cf7a405c3f1e9dbf335b8f",
 "fixed49-monthly": "2a41fb4335be52da130c5f485cdec12068845547b2f807ad5a22cd4dad421a25",
 "fixed65-monthly": "12cdd61603489f21e9f480a3d322582435307cda48b38e88cca5c8285bdf9f1e",
 "flat-monthly": "609155c1b8d12366c197e5b8d4746b50c64f89187013d940de5f78e39eb58c1a",
 "interrupted-monthly": "6bfa1ef1f81d70c425f9b99d410f618eca2e48d9a5da3fd2d244405a38077699",
 "low-monthly": "359e3ddf550560c8a55d0988adb5fd274d37c9c7f67829138da8b6943d70cbd9",
 "net-monthly": "7af243f0c316c72b9cc12e48a5bfb0ad6d86383c36d16119282be66d3488df6d",
 "noASI-monthly": "c3129562714f936ddcac2d0a2cb0cfbf6ef14750ee8eb54e6f41243544b15a9c",
 "noBuild-monthly": "3d3e253f9f33533d6cbb948b7d23323c82010762266233c2074411480edfa776",
 "noCrisis-monthly": "b1bb02adeba71b781144c351f4d176bb2008ea4801023bd33f48268232a411ea",
 "noRecovery-monthly": "b3f681b8f16c771208dbe390fbbf27ff61b89e1bf5ca317f61fbe6953481d3fa",
 "noResearch-monthly": "19c55b6f4d0af3ecd5a2a679c64122b29fd0cbbea567cdd2e803e1dedca0ec32",
 "price-monthly": "256d484b01f076358382051f02185106a5d100455e9963a3be2095d4365e2114",
 "rights-monthly": "7dc5bbbb0731f7eb1d9d7320245a02c83c067c0aff934e6ea078561438af685c",
 "security-monthly": "08cc2edf914e46c4bb431a4e04e0d3248d477244ea646de189b668ee87ce0b44",
 "slow-monthly": "61b0680e57544cf37a26bae86b9b51ca6090be7eace4a2e4b23bf5631d82eafc",
 "unbatched-monthly": "c5de26dab3ffc87929dc23978a8b55c9397810f7e15b33925975a3265dfc02bc",
 "verifier-monthly": "6112e99b1bea14194b787d8cf89ea2d6fba12386e1d932e1d0e62fd828c41c9d",
 "zeroFee-monthly": "6a2d57d230f4f732466f9bba882f54f8d1a610ded59e83480cbe943c2a91f600"
}
BASE={'agi': 6, 'asi': 36, 'demand': 100, 'price': 100, 'lag': 5, 'batch': 64, 'clear': 1, 'fee': 9, 'wallet': 1000000, 'mode': 'adaptive', 'stress': 0, 'tail': 'renew', 'failure': 'none', 'pause': 0, 'crisis': 1, 'reinvest': 85, 'science': 1, 'rule': 'target', 'seed': 0, 'power': 100, 'quality': 100, 'securityCost': 100, 'capital': 1000000000}
CASES={'fast': {}, 'earlier': {'agi': 1, 'asi': 14}, 'slow': {'agi': 72, 'asi': 228}, 'interrupted': {'pause': 1}, 'noASI': {'asi': 12000}, 'low': {'demand': 8}, 'empty': {'demand': 0}, 'price': {'price': 45}, 'delay': {'lag': 24}, 'verifier': {'failure': 'verifier'}, 'security': {'failure': 'security'}, 'corruption': {'failure': 'corruption'}, 'blackout': {'failure': 'power'}, 'rights': {'failure': 'rights'}, 'depleted': {'wallet': 100}, 'correlated': {'stress': 1}, 'unbatched': {'batch': 1}, 'net': {'clear': 2}, 'fixed49': {'mode': 'fixed49'}, 'all': {'mode': 'all'}, 'flat': {'tail': 'flat'}, 'decline': {'tail': 'decline'}, 'abundant': {'tail': 'abundant'}, 'zeroFee': {'fee': 0}, 'fixed65': {'rule': 'fixed'}, 'noBuild': {'reinvest': 0}, 'noResearch': {'science': 0}, 'noRecovery': {'failure': 'loss'}, 'noCrisis': {'crisis': 0}}
PROFILES=('measured','v1','screen','slight','overlap','power','failure','lab')
def up(n,d): return -(-n//d)
def frame(q):
    # Sum the encoded map entries, each of which carries a decimal label.
    return 1+27240*q+sum(len(str(i)) for i in range(1,min(77,q)+1))
def equal(a,b):
    if a!=b: raise ValueError(f'expected {b!r}, observed {a!r}')
def close(a,b):
    if not math.isclose(float(a),float(b),rel_tol=3e-12):
        raise ValueError(f'expected {b!r}, observed {a!r}')
def number_js(x):
    if int(x)==x:return str(int(x))
    s=repr(x)
    if 'e' not in s:return s
    m,e=s.split('e');e=int(e)
    if e < -6:return m+'e'+str(e)
    if -6<=e<0:return '0.'+'0'*(-1-e)+m.replace('.','')
    return s

def validate_pair(p):
    profile=p['profile'];k=p['key']
    equal(p['name'],k+'-'+profile)
    f={'failure':'persistent','v1':'v1','screen':'v1'}.get(profile,'monthly')
    c=BASE|CASES[k]|dict(track=1,frame=f)
    equal(p['config'],c)
    equal(p['shared'],1200)
    fx=[]
    if profile in ('slight','overlap','power','lab'):
        s={'slight':1,'lab':10}.get(profile,50)
        duration=101000-s*205
        fx.append(dict(id='ELSA-transfer-assumed',start=0,months=36,setupUSD=500000,monthlyUSD=20000,
           computeBps=10**9//duration,agiDelta=up(6*duration,10**5)-6,asiDelta=up(36*duration,10**5)-36))
        if profile=='power':fx.append(dict(id='physical-delay-assumed',start=0,months=36,lagDelta=4,energyBps=7000,materialsBps=8500))
    equal(p['effects'],fx)
    equal(len(bytes.fromhex(p['full'])),32)
    equal(len(bytes.fromhex(p['short'])),32)
    return c

def predecessor(p):
    if p['effects']:return None
    return p['key']+'-'+p['config']['frame']

def tracked(path,c):
    """Append observation columns to a predecessor CSV, preserving every prior byte."""
    with gzip.open(path,'rt',encoding='ascii',newline='') as old:
        hdr=old.readline().rstrip('\n')
        yield (hdr+','+','.join(ADDED)+'\n').encode()
        keys=hdr.split(',')
        risk=0.;active=0;oversize_seen=False
        for raw in old:
            row=dict(zip(keys,raw.rstrip('\n').split(','),strict=True))
            n=lambda k:int(row[k])
            t=n('t')
            large=frame(n('q'))>2097152
            oversize_seen|=large
            blocked=oversize_seen if c['frame']=='persistent' else large
            if n('verified'):
                active+=1;risk+=float(row['risk'])/1200
            fault=40<=t<52 and c['failure']
            stopped=(t==480 and c['crisis']) or (t>=480 and c['failure']=='loss') or fault=='power'
            assess=n('verified') and fault!='verifier' and not(c['pause'] and 24<=t<108)
            extra=['','','',0,0,c['lag'],c['agi'],c['asi']]+[10000]*len(BPS)+[
                0 if stopped else n('energy')*c['power']//100,n('compute')*n('intelligence')//2,
                n('review') if assess else 0,0 if fault=='rights' else n('rights'),n('materials'),
                int(blocked),int(large),number_js(risk),active,n('buyers')//max(1,n('price'))]
            yield (raw.rstrip('\n')+','+','.join(map(str,extra))+'\n').encode()

def node(p):
    # Isolated untrusted monthly proposals. Every economic assertion below is independent.
    code="""const {runLong,csv}=require('../long.js');
const [c,e]=JSON.parse(process.argv[1]);
process.stdout.write(csv(runLong(c,e,1200)));"""
    arg=json.dumps([p['config'],p['effects']],separators=(',',':'))
    with subprocess.Popen(['node','--max-old-space-size=128','-e',code,arg],stdout=subprocess.PIPE,cwd=HERE) as task:
        yield from task.stdout
        equal(task.wait(),0)
def lines(d,p,legacy):
    if p['name'] in RAW:
        with gzip.open(d/(p['name']+'.csv.gz'),'rb') as f:yield from f
    elif p['profile']=='screen':
        with gzip.open(d/'fast-v1.csv.gz','rb') as f:
            for _ in range(1201):yield next(f)
    elif legacy and predecessor(p):
        yield from tracked(legacy/(predecessor(p)+'.csv.gz'),p['config'])
    else:
        yield from node(p)

@lru_cache(maxsize=4096)
def risk_at(N,n,s):
    # Independent exact hypergeometric subset counts for the reported roster.
    if s==2:
        equal(n,0)
        return 1.
    K=max(1,N//10)+N//50+s*(N//20)
    a=up(n,3)
    total=0
    if a<=K:
        term=math.comb(K,a)*math.comb(N-K,n-a)
        total=term
        for j in range(a,min(n,K)):
            term=term*(K-j)*(n-j)//((j+1)*(N-K-n+j+1))
            total+=term
    return min(1.,1200*((total/math.comb(N,n) if total else 0)+s*1e-10))

def flags(c,t):
    shock=40<=t<52 and c['failure']
    loss=c['crisis'] and t==480
    outage=loss or (c['failure']=='loss' and t>=480) or shock=='power'
    return shock,loss,outage

def monthly(d,p,legacy):
    c=p['config'];fx=p['effects']
    stream=lines(d,p,legacy)
    header=next(stream)
    fields=header.decode().rstrip('\n').split(',')
    equal(fields[-len(ADDED):],ADDED)
    assert len(set(fields))==len(fields)
    prefix=sha256(header);full=sha256(header)
    original=sha256((','.join(fields[:-len(ADDED)])+'\n').encode())
    assets=ASSETS.copy()
    cash=c['capital'];buyers=GEN
    treasury=200000000*10**9
    wallet=c['wallet']*10**9
    atoms=[500000000*10**9,treasury,150000000*10**9,97800000*10**9,52200000*10**9-wallet,wallet,0,0,0]
    totals=dict.fromkeys(YEAR,0)
    origin=1;owners=4;trust=9800;annual=[];pending={}
    escrow=stored=risk=service=book=backlog=wip=agiNet=net=cost_all=redistributed=0
    gov=0;control=edition=1;vacant=False;repaired=-1
    last=deque(maxlen=12)
    seen=False;firstStop=firstBlocked=lastAccepted=None
    start=c['agi']+(fx[0]['agiDelta'] if fx else 0)
    high=c['asi']+(fx[0]['asiDelta'] if fx else 0)
    text=set('date event reason technology active deferred started risk riskBound agiRatio asiRatio asiWB asiCalendar'.split())
    try:
        for t,line in enumerate(stream):
            if t<1200:
                prefix.update(line)
                original.update(line.rsplit(b',',len(ADDED))[0]+b'\n')
            full.update(line)
            v={k:(x if k in text else int(x)) for k,x in zip(fields,line.decode().rstrip('\n').split(','),strict=True)}
            def test(**pairs):
                for k,w in pairs.items():
                    if v[k]!=w:raise ValueError(f'{k} observed {v[k]!r}, expected {w!r}')
            date=f'{2027+t//12}-{t%12+1:02d}'
            test(date=date,t=t,opening=cash,refund=escrow,owners=owners,trust=trust,agiMonth=start,asiMonth=high)
            if t%12==0:year=dict.fromkeys(YEAR,0)
            buyers+=escrow
            project,delivery=pending.pop(t,(0,{}))
            wip-=project;book+=project
            for k,x in delivery.items():assets[k]+=x
            test(matured=project,capbook=book,**assets)
            shock,loss,outage=flags(c,t)
            s=2 if shock=='corruption' else c['stress']
            n=v['n'];q=(2*n)//3+1 if n else 0
            assert n<=owners and (n>=4 or s==2)
            if c['mode']=='fixed49':equal(n,min(49,owners))
            if c['mode']=='all':equal(n,owners)
            if c['mode']=='adaptive' and n:assert n%3==1
            bound=risk_at(owners,n,s)
            close(v['risk'],bound)
            eligible=owners+owners//4
            large=frame(q)>2097152;seen|=large
            blocked=seen if c['frame']=='persistent' else c['frame']=='monthly' and large
            safe=n>=4 and bound<=1e-6
            need=up((2600*n+5700+2*owners+14000*assets['lanes']+3*up(stored,10**9))*c['securityCost'],100)
            active=safe and not(blocked or outage or shock=='security') and cash>=need
            test(eligible=eligible,registered=eligible+eligible//5,q=q,oversized=int(large),frameBlocked=int(blocked),
                 safe=int(safe),verified=int(active),securityNeed=need,securityUSD=active*need,
                 restoreUSD=min(cash,2000000) if loss else 0)
            if active:service+=1;risk+=bound/1200
            if blocked and firstBlocked is None:firstBlocked=date
            if not active and firstStop is None:firstStop=date
            close(v['riskBound'],risk);test(activeMonths=service)
            effect=fx if t<36 else []
            fees=sum(e.get('monthlyUSD',0)+(e.get('setupUSD',0) if not t else 0) for e in effect)
            assert not fees or active and fees<=cash-v['securityUSD']-v['restoreUSD']
            lag=c['lag']+sum(e.get('lagDelta',0) for e in effect)
            ids='|'.join(e['id'] for e in effect)
            test(evidenceUSD=fees,lag=lag,setupPaid=500000 if fx and t==0 else 0,
                 active=ids,deferred='',started=ids if t==0 else '')
            for key in BPS:
                coeff=10000
                for e in effect:coeff=coeff*e.get(key,10000)//10000
                equal(v[key],coeff)
            event=[]
            if t==start:event.append('AGI')
            if t==high:event.append('ASI')
            if loss:event.append('site-loss')
            if t==481 and c['crisis'] and c['failure']!='loss':event.append('archive-restored')
            if active:
                e={96:'device-restored',144:'validator-fenced',216:'evaluator-replaced',300:'unauthorized-refused'}.get(t)
                if e:event.append(e)
                if t>=840 and control==1:control=2;event.append('succession-assumed')
                if not gov and owners>=100 and cash>=100000:gov=4;event.append('delegation')
            if gov and t>=600 and not vacant:vacant=True;gov=2;event.append('two-vacancies')
            if active and gov==2 and t>600:gov=3;repaired=t;event.append('one-repair-one-away')
            available=gov-int(repaired==t)
            if active and gov==3 and 0<=repaired<t:event.append('fresh-vote');repaired=-1
            if active and available>=3 and assets['knowledge']>=edition*5:edition+=1;event.append('compatible-upgrade')
            test(gov=gov,available=available,edition=edition,control=control,event='|'.join(event))
            brake=c['pause'] and 24<=t<108
            phase=int(t>=start)+int(t>=high)
            front=1 if brake else (1,4,12)[phase]
            intel=assets['knowledge']+front
            usable=active and not brake and shock!='verifier'
            lastMonth=max(407,high+371)
            u=min(t,lastMonth)
            elapsed=t-u
            f=max(0,u-high+1)
            flow=2200+min(280000,9500*max(0,u-start+1))+(30000000*f)//(100+f)
            g={'renew':25,'flat':0,'abundant':90,'decline':-80}[c['tail']]
            volume=math.floor(flow*(10000+elapsed*g*100//(elapsed+240))/10000*c['demand']/100*100/100)
            rival=max(32000,97000-49000*t//(t+52)-min(16000,elapsed*30))
            price=min(94000,rival-1000)*c['price']//100
            cost=max(12000,54000-39000*(intel-1)//(intel+4))
            quality=min(9950,(8750+min(1150,intel*65))*c['quality']//100)
            budget=min(buyers,volume*75000)
            demands=[math.floor(volume*w/100*trust/10000) if price<=rival+x and quality>=z else 0
                     for w,x,z in [(20,2000,8500),(35,-500,8800),(45,0,9200)]]
            willing=min(sum(demands),budget//max(1,price))
            test(phase=phase,frontier=front,intelligence=intel,opportunity=volume,addressable=volume*rival,rival=rival,
                 price=price,cost=cost,quality=quality,budget=budget,human=demands[0],ai=demands[1],enterprise=demands[2],willing=willing)
            overhead=v['securityUSD']+v['restoreUSD']+fees
            capacity=dict(customers=willing,plant=assets['plants']*10,compute=(assets['compute']*intel//2)*v['computeBps']//10000,
                energy=0 if outage else assets['energy']*c['power']//100*v['energyBps']//10000,
                materials=assets['materials']*v['materialsBps']//10000,rights=0 if shock=='rights' else assets['rights'],
                evaluation=assets['review'] if usable else 0,liquidity=(cash-overhead)//cost,
                margin=2**53-1 if price*quality//10000>cost else 0)
            test(energySlots=capacity['energy'],computeSlots=capacity['compute'],materialSlots=capacity['materials'],
                 reviewSlots=capacity['evaluation'],rightsSlots=capacity['rights'])
            offered=min(capacity.values());want=offered*4//5
            cert=81724+27239*max(0,q-3)
            batch=c['batch']*c['clear'];lanes=assets['lanes']
            def fits(quantity):
                blocks=up(quantity,64)
                return (quantity*(128+n)<=lanes*6400000 and 2*(quantity*batch+blocks*(q+2))<=lanes*240000
                        and quantity*(480+128*batch)+blocks*cert<=lanes*9000000000)
            tx=v['txCap']
            if active:assert fits(tx) and not fits(tx+1)
            else:equal(tx,0)
            slots=min(tx*batch,atoms[5]//(1000+c['fee']))
            admitted=min(slots,want);outside=offered-want
            rejected=want-admitted;carry=min(backlog,want);backlog=min(rejected,up(want,3))
            attempts=admitted+outside
            on=admitted*quality//10000;off=outside*quality//10000
            accepted=on+off;disputed=attempts-accepted
            if accepted:lastAccepted=date
            receipts=price*accepted;escrow=price*disputed;buyers-=receipts+escrow
            assert receipts+escrow<=budget
            test(offered=offered,want=want,admitted=admitted,outside=outside,attempts=attempts,accepted=accepted,onchain=on,
                 offchain=off,disputed=disputed,first=origin,last=origin+attempts-1,escrow=escrow,buyers=buyers,
                 collections=receipts,rejected=rejected,carryIn=carry,priorityServed=min(admitted,carry),backlog=backlog,
                 buyerAffordable=buyers//max(1,price))
            origin+=attempts
            reason=('outage' if outage else 'risk' if not safe else 'security' if not active else 'evaluation' if not usable
                    else 'margin' if not capacity['margin'] else ('throughput' if slots==tx*batch else 'tokens') if rejected
                    else min(capacity,key=capacity.get))
            test(reason=reason)
            trans=up(on,batch);blocks=up(trans,64)
            size=480*trans+128*on+cert*blocks;stored+=size
            test(submitted=up(want,batch),instructions=on,operations=up(on,c['clear']),transactions=trans,blocks=blocks,
                 signers=q if blocks else 0,stored=size,stores=stored,traffic=size*(n+3),verifications=2*(on+blocks*(q+2)),
                 latency=2+up(n,20)+up(30*(admitted+carry),max(1,slots)) if on else 0)
            award=min(atoms[1]//10**6,n+3)*10**6 if active else 0
            atoms[1]-=award;atoms[8]+=award
            atoms[5]-=on*(1000+c['fee']);atoms[6]+=1000*on;atoms[7]+=c['fee']*on
            test(award=award,feeAtoms=c['fee'],unitAtoms=1000,**dict(zip(ATOM,atoms)))
            assert min(atoms)>=0 and sum(atoms)==10**18
            var=attempts*cost;opex=overhead+var;margin=receipts-opex
            eco=max(0,margin)//20;other=max(0,margin)//10;alpha=margin-eco-other
            fixed=c['rule']=='fixed'
            allowed=max(0,min(cash+alpha-(0 if fixed else opex),alpha*(65 if fixed else c['reinvest'])//100))
            add={k:v['order_'+k] for k in ASSETS}
            bids={'invent':min(800000000,1000000+150*attempts)}
            bids['partner']=math.ceil(bids['invent']*(.91 if t%7==2 else 1.16))
            bids['acquire']=math.ceil(bids['invent']*(.96 if t%3==0 else 1.08))
            technology=v['technology']
            assert min(add.values())>=0 and technology in ('hold',*bids)
            if technology!='hold':
                assert bids[technology]==min(bids.values()) and add['knowledge']==1 and c['science']
            else:equal(add['knowledge'],0)
            cap=sum(x*z for x,z in zip(add.values(),[150000,6000,7200,4800,2800,5000,2800000,min(bids.values())]))
            if cap:
                due=t+lag
                assert due<(1200 if t<1200 else 12000)
                total,edits=pending.get(due,(0,dict.fromkeys(ASSETS,0)))
                pending[due]=(total+cap,{k:edits[k]+x for k,x in add.items()})
                wip+=cap
            alpha_net=alpha-cap;cash+=alpha_net
            change=margin-cap;net+=change;cost_all+=opex+cap;redistributed+=eco+other
            chain=on*price-admitted*cost-overhead-(cap*admitted//attempts if attempts else cap)
            test(variable=var,opex=opex,margin=margin,ecosystem=eco,participants=other,alphaOperating=alpha,allowance=allowed,
                 capex=cap,wip=wip,cash=cash,alphaNet=alpha_net,net=change,cum=net,chainNet=chain,outsideNet=change-chain)
            assert min(cash,allowed-cap,buyers,escrow,v['opening']-opex)>=0
            equal(cash+buyers+escrow+cost_all+redistributed,GEN+c['capital'])
            equal(cash+redistributed-c['capital'],net)
            if phase==1:agiNet+=change
            last.append(change)
            for k in YEAR:year[k]+=v[k];totals[k]+=v[k]
            test(annual=year['net'],agiNet=agiNet,ttm=sum(last))
            close(v['agiRatio'],agiNet/15e15)
            for key,den,eligible in [('asiRatio',1.28e20,True),('asiWB',1.18618878739043e20,True),('asiCalendar',1.28e20,t%12==11)]:
                if t>=high+11 and eligible:close(v[key],sum(last)/den)
                else:equal(v[key],'')
            if t%12==11:
                annual.append([*year.values(),net,cash,owners,n,escrow,buyers,assets['knowledge'],float(v['riskBound'])])
            if t in (1199,11999):
                assert not wip and not pending
                report=p['century' if t==1199 else 'millennium']
                equal(report['buyerRefund'],escrow)
                equal(report['buyers'],buyers+escrow)
                equal(report['cash'],cash)
                equal(report['net'],net)
            trust=max(4000,min(9900,trust+(70 if usable and quality>9000 else -400)-600*rejected//max(1,want)))
            demand=on//12;shift=max(4,demand)-owners
            owners+=shift//4 if shift>0 else -((-shift)//20)
    except Exception as e:raise RuntimeError(f"{p['name']} month {t}") from e
    equal(t+1,12000 if p['name'] in RAW else 1200)
    equal(prefix.hexdigest(),p['short'])
    if predecessor(p):equal(original.hexdigest(),LOCK[predecessor(p)])
    if p['name'] in RAW:
        equal(full.hexdigest(),p['full'])
        equal({k:str(v) for k,v in totals.items()},p['totals'])
        equal((firstStop,firstBlocked,lastAccepted),(p['firstStop'],p['fastFirstBlock'],p['lastAccepted']))
    else:
        for actual,key in [(firstStop,'firstStop'),(firstBlocked,'fastFirstBlock')]:
            if actual or (p[key] and p[key]<'2127-01'):equal(actual,p[key])
    return annual

def years(reader,p,detail):
    totals=dict.fromkeys(YEAR,0)
    risk=0.;first_stop_year=last_sale_year=None
    for i in range(1000):
        row=next(reader)
        date=2027+i
        equal((row['key'],row['profile'],int(row['year'])),(p['key'],p['profile'],date))
        values={k:int(row[k]) for k in YEAR+END}
        values['riskBound']=float(row['riskBound'])
        if i<len(detail):
            equal(list(values.values()),detail[i])
        for k in YEAR:totals[k]+=values[k]
        a=values
        assert all(a[k]>=0 for k in YEAR+END if k not in ['alphaNet','net','cum'])
        equal(a['net'],a['collections']-a['capex']-a['opex'])
        assert a['alphaNet']<=a['net'] and a['cash']>=0
        equal(a['cum'],totals['net'])
        equal(a['cash'],p['config']['capital']+totals['alphaNet'])
        equal(a['buyers']+a['escrow']+totals['collections'],GEN)
        equal(a['onchain'],a['instructions'])
        assert a['onchain']<=a['accepted'] and a['blocks']<=a['instructions']
        assert a['opex']>=a['securityUSD']+a['evidenceUSD']
        assert 4<=a['owners'] and a['n']<=a['owners'] and 0<=a['knowledge']<=30
        assert 0<=a['verified']<=12
        assert risk<=a['riskBound']<=risk+a['verified']*(1e-6/1200)+1e-17
        risk=a['riskBound']
        if not a['verified']:
            assert not any(a[k] for k in ('accepted','capex','collections','instructions','securityUSD','evidenceUSD'))
        if a['accepted']:last_sale_year=date
        if a['verified']<12 and first_stop_year is None:first_stop_year=date
        if i in [99,999]:
            closeout=dict(date=str(date+1)+'-01',buyerRefund=a['escrow'],buyers=GEN-totals['collections'],
                          escrow=0,cash=a['cash'],net=a['cum'],authority='modeled refunds only')
            if i==99:
                closeout.update(accepted=totals['accepted'],instructions=totals['instructions'],
                    alpha=totals['alphaNet'],service=totals['verified'],agi=p['config']['agi']+sum(x.get('agiDelta',0) for x in p['effects']),
                    asi=p['config']['asi']+sum(x.get('asiDelta',0) for x in p['effects']))
            equal(p['century' if i==99 else 'millennium'],closeout)
    equal({k:str(v) for k,v in totals.items()},p['totals'])
    equal(int(p['lastAccepted'][:4]) if p['lastAccepted'] else None,last_sale_year)
    equal(int(p['firstStop'][:4]) if p['firstStop'] else None,first_stop_year)
    return risk

def digest(f):
    with f.open('rb') as src:return __import__('hashlib').file_digest(src,'sha256').hexdigest()

def observations():
    src=HERE.parent/'sources'
    if not (src/'map.json').is_file(): return False
    m=json.loads((src/'map.json').read_bytes())
    equal(m['fast_csv_sha256'],LOCK['fast-v1'])
    equal(m['native_limit'],2097152)
    for r in m['rows']:
        equal(frame(r['q']),r['bytes'])
        equal(r['headroom'],m['native_limit']-r['bytes'])
        for k in ['encoder','decoder']:equal(r[k]=='accepted',r['headroom']>=0)
    equal([r['q'] for r in m['rows']],[3,33,75,76,77])
    reg=json.loads((src/'register.json').read_bytes())
    records={r['id']:r for r in reg['records']}
    equal(len(records),len(reg['records']))
    for id in ('2612.28558v1','2612.46850v1'):
        r=records[id]
        assert r['decision']=='watch' and r['same_metadata_bytes'] and r['primary_sha256']==r['ledger_metadata_sha256']
    equal(records['alpha-1-availability']['metrics']['corrected'],0)
    equal(records['qwen-harness-adapter']['metrics']['direct'],12)
    return True

def verify(d,legacy=None,fast=None):
    if legacy:
        equal(digest(legacy/'wire.csv'),WIRE)
        # Include FAST/monthly even when the new full series is the primary input.
        for key,pin in LOCK.items():
            if key=='fast-v1':continue
            with gzip.open(legacy/(key+'.csv.gz'),'rb') as f:
                equal(__import__('hashlib').file_digest(f,'sha256').hexdigest(),pin)
    if fast:equal(digest(fast),LOCK['fast-v1'])
    data=json.loads((d/'pairs.json').read_bytes())
    equal(len(data),36)
    RAW.update(r['name'] for r in data)
    expected={('fast',x) for x in PROFILES}|{(k,'measured') for k in CASES}
    equal(set((p['key'],p['profile']) for p in data),expected)
    first={};audit={};old=set();full=0;months=0;year_count=0
    with gzip.open(d/'annual.csv.gz','rt',encoding='ascii',newline='') as stream:
        read=csv.DictReader(stream)
        equal(read.fieldnames,['key','profile','year',*YEAR,*END,'riskBound'])
        for p in data:
            try:
                validate_pair(p)
                rows=monthly(d,p,legacy)
                final_risk=years(read,p,rows)
                if predecessor(p):old.add(predecessor(p))
                months+=12*len(rows);year_count+=len(rows)
                if len(rows)==1000:full+=1
                audit[p['name']]=[len(rows)*12,p['century']['net'],p['millennium']['net'],p['totals']['verified'],final_risk]
                if p['key']=='fast':first[p['profile']]=p
            except Exception as e:raise RuntimeError(p['name']) from e
        equal(next(read,None),None)
    equal(old,set(LOCK))
    for field in ('short','full','century','millennium','totals'):
        equal(first['screen'][field],first['v1'][field])
    equal((months,year_count,full),(432000,36000,36))
    return {'status':'PASS','scope':'Conditional model accounting and source readback. All annual rows checked. All 36 monthly CSVs checked in full. No native or commercial qualification.',
       'portee':'Calculs conditionnels et rapprochement des sources. Toutes les années sont vérifiées, ainsi que les 36 fichiers mensuels complets. Aucune qualification native ou commerciale.',
       'annual_rows':36000,'annual_rows_tied_to_months':year_count,'monthly_rows':months,'raw_monthly_rows':432000,
       'prefix_hashes':36,'full_hashes_recomputed':full,'full_hashes_declared_only':0,
       'v1_distinct_hashes':len(old),'monthly_constraints':29,'wire_csv_sha256':WIRE,
       'v1_csv_opened':bool(fast),'appendix_opened':bool(legacy),'independent_legacy_extensions':0,
       'node_prefix_replays':0,'input_map_and_register':observations(),
       'table_columns':['months_checked','century_net','millennium_net','verified_months','last_union_bound'],
       'results':audit,'pairs_sha256':digest(d/'pairs.json'),'annual_gzip_sha256':digest(d/'annual.csv.gz')}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',nargs='?',type=Path,default=HERE.parent/'data')
    parser.add_argument('--legacy',type=Path)
    parser.add_argument('--fast',type=Path)
    args=parser.parse_args()
    print(json.dumps(verify(args.data,args.legacy,args.fast),ensure_ascii=False,indent=2))
