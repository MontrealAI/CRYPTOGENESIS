"""Reconstruct year-end commitments and check complete chart aggregates, cross-policy ranks, physical thresholds."""
import csv, gzip, io, itertools, json, hashlib, math, sys
from fractions import Fraction as Q
from pathlib import Path
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
D=ROOT.parent/'research/data'
def read(name):
    with (gzip.open(D/name,'rt') if name.endswith('.gz') else (D/name).open()) as f:return list(csv.DictReader(f))
def group(rows,key):return {r[key]:r for r in rows}
def per_year():
    old=group(read('../century/boundary.csv'),'scenario')
    close=group(read('boundary.csv'),'scenario')
    orbits=group(read('orbit.csv'),'scenario')
    years=read('annual.csv.gz')
    measures='accepted onchain offchain disputed transactions blocks stored net chainNet alphaNet collections opex capex securityUSD participants ecosystem beneficiaryUSD kWh kg order_orbit'.split()
    annual={(r['scenario'],int(r['year'])):r for r in years}
    assert len(annual)==len(years)==10000
    for info in read('summary.csv'):
        key=info['key']
        with gzip.open(D/(key+'.csv.gz'),'rb') as f:
            header=next(f).decode().strip().split(',')
            pos={v:i for i,v in enumerate(header)}
            prior=bytes(32)
            peak=0
            for y in range(2027,3027):
                r=annual[key,y]
                month=[next(f) for _ in range(12)]
                obs=[raw.decode().strip().split(',') for raw in month]
                for j,row in enumerate(obs):
                    if y<2127:
                        a=int(row[pos['first']])
                        b=a+int(row[pos['onchain']])
                        c=a+int(row[pos['admitted']])
                        serial=[row[pos['date']],a,b,c,c+int(row[pos['offchain']]),1+int(row[pos['last']])]
                        serial.extend(int(row[pos[k]]) for k in ('price','quality','feeAtoms','verified','q','blocks'))
                        prior=hashlib.sha256(prior+json.dumps(serial,separators=(',',':')).encode()).digest()
                    else:
                        h=hashlib.sha256()
                        for part in (b'Omega.M1000.ledger.v1\0',key.encode(),b'\0',prior,month[j]):h.update(part)
                        prior=h.digest()
                if y==2126:
                    assert prior.hex()==close[key]['priorTip']==old[info['source']]['range_tip']
                assert r['tip']==(prior.hex() if y>=2127 else '')
                for k in measures:
                    data=[x[pos[k]] for x in obs]
                    if k in ('kWh','kg','order_orbit') and y<2127:
                        assert not r[k] and not any(data)
                    else:assert str(sum(map(int,data)))==r[k],(key,y,k)
                assert r['peakW']==('' if y<2127 else str(max(int(x[pos['orbitW']]) for x in obs)))
                peak=max(peak,int(r['order_orbit'] or 0))
                for k in ('cash','escrow','buyers','cum','n','controllers'):
                    assert r[k]==row[pos['owners' if k=='controllers' else k]]
            assert f.read()==b''
            z=close[key]
            assert z['finalTip']==prior.hex() and z['boundary']=='3027-01'
            assert z['wipPrepaidUSD']==info['wip'] and z['refundUSD']==r['escrow'] and z['buyerOpeningUSD']==r['buyers']
            assert int(z['buyerAfterUSD'])==int(r['escrow'])+int(r['buyers']) and int(z['liabilityUSD'])==0
            assert int(orbits[key]['peakModulesOrderedPerYear'])==peak
            assert int(orbits[key]['peakKgPerYear'])==14*peak
    print('PASS 10,000 annual records, 120,000 linked observations, 10 closeouts')
    return orbits['fast'],annual

