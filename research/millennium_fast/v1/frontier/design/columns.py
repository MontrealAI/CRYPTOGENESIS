"""Independent checker for Millennium-Live.html, using Python 3.10+ and no browser.
Usage: python3 -IB columns.py PAGE V1_DATA FRAME_ROOT TRACE_ROOT [--out REPORT]
V1_DATA contains fast.csv.gz etc. FRAME_ROOT contains {monthly,persistent}/fast.csv.gz.
TRACE_ROOT holds the five *-millennium.csv.gz exports from engine/run.js and context/peer.js.
The data check does not execute JavaScript or certify layout, URLs or network deployment.

Vérification autonome des colonnes, des dates et des événements de l’atlas.
Les trois dossiers contiennent les séries initiales, les deux variantes de taille et
les cinq essais. Cette vérification ne porte ni sur le rendu ni sur le déploiement.
"""
import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORIGINAL = 'fast earlier slow noASI interrupted abundant decline correlated loss empty'.split()
FRAMES = ['monthly', 'persistent']
STUDIES = 'xeon-offline-transfer energy-headwind earlier earlier-monthly xeon-current-peer'.split()
FIELDS = ('phase intelligence opportunity willing accepted onchain transactions blocks txCap '
          'collections opex capex net cum ttm annual chainNet alphaNet cash escrow securityUSD '
          'securityNeed owners n q gov verified compute kWh kg orbitW beneficiaryUSD energy '
          'plants edition agiNet disputed rights review knowledge budget reason').split()
TOTALS = ('accepted onchain collections opex net chainNet alphaNet capex securityUSD transactions '
          'blocks disputed rejected beneficiaryUSD participants ecosystem verified').split()
N = 12000
DATES = [f'{2027+i//12:04d}-{1+i%12:02d}' for i in range(N)]

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def unique(pairs):
    obj = dict(pairs)
    require(len(obj)==len(pairs), 'duplicate JSON property')
    return obj

def section(page, tag):
    token = b'id="' + tag.encode() + b'">'
    require(page.count(token)==1, 'missing or duplicate '+tag)
    body, end, _ = page.partition(token)[2].partition(b'</script>')
    require(end, 'unterminated '+tag)
    return body

def decode(items, label):
    # Each pair is a change repeated n times. A missing reading resets the origin.
    out, value = [], 0
    for piece in items:
        change, repeats = piece if isinstance(piece,list) else (piece,1)
        require(type(repeats) is int and 0<repeats<=N-len(out), label+' invalid run')
        if change is None:
            value=0
            out.extend([None]*repeats)
            continue
        require(type(change) is int and abs(change)<2**53, label+' unsafe change')
        finish=value+repeats*change
        require(abs(finish)<2**53, label+' unsafe endpoint')
        if change:
            out.extend(range(value+change,finish+change,change))
        else:
            out.extend([value]*repeats)
        value=finish
    require(len(out)==N, label+' month count')
    return out

