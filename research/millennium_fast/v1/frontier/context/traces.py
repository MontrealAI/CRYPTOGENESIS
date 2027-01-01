"""Independent integer and time-series checks for the 2026-12-31 calibration snapshot.
Usage: python3 -IB traces.py DIRECTORY_WITH_18_EXPORTED_GZIPS_AND_PEER_JSON
"""
import csv, gzip, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / 'engine'
FOLDER = Path(sys.argv[1])
report = json.loads((ENGINE / 'results.json').read_bytes())
sources = json.loads((ENGINE / 'anchors.json').read_bytes())
peer = json.loads((FOLDER / 'peer.json').read_bytes())
fields = 'accepted onchain collections opex net chainNet alphaNet capex securityUSD transactions blocks disputed rejected beneficiaryUSD participants ecosystem verified'.split()
names = 'frontier security ecosystem treasury founder buyer seller fees duty'.split()
stats = {}

def require(ok, why):
    if not ok:
        raise ValueError(why)

def get_bytes(tag, horizon):
    with gzip.open(FOLDER / f'{tag}-{horizon}.csv.gz') as f:
        return f.read()

def digest(data):
    return hashlib.sha256(data).hexdigest()

def audit(u):
    tag = u['id']
    first, full = (get_bytes(tag,h) for h in ('century','millennium'))
    require(digest(first)==u['century']['sha256']==u['identity']['century']==u['identity']['millenniumPrefix'],tag+' prefix hash')
    require(digest(full)==u['millennium']['sha256'],tag+' millennium hash')
    ref = {'baseline':'fast','live':'fast','monthly':'monthly','persistent':'persistent','earlier':'earlier'}.get(tag)
    if ref:
        require(digest(first)==sources[ref]['century'],tag+' historical prefix')
        if tag!='earlier':
            require(digest(full)==sources[ref]['millennium'],tag+' historical extension')
    rows = full.decode().splitlines()
    cols = first.split(b'\n',1)[0].count(b',')+1
    projected = '\n'.join(','.join(line.split(',')[:cols]) for line in rows[:1201])+'\n'
    require(len(rows)==12001 and projected.encode()==first,tag+' fork or count')
    sums = {k:0 for k in fields}
    escrow, last, cash, buyers, ores = 0, 0, 10**9, 6*10**15, 10**12
    atoms = [x*10**9 for x in [500000000,200000000,150000000,97800000,51200000,1000000,0,0,0]]
    agi,asi = (1,14) if tag.startswith('earlier') else (6,36)
    first_frame = None
    veto_count = 0
    series,year_net = [],[]
    reasons = {}
    for t,row in enumerate(csv.DictReader(rows)):
        def n(k):
            return int(row[k])
        d = f'{2027+t//12}-{1+t%12:02}'
        def check(ok,label):
            require(ok, f'{tag} {d} {label}')
        check(n('t')==t and row['date']==d and n('phase')==(t>=agi)+(t>=asi),'clock')
        if not t%12:
            year = dict.fromkeys(fields,0)
        for k in fields:
            year[k]+=n(k)
            sums[k]+=n(k)
        q = n('q')
        # Decimal seat identifiers plus the fixed frame contribution.
        oversize = (q*27240 + 1 + sum(map(lambda i: len(str(i)), range(1,q+1)))) > 2097152
        if oversize and not first_frame:
            first_frame = d
        veto = (u['frame']=='monthly' and oversize) or (u['frame']=='persistent' and first_frame is not None)
        veto_count+=int(veto)
        outage = t==480 or 3120<=t<3126
        ok = n('safe') and cash >= n('securityNeed') and not outage and not veto
        check(n('verified')==ok and n('securityUSD')==n('securityNeed')*ok,'finance and frame')
        run = n('attempts')
        check(n('first')==last+1 and n('last')==last+run and n('accepted')+n('disputed')==run,'unique sequence')
        last+=run
        # Recover the exact first-century binding limits for the declared perturbations.
        if t<1200:
            cb = {'xeon-offline-transfer':9104,'xeon-current-peer':9893}.get(tag,10000) if t<12 else 10000
            eb = 11200 if tag=='energy-headwind' and t<156 else 10000
            offer = min(n('willing'),n('plants')*10,n('compute')*n('intelligence')*5000//cb,
                        n('energy')*10000//eb,n('materials'),n('rights'),n('review')*ok,
                        (cash-n('securityUSD')-n('restoreUSD'))//n('cost'))
            if (n('price')*n('quality'))//10000 <= n('cost'):
                offer=0
            check(n('offered')==offer, 'active resource limits')
            if t<12:
                reasons[row['reason']]=reasons.get(row['reason'],0)+1
        else:
            ores -= n('kg')
            check(ores==n('oreLeft')>=0 and n('kg')==n('buildKg')+2*run and
                  n('kWh')==run*n('kWhEach')+n('buildKWh')<=n('gridKWh')+n('orbit')*1000,'resources')
        wanted = n('offered')*4//5
        admitted = min(wanted, atoms[5]//1009,n('txCap')*64)
        accepted = admitted*n('quality')//10000
        check(n('admitted')==admitted and n('onchain')==accepted and n('transactions')==(accepted+63)//64 and
              n('accepted')==accepted+(n('offered')-wanted)*n('quality')//10000,'deliveries')
        check(n('refund')==escrow and n('collections')==n('accepted')*n('price'),'collection')
        buyers+=escrow-run*n('price')
        escrow=n('disputed')*n('price')
        check(n('buyers')==buyers>=0 and escrow==n('escrow'),'liability')
        operating=run*n('cost')+n('securityUSD')+n('restoreUSD')
        net=n('collections')-operating-n('capex')
        retained=net-n('participants')-n('ecosystem')
        check(operating==n('opex') and net==n('chainNet')+n('outsideNet')==n('net') and n('alphaNet')==retained,'income')
        cash+=retained
        check(n('cash')==cash>=0 and n('cum')==sums['net'],'cash')
        award = min(atoms[1]//10**6,n('n')+3)*10**6*ok
        atoms[1]-=award
        atoms[5]-=accepted*1009
        atoms[6]+=accepted*1000
        atoms[7]+=accepted*9
        atoms[8]+=award
        check(atoms==[n(k+'Atoms') for k in names] and min(atoms)>=0 and sum(atoms)==10**18,'nine token balances')
        year_net.append(net)
        check(n('annual')==year['net'] and n('ttm')==sum(year_net[-12:]),'annual')
        if t%12==11 and (t<1200 or t%120==119):
            series.append([2027+t//12, sums['net'], *[year[k] for k in ['net','accepted','onchain','capex','securityUSD']]])
        if t in (1199,11999):
            window='century' if t==1199 else 'millennium'
            for k,val in dict(**sums,cash=cash,refund=escrow).items():
                check(u[window][k]==val,'sum '+k)
                if 'delta' in u[window]:
                    check(u[window]['delta'][k]==val-report['baseline'][window][k], 'delta '+k)
    require(series==u['series'] and u['blocked']==veto_count and u['firstOversize']==first_frame,tag+' series or frame count')
    base=report['baseline']
    stats[tag] = {'centurySha256':digest(first),'millenniumSha256':digest(full),'limits2027':reasons,
      'delta2027':{k:series[0][i]-base['series'][0][i] for i,k in enumerate(report['seriesColumns']) if i>=2},
      **{h+'Delta':{k:u[h][k]-base[h][k] for k in fields} for h in ('century','millennium')}}
for item in (report['baseline'],report['live'],*report['frames'],*report['stress'],peer):
    audit(item)
require(len(stats)==9 and peer['changes'][0]['value']==9893,'fixture set')
print(json.dumps({'asOf':report['asOf'],'traces':len(stats),'months':len(stats)*12000,'results':stats},indent=2))
