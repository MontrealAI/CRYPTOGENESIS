"""Independent read-through. python3 -IB tail.py LIVING FRAMING > result.json
Each input directory holds data/fast-*.csv.gz. Python 3.10+, no external calls.
"""
import csv, gzip, hashlib, io, json, sys
from pathlib import Path
if len(sys.argv)!=3:
    raise SystemExit('python3 -IB tail.py LIVING FRAMING')
LIVING,FRAMING=map(Path,sys.argv[1:])
FILES={
'F0':(LIVING,'v1','b1f752df542aeb00679ae378be7cb8937a6ed25ad8568948095bebd8ccf61ba4'),
'F2':(LIVING,'measured','db83dc2cd1aab8878bf39cc748967a785e6cf6552e97a1704f90390834ec7723'),
'H5':(FRAMING,'framed','40a5619c92f72d8e3f0957f3b840bf56e6d631d3ac9ec0c1b551e8330045a258'),
'H6':(FRAMING,'single','1f114ab06df31e6b154d934beb71eb82e80637d50406e1eb6eb22a12dfe48044')}
COUNTS='verified frameBlocked attempts accepted disputed onchain'.split()
USD=('collections securityNeed securityUSD variable restoreUSD evidenceUSD opex capex '
     'net participants ecosystem alphaNet').split()
ACCOUNTS='frontier security ecosystem treasury founder buyer seller fees duty'.split()
def require(ok,where):
    if not ok:raise ValueError(where)
def check(tag,item):
    root,variant,pin=item
    raw=gzip.decompress((root/'data'/('fast-'+variant+'.csv.gz')).read_bytes())
    require(hashlib.sha256(raw).hexdigest()==pin,tag+' source')
    def read():return csv.DictReader(io.StringIO(raw.decode()))
    last=max(int(r['t']) for r in read() if int(r['accepted']))
    sums=dict.fromkeys(COUNTS+USD,0)
    cash,customer,escrow,stored=10**9,6*10**15,0,0
    atom=[q*10**9 for q in (500000000,200000000,150000000,97800000,51200000,1000000,0,0,0)]
    quoted=awards=fees=0
    for t,row in enumerate(read()):
        def n(k):return int(row[k])
        date=f'{2027+t//12:04d}-{1+t%12:02d}'
        where=f'{tag} {date}'
        require(t==n('t') and date==row['date'] and n('opening')==cash and n('refund')==escrow,where+' rollover')
        # Cash, customer funds and reserved refunds are distinct.
        attempts=n('attempts');price=n('price');on=n('onchain')
        require(attempts==n('accepted')+n('disputed') and n('accepted')==on+n('offchain'),where+' orders')
        customer+=escrow-attempts*price
        escrow=n('disputed')*price
        require(customer==n('buyers')>=0 and escrow==n('escrow')>=0,where+' buyer')
        need=2600*n('n')+5700+2*n('owners')+14000*n('lanes')+3*((stored+999999999)//10**9)
        stored+=n('stored')
        service=n('verified')
        require(service in (0,1) and n('securityNeed')==need and n('securityUSD')==service*need
                and (not n('frameBlocked') or not service) and stored==n('stores'),where+' security')
        variable=attempts*n('cost')
        ops=variable+n('restoreUSD')+n('evidenceUSD')+n('securityUSD')
        billed=n('accepted')*price
        margin=billed-ops
        net=margin-n('capex')
        shares=max(0,margin)//10+max(0,margin)//20
        cash+=net-shares
        require(n('collections')==billed and variable==n('variable') and n('opex')==ops and
                shares==n('participants')+n('ecosystem') and net==n('net') and
                net-shares==n('alphaNet') and cash==n('cash')>=0,where+' retained cash')
        # Atom rights remain in their own ledger. No credit to USD cash.
        fee=on*9;award=min(atom[1]//10**6,n('n')+3)*10**6*service
        atom[1]-=award;atom[8]+=award;atom[5]-=on*1000+fee;atom[6]+=on*1000;atom[7]+=fee
        require(n('award')==award and atom==[n(k+'Atoms') for k in ACCOUNTS]
                and min(atom)>=0 and sum(atom)==10**18,where+' atom ledger')
        if t==last:
            start=dict(month=date,retainedCashUSD=cash,buyersUSD=customer,escrowUSD=escrow,
                       paidWorkInProgressUSD=n('wip'),treasuryAtoms=atom[3],securityAtoms=atom[1])
        if t>last:
            for k in sums:sums[k]+=n(k)
            fees+=fee;awards+=award
            # Extra stress only. Freeze each quote, even if service was blocked.
            quoted+=need-n('securityUSD')+ops+n('capex')+shares
            require(billed==0 and attempts==n('disputed') and not shares and
                    cash==start['retainedCashUSD']-sums['opex']-sums['capex'],where+' no-sale path')
    require(t==11999 and not sums['capex'] and not fees and not sums['collections'],tag+' horizon')
    require(customer+escrow==start['buyersUSD']+start['escrowUSD'],tag+' preserved claims')
    paid=sums['opex']+sums['capex']
    require(-sums['net']==-sums['alphaNet']==paid and
            quoted==paid+sums['securityNeed']-sums['securityUSD'],tag+' reconciliation')
    # No future inflow. Every debit is nonnegative, so the cumulative peak is terminal.
    return dict(csvSHA256=pin,lastAcceptance=start,remainingMonths=t-last,counts={k:sums[k] for k in COUNTS},
        simulatedUSD={k:sums[k] for k in USD},debitThroughEndUSD=paid,
        fullQuoteSensitivityUSD=quoted,fullQuoteCashRemainingUSD=start['retainedCashUSD']-quoted,
        fullQuoteLessOpeningCapitalRemainingUSD=start['retainedCashUSD']-quoted-10**9,
        closed=dict(month=date,retainedCashUSD=cash,escrowRefundDueUSD=escrow,
                    buyersAfterRefundUSD=customer+escrow,paidWorkInProgressUSD=n('wip'),
                    treasuryAtoms=atom[3],securityAtoms=atom[1]),
        incrementalFeesAtoms=fees,securityToDutyAtoms=awards)
print(json.dumps({'status':'PASS','scope':'CENTURY · ex post · 2027-01 / 3026-12',
    'rowsChecked':48000,'realCashObserved':False,'authorityAssessed':False,
    'scenarios':{k:check(k,v) for k,v in FILES.items()}},indent=2))