def check_one(name, packed, reasons, source, pin, observations):
    require(set(packed)==set(FIELDS)|{'events'},name+' unexpected schema')
    raw = gzip.decompress(source.read_bytes())
    require(sha(raw)==pin['millennium'],name+' source digest')
    reader = csv.reader(io.StringIO(raw.decode('utf-8')))
    header = next(reader)
    require(len(set(header))==len(header),name+' duplicate CSV column')
    # Original columns stop immediately before the supplemental kWh field.
    first = header.index('kWh')
    century = hashlib.sha256()
    century.update((','.join(header[:first])+'\n').encode())
    indexes = {k:header.index(k) for k in set(FIELDS+TOTALS+['date','event','t'])}
    rows = []
    events = {}
    for t,row in enumerate(reader):
        require(t<N and len(row)==len(header),name+' row length')
        require(row[indexes['t']]==str(t) and row[indexes['date']]==DATES[t],name+' clock')
        ev=row[indexes['event']]
        if ev:
            events[str(t)]=ev
        if t<1200:
            century.update((','.join(row[:first])+'\n').encode())
        rows.append(row)
    require(len(rows)==N and century.hexdigest()==pin['century'],name+' prefix digest')
    require(packed['events']==events,name+' event slots or order')
    numeric={}
    for col in FIELDS:
        values=decode(packed[col],name+' '+col)
        j=indexes[col]
        if col=='reason':
            require(all(type(v) is int and 0<=v<len(reasons) for v in values),name+' reason index')
            rendered=[reasons[v] for v in values]
        else:
            numeric[col]=values
            rendered=['' if v is None else str(v) for v in values]
        # Exact string comparison preserves blank vs zero, signs and every integer digit.
        for i,(r,cell) in enumerate(zip(rows,rendered)):
            if r[j]!=cell:
                raise ValueError(f'{name} {DATES[i]} {col} expected {r[j]} saw {cell}')
    # Independently reconstruct the annual/twelve-month curves, including year boundaries.
    net=numeric['net']
    total=0
    for i,flow in enumerate(net):
        total+=flow
        if numeric['cum'][i]!=total or numeric['annual'][i]!=sum(net[i-i%12:i+1]) or numeric['ttm'][i]!=sum(net[max(i-11,0):i+1]):
            raise ValueError(f'{name} {DATES[i]} rollup')
    for u in observations:
        tag=u['id']
        require(u['century']['sha256']==u['identity']['century']==u['identity']['millenniumPrefix']==pin['century'],tag+' observation prefix')
        require(u['millennium']['sha256']==pin['millennium'],tag+' observation trace')
        for label,end in [('century',1200),('millennium',N)]:
            for k in TOTALS:
                j=indexes[k]
                amount=sum(int(r[j]) for r in rows[:end])
                require(u[label][k]==amount,tag+' '+label+' '+k)
                if 'delta' in u[label]:
                    require(u[label]['delta'][k]==amount-observations_base[label][k],tag+' '+label+' absolute difference')
            require(u[label]['cash']==numeric['cash'][end-1] and u[label]['refund']==numeric['escrow'][end-1],tag+' closing balances')
        series=[]
        for i in [*range(11,1200,12),*range(1319,N,120)]:
            series.append([2027+i//12,numeric['cum'][i],numeric['annual'][i],
                *[sum(numeric[k][i-11:i+1]) for k in ('accepted','onchain','capex','securityUSD')]])
        require(u['series']==series and len(series)==190,tag+' annual curves')
        marks={}
        for i in (11,35,47,119,1199,11999):
            marks[DATES[i]]={'net':numeric['cum'][i],'annual':numeric['annual'][i],
                'accepted':sum(numeric['accepted'][:i+1]),'onchain':sum(numeric['onchain'][:i+1]),
                'n':numeric['n'][i],'q':numeric['q'][i]}
        require(marks==u['milestones'],tag+' milestone mismatch')
        too_big=[i for i,q in enumerate(numeric['q']) if q>=77]
        frame='monthly' if name in ('monthly','study-earlier-monthly') else 'persistent' if name=='persistent' else 'none'
        stops=too_big if frame=='monthly' else list(range(too_big[0],N)) if frame=='persistent' and too_big else []
        require(frame==u['frame'] and len(stops)==u['blocked'],tag+' frame count')
        require((DATES[stops[0]] if stops else None)==u['firstRefusal'] and
                (DATES[too_big[0]] if too_big else None)==u['firstOversize'],tag+' first refusal dates')
        require(all(numeric['verified'][i]==numeric['onchain'][i]==numeric['securityUSD'][i]==0 for i in stops),tag+' service during veto')
    return dict(centurySha256=pin['century'],millenniumSha256=pin['millennium'],months=N,
        matchedFields=len(FIELDS),eventMonths=len(events),individualMarkers=sum(x.count('|')+1 for x in events.values()))

def main():
    global observations_base
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('page','v1_data','frame_root','trace_root'):
        parser.add_argument(arg,type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    page=args.page.read_bytes()
    payload=gzip.decompress(base64.b64decode(section(page,'data'),validate=True))
    reasons,matrix=json.loads(payload,object_pairs_hook=unique)
    del payload
    require(type(reasons) is list and all(isinstance(k,str) for k in reasons) and len(set(reasons))==len(reasons),'reason table')
    notes=json.loads(section(page,'observations'),object_pairs_hook=unique)
    observations_base=notes['base']
    obs=[observations_base,*notes['tests']]
    require(len(obs)==9 and {u['id'] for u in obs}=={'baseline','live',*STUDIES,*FRAMES},'observation set')
    files={v:args.v1_data/(v+'.csv.gz') for v in ORIGINAL}
    files.update({k:args.frame_root/k/'fast.csv.gz' for k in FRAMES})
    files.update({'study-'+k:args.trace_root/(k+'-millennium.csv.gz') for k in STUDIES})
    require(len(files)==17 and len(FIELDS)==42 and set(matrix)==set(files),'path set')
    pins=json.loads((ROOT/'engine/anchors.json').read_bytes())
    trials=json.loads((ROOT/'context/checked.json').read_bytes())['results']
    results={}
    for name,path in files.items():
        if name.startswith('study-'):
            tag=name.removeprefix('study-')
            pin={k:trials[tag][k+'Sha256'] for k in ('century','millennium')}
        else:
            pin=pins[name]
        matching=[u for u in obs if ('fast' if u['id'] in ('baseline','live') else 'study-'+u['id'] if u['id'] in STUDIES else u['id'])==name]
        results[name]=check_one(name,matrix[name],reasons,path,pin,matching)
    months=len(results)*N
    report={'status':'PASS','firstMonth':DATES[0],'lastMonth':DATES[-1],'paths':len(results),
        'monthsPerPath':N,'months':months,'fieldsPerMonth':len(FIELDS),'displayCells':months*len(FIELDS),
        'eventSlotsChecked':months,'nonemptyEventMonths':sum(v['eventMonths'] for v in results.values()),
        'individualMarkers':sum(v['individualMarkers'] for v in results.values()),
        'observationSeries':len(obs),'observationRows':len(obs)*190,'milestones':len(obs)*6,
        'fields':FIELDS,'scenarios':results}
    out=json.dumps(report,indent=2)+'\n'
    if args.out:
        args.out.write_text(out,encoding='utf-8')
    else:
        print(out,end='')

if __name__=='__main__':
    main()
