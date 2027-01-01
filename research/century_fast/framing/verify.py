"""Read-only independent integer audit of two FAST framing sensitivities.

Run python3 -IB verify.py. The sibling living/ directory provides the pinned
base-case monthly CSV and the Python accounting constants. No JS, network,
keys, alternate authority, or native consensus run is involved.
"""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
from collections import deque
import math, csv, gzip, sys, json, argparse
HERE=Path(__file__).resolve().parent
LIVING=HERE.parent/'living'
sys.dont_write_bytecode=True
sys.path.insert(0,str(LIVING/'check'))
from independent import BASE, GEN, YEAR, ASSETS, ATOM, BPS, equal, close, up, frame, flags
sys.path.pop(0)

EVIDENCE={
  'url':'https://github.com/MontrealAI/CRYPTOGENESIS/tree/2bac0e0f221dd26d85473151534663a4dba4712e/research/r318_mixed_lab/scale115',
  'source_sha256':{"v2-detached.json":"5b2a1a5d72e5d910eb3a6d5404645ee63d5eb18aff7c71eb75a8487f04576f46","v2-summary.json":"4adbb18f4c3d764809c3de6fa93cac55cd6dbd5d92bd6221726b70b9cbbe9b2d","SCALE77-REPORT.md":"ba9d2db7e6029c41b1fe953d4e7e2ae696f68b6f6fb6fa06858a44a31a39500c"},
  'basis':'Public v2 research reports. One common-administration TEST component with a single transaction. No raw private historical signatures replayed by this economic audit.',
  'frames':[2097152,2097152,2097152,2097152,66308],
  'components':dict(application=154,precommits=154,prevotes=154,proposal=2,timeout=154)}
SEAL=sum(EVIDENCE['frames'])
CHECKS=sum(EVIDENCE['components'].values())
F2='db83dc2cd1aab8878bf39cc748967a785e6cf6552e97a1704f90390834ec7723'

