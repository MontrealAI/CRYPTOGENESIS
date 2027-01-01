"""Annual ledgers, receipt-range commitments and physical feasibility.
This script checks row continuity and publishes SHA-256 commitments.
A file digest is not an owner signature or an authorization.
"""
import csv, math, hashlib, gzip, io, json
from pathlib import Path
from decimal import Decimal, getcontext
getcontext().prec=42
D=Decimal
here=Path(__file__).resolve().parent
data=here/'data'
def rows(path):
    with path.open(encoding='utf8') as f:
        return list(csv.DictReader(f))
def write(name,values):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=values[0],lineterminator='\n')
    w.writeheader()
    w.writerows(values)
    buf=f.getvalue().encode()
    if name.endswith('.gz'):
        with (data/name).open('wb') as stream, gzip.GzipFile(filename='',mode='wb',fileobj=stream,mtime=0,compresslevel=6) as z:
            z.write(buf)
    else:
        (data/name).write_bytes(buf)
def sha(buf):
    return hashlib.sha256(buf).hexdigest()
assert __debug__
frozen={x['scenario']:x for x in rows(here/'century'/'boundary.csv')}
measure='accepted onchain offchain disputed transactions blocks stored net chainNet alphaNet collections opex capex securityUSD participants ecosystem beneficiaryUSD kWh kg order_orbit'.split()
periods,boundaries,stellar=[],[],[]
for meta in rows(data/'summary.csv'):
    key=meta['key']
    raw=gzip.decompress((data/(key+'.csv.gz')).read_bytes())
    assert sha(raw)==meta['sha256']
    lines=raw.splitlines(keepends=True)
    cols=lines[0].decode().strip().split(',')
    ix={k:cols.index(k) for k in cols}
    old=frozen[meta['source']]
    prev=old['range_tip']
    last,peakLaunch=0,0
    for t,line in enumerate(lines[1:]):
        r=line.decode().rstrip('\n').split(',')
        read=lambda k: int(r[ix[k]] or 0)
        assert len(r)==len(cols) and t==read('t') and read('first')==last+1
        assert read('last')-last==read('attempts')
        last=read('last')
        if t==1200:
            assert read('refund')==int(old['escrow_refund_USD'])
            assert read('opening')==int(old['alpha_cash_USD'])
            assert read('buyers')+read('escrow')+read('collections')==int(old['buyers_after_USD'])
        if t>=1200:
            prev=sha(b'Omega.M1000.ledger.v1\0'+key.encode()+b'\0'+bytes.fromhex(prev)+line)
        if t%12==0:
            acc=dict.fromkeys(measure,0)
            peak=0
        peak=max(peak,read('orbitW'))
        for k in measure:acc[k]+=read(k)
        if t%12==11:
            assert read('annual')==read('ttm')==acc['net']
            peakLaunch=max(peakLaunch,acc['order_orbit'])
            if t<1200:
                for k in ['kWh','kg','order_orbit']:acc[k]=''
            periods.append(dict(scenario=key,year=2027+t//12,**acc,peakW=peak if t>=1200 else '',cash=read('cash'),escrow=read('escrow'),cum=read('cum'),buyers=read('buyers'),controllers=read('owners'),n=read('n'),tip=prev if t>=1200 else ''))
    assert t==11999
    close=int(meta['buyersAfterRefund'])
    assert close==read('buyers')+read('escrow')
    boundaries.append(dict(scenario=key,boundary='3027-01',buyerOpeningUSD=read('buyers'),refundUSD=read('escrow'),buyerAfterUSD=close,liabilityUSD=0,wipPrepaidUSD=read('wip'),alphaCashUSD=read('cash'),lastID=last,priorTip=old['range_tip'],finalTip=prev))
    stellar.append(dict(scenario=key,maxRatedW=int(meta['peakW']),maxInterceptionW=int(meta['peakW'])//1500*8166,peakModulesOrderedPerYear=peakLaunch,peakKgPerYear=14*peakLaunch))
write('annual.csv.gz',periods)
write('boundary.csv',boundaries)
write('orbit.csv',stellar)
# IAU B3 and 2022 CODATA, using NIST's displayed digits.
L=3828*10**23
sigma=D('5.670374419e-8')
def radiated(T):return D('0.9')*sigma*T**4
assert 22*radiated(300)>8166 and 1500*24*28>=1000000
fast=stellar[0]
targets=[]
for f in ['1e-9','1e-6','0.01','1']:
    target=D(f)*L
    units=math.ceil(target/8166)
    targets.append(dict(interceptFraction=f,collectorM2=units*6,moduleCount=units,heatRejectedW=units*8166,
       ratedElectricW=units*1500,materialKg=units*14,constructionKWh=units*280,budgetUSD=units*14000,
       minimumYearsAtPeak=math.ceil(D(units)/fast['peakModulesOrderedPerYear'])+10,
       minimumUSDperYear900y=math.ceil(D(units)*14000/890),
       minimumKgPerYear900y=math.ceil(D(units)*14/890),
       **{f'idealRadiatorM2_{T}K':math.ceil(D(units)*8166/radiated(T)) for T in [250,300,400,600]}))
write('stellar.csv',targets)
print(fast,targets[-1])