def bands(rows):
    inputs=read('grid.csv')
    assert {(int(r['pace']),int(r['trend']),int(r['ore'])) for r in inputs}==set(itertools.product((25,100,230),(-90,130,540),(500000000000,1000000000000)))
    base=next(r['id'] for r in inputs if (r['pace'],r['trend'],r['ore'])==('100','130','1000000000000'))
    cache=defaultdict(dict)
    for r in read('sensitivity.csv'):
        y=int(r['year'])
        assert r['id'] not in cache[y]
        cache[y][r['id']]=r
        last=rows['fast',2126] if y==2127 else cache[y-1][r['id']]
        assert int(r['cum'])==int(last['cum'])+int(r['net'])
        if r['id']==base:
            for k in ('net','cum','cash','accepted','securityUSD','capex'):
                assert r[k]==rows['fast',y][k],(y,k)
    assert len(cache)==900
    out=read('bands.csv')
    assert len(out)==len({r['year'] for r in out})==900
    for b in out:
        data=cache[int(b['year'])]
        assert len(data)==18
        for k in ('cum','net','accepted','securityUSD','capex','orbitW','owners'):
            a=sorted(int(x[k]) for x in data.values())
            assert a[0]==int(b[k+'Min']) and a[-1]==int(b[k+'Max'])
            assert a[8]+a[9]==2*Q(b[k+'Median'])
    print('PASS 16,200 sensitivity years, 18,900 band values')
def stellar(orbit):
    peak=int(orbit['peakModulesOrderedPerYear'])
    for r in read('stellar.csv'):
        u=int(r['moduleCount'])
        assert (u-1)*8166<3828*10**23*Q(r['interceptFraction'])<=u*8166
        for k,m in [('collectorM2',6),('heatRejectedW',8166),('ratedElectricW',1500),('materialKg',14),('constructionKWh',280),('budgetUSD',14000)]:
            assert int(r[k])==u*m
        assert int(r['minimumYearsAtPeak'])==math.ceil(Q(u,peak))+10
        for m,k in [(14,'minimumKgPerYear900y'),(14000,'minimumUSDperYear900y')]:
            assert int(r[k])==math.ceil(Q(u*m,890))
        for t in [250,300,400,600]:
            flux=Q('0.9')*Q('5.670374419e-8')*t**4
            assert int(r['idealRadiatorM2_%sK'%t])==math.ceil(8166*u/flux)
    print('PASS 4 stellar limits with exact rational arithmetic')
def contest():
    cached={(r['world'],r['design']):r for r in read('tournament.csv')}
    extra=read('challenge.csv')
    grid=defaultdict(dict)
    for r in extra:
        w,d=r['world'],r['design']
        assert d not in grid[w]
        grid[w][d]=r
        if (w,d) in cached:
            for k,v in cached[w,d].items():
                if k in r and k not in ('regretUSD','pareto'):assert r[k]==v
    assert len(cached)==48 and len(grid)==9 and len(extra)==117
    for world,m in grid.items():
        assert len(m)==13
        score={k:(int(r['net']),int(r['accepted']),int(r['goodMonths']),-int(r['securityUSD'])) for k,r in m.items()}
        for k,z in score.items():
            assert int(m[k]['regretUSD'])==max(v[0] for v in score.values())-z[0]
            assert int(m[k]['pareto'])==int(not any(v!=z and all(i>=j for i,j in zip(v,z)) for v in score.values()))
    ranks=read('reopened.csv')
    assert len(ranks)==26
    for label in ('reused','fresh'):
        top=[]
        for r in ranks:
            if r['label']!=label:continue
            points=[z for z in extra if z['label']==label and z['design']==r['design']]
            assert len(points)==(6 if label=='reused' else 3)
            loss=max(int(z['regretUSD']) for z in points)
            assert int(r['worstRegretUSD'])==loss and int(r['wins'])==sum(z['regretUSD']=='0' for z in points)
            assert int(r['frontier'])==sum(int(z['pareto']) for z in points)
            top.append((loss,r['design']))
        assert min(top)==top[0]
        print('PASS reopened',label,top[0])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    contest()
    orbit,years=per_year()
    stellar(orbit)
    bands(years)