@lru_cache(maxsize=8192)
def seat_count(N):
    # Each 3k+1 candidate dominates the following two sizes at the native
    # threshold. A longer prefix has at least as many potentially bad seats.
    bad=max(1,N//10)+N//50
    for n in range(4,N+1,3):
        k=(n+2)//3
        good=n-k
        if k>bad:return n,0.
        if n==4:
            h=math.comb(bad,k)*math.comb(N-bad,good)
            samples=math.comb(N,n)
        else:
            h=h*(bad-k+1)*(N-bad-good+1)*(N-bad-good+2)//(k*good*(good-1))
            samples=samples*(N-n+1)*(N-n+2)*(N-n+3)//(n*(n-1)*(n-2))
        if 1200_000_000*h>samples:continue
        exposed=mass=h
        for j in range(k,min(n,bad)):
            mass=mass*(bad-j)*(n-j)//((j+1)*(N-bad-n+j+1))
            exposed+=mass
        if 1200_000_000*exposed<=samples:return n,1200*exposed/samples
    raise ArithmeticError('no admissible committee')

def charges(ops,n,q,batch,packing,cert,signatures):
    blocks=up(ops,packing)
    return max(up(ops*(128+n),6_400_000),
               up(2*ops*batch+blocks*signatures,240_000),
               up(ops*(480+128*batch)+blocks*cert,9_000_000_000))

def orders(v,t,assets,pending,willing,attempts,quality,cost,price,intel,allowed,lag,batch,charge):
    # Reconstruct the capital order from unencumbered cash, prior projects
    # and an independently priced installation menu.
    future={k:x+sum(order[k] for _,order in pending.values()) for k,x in assets.items()}
    units=min(willing,up(5*attempts,4)+200)
    desired=[up(units,10),up(units*2,intel),units,units,units,units,charge(math.ceil(units*0.8/batch))]
    extra=[max(0,target-have) for target,have in zip(desired,future.values())]
    unit=[150000,6000,7200,4800,2800,5000,2800000]
    need=sum(n*p for n,p in zip(extra,unit))
    quote=min(800_000_000,1_000_000+150*attempts)
    prices=[math.ceil(quote*(.96 if t%3==0 else 1.08)),math.ceil(quote*(.91 if t%7==2 else 1.16)),quote]
    best=min(prices)
    cutoff=1200 if t<1200 else 12000
    marginal=cost-max(12000,54000-39000*intel//(intel+5))
    buy=(t+lag<cutoff and best*3<=allowed and 12*attempts*marginal>best
         and future['knowledge']==assets['knowledge'] and assets['knowledge']<30)
    equal(v['technology'],['acquire','partner','invent'][prices.index(best)] if buy else 'hold')
    expected=max(0,units-attempts)*max(0,price*quality//10000-cost)*12
    pace=min(1,(allowed-best*buy)/need) if need and expected>need and t+lag<cutoff else 0
    quantity=[math.floor(q*pace) for q in extra]+[int(buy)]
    for k,q in zip(assets,quantity):equal(v['order_'+k],q)
    return sum(n*p for n,p in zip(quantity,unit+[best])),dict(zip(assets,quantity))

def inspect(stream,reference,single):
    c=BASE|dict(frame='monthly',track=1);fx=[]
    header=next(stream)
    fields=header.decode().rstrip('\n').split(',')
    assert len(set(fields))==len(fields)
    prefix=sha256(header);full=sha256(header)
    baseline_header=next(reference)
    base_fields=baseline_header.decode().rstrip('\n').split(',')
    control_hash=sha256(baseline_header)
    before=0;cutover=None
    seal_months=seal_blocks=seal_rows=0
    fee_total=bytes_total=tx_total=verification_total=rejected_total=0
    summary={}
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

            full.update(line)
            baseline=next(reference)
            control_hash.update(baseline)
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
            n,bound=seat_count(owners);q=(2*n)//3+1
            test(n=n)
            framed=n==115 and q==77
            if framed and cutover is None:cutover=date
            if cutover is None:
                prior=dict(zip(base_fields,baseline.decode().rstrip('\n').split(','),strict=True))
                current=dict(zip(fields,line.decode().rstrip('\n').split(','),strict=True))
                assert all(current[k]==x for k,x in prior.items())
                before+=1
            close(v['risk'],bound)
            eligible=owners+owners//4
            large=frame(q)>2097152;seen|=large
            blocked=large and not framed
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
            cert=SEAL if framed else 81724+27239*max(0,q-3)
            checks=CHECKS if framed else 2*(q+2)
            packing=1 if single and framed else 64
            batch=1 if single and framed else c['batch']*c['clear']
            lanes=assets['lanes']
            charge=lambda quantity:charges(quantity,n,q,batch,packing,cert,checks)
            fits=lambda quantity:charge(quantity)<=lanes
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
            trans=up(on,batch);blocks=up(trans,packing)
            size=480*trans+128*on+cert*blocks;stored+=size
            test(submitted=up(want,batch),instructions=on,operations=up(on,c['clear']),transactions=trans,blocks=blocks,
                 signers=q if blocks else 0,stored=size,stores=stored,traffic=size*(n+3),verifications=2*on+blocks*checks,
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
            cap,add=orders(v,t,assets,pending,willing,attempts,quality,cost,price,intel,allowed,lag,batch,charge)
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
            if framed:
                seal_months+=int(active)
                seal_blocks+=blocks
                seal_rows+=on
                assert not blocked and (not single or blocks==on==trans)
            fee_total+=v['feeAtoms']*on
            bytes_total+=v['traffic']
            verification_total+=2*on+blocks*checks
            tx_total+=trans
            rejected_total+=rejected
            if t in (1199,11999):
                assert not wip and not pending
                summary['century' if t==1199 else 'millennium']=dict(
                    horizon=t+1,net=net,cash=cash,buyer_refund=escrow,post_refund_buyers=buyers+escrow,
                    service=service,accepted=totals['accepted'],onchain=totals['onchain'],
                    blocks=totals['blocks'],collections=totals['collections'],opex=totals['opex'],
                    capex=totals['capex'],securityUSD=totals['securityUSD'],stored=str(stored),
                    network_bytes=str(bytes_total),verifications=verification_total,
                    transactions=tx_total,rejected=rejected_total,fees_atoms=fee_total,
                    framed_months=seal_months,framed_blocks=seal_blocks,framed_instructions=seal_rows,
                    risk_bound=risk,monetary_atoms=str(sum(atoms)),alphaNet=totals['alphaNet'])

            trust=max(4000,min(9900,trust+(70 if usable and quality>9000 else -400)-600*rejected//max(1,want)))
            demand=on//12;shift=max(4,demand)-owners
            owners+=shift//4 if shift>0 else -((-shift)//20)
    except Exception as e:raise RuntimeError(f'{"single" if single else "framed"} month {t}') from e
    equal(t+1,12000)
    equal(len(annual),1000)
    equal(next(reference,None),None)
    equal(control_hash.hexdigest(),F2)
    equal((before,cutover),(107,'2035-12'))
    assert seal_blocks>0
    return dict(first_framed_month=cutover,matching_months_before_change=before,first_stop=firstStop,
        first_refused_frame=firstBlocked,last_accepted=lastAccepted,prefix_sha256=prefix.hexdigest(),
        full_sha256=full.hexdigest(),**summary),annual

def verify(d):
    equal((SEAL,CHECKS),(8454916,618))
    results={}
    for label in ('framed','single'):
        name='fast-'+label
        p=json.loads((d/(name+'.json')).read_bytes())
        equal((p['config'],p['key'],p['effects'],p['shared'],p['profile'],p['name']),
              (BASE|dict(frame=label,track=1),'fast',[],1200,label,name))
        with gzip.open(d/(name+'.csv.gz'),'rb') as stream, gzip.open(LIVING/'data/fast-measured.csv.gz','rb') as control:
            side,years=inspect(stream,control,label=='single')
        equal((side['prefix_sha256'],side['full_sha256']),(p['short'],p['full']))
        for horizon,dec in [('century',100),('millennium',1000)]:
            h=side[horizon]
            # Reconcile each component total independently from the twelve-month groups.
            sums={k:sum(x[i] for x in years[:dec]) for i,k in enumerate(YEAR)}
            for k in ('net','accepted','blocks','onchain','securityUSD','alphaNet','collections','capex','opex'):
                equal(sums[k],h[k])
            equal(sums['verified'],h['service'])
            equal(sums['instructions'],h['onchain'])
            equal(max(x[-5] for x in years[:dec]),115)
            actual=p[horizon].copy()
            close(actual.pop('risk'),h['risk_bound'])
            expected=dict(date=str(2027+dec)+'-01',buyerRefund=h['buyer_refund'],buyers=h['post_refund_buyers'],
                 escrow=0,cash=h['cash'],net=h['net'],authority='modeled refunds only',service=h['service'],
                 at115=h['framed_months'],firstRefusal=side['first_refused_frame'],first115=side['first_framed_month'],
                 maxSeats=115,instructions=str(h['onchain']),traffic=h['network_bytes'],
                 **{k:str(h[k]) for k in ('blocks','securityUSD','accepted','alphaNet','stored','verifications')})
            equal(actual,expected)
        results[name]=side
    return {'status':'PASS','scope':'Two conditional economic sensitivities. Every month reconciled in Python. Reported origin evidence only. No activation, native throughput or independence result.',
        'portee':'Deux analyses économiques conditionnelles. Chaque mois est rapproché en Python. La source porte sur un seul essai. Aucun constat de débit natif, d’indépendance ou de mise en service.',
        'evidence':EVIDENCE,'F2_reference_sha256':F2,'monthly_rows':24000,'annual_groups_reconciled':2000,
        'prefix_digests_checked':2,'full_digests_checked':2,'results':results}

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',nargs='?',type=Path,default=HERE/'data')
    args=parser.parse_args()
    print(json.dumps(verify(args.data),indent=2,ensure_ascii=False))
