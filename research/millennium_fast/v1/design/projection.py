"""Independent browser-column check, allocation bridge and reproducible committee draws."""
from pathlib import Path
import csv,gzip,hashlib,base64,json,random
import io
base=Path(__file__).resolve().parent.parent
d=base/'research/data'
page=(base/'Millennium-Omega.html').read_text()
reasons,paths=json.loads(gzip.decompress(base64.b64decode(page.split('id="data">')[1].split('</script>')[0])))
names="net chainNet alphaNet assignedShare alphaOnchain alphaElsewhere settledAtoms feesAtoms".split()
def write(target,rows):
 f=io.StringIO();w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows);(base/target).write_text(f.getvalue())
def empty():return {k:0 for k in names}
assert set(paths)==set('fast earlier slow noASI interrupted abundant decline correlated loss empty'.split())
slots=active=markers=0
records=[];draws=[];count=0;windows={};seeds=20273027
rng=random.Random(seeds)
for name,data in paths.items():
 decoded={}
 for k,v in data.items():
  if k=='events':continue
  values=[]
  for entry in v:
   delta,n=entry if isinstance(entry,list) else (entry,1)
   for i in range(n):
    prior=values[-1] if values else 0
    values.append(None if delta==None else delta+(prior or 0))
  assert len(values)==12000
  decoded[k]=values
 with gzip.open(d/(name+'.csv.gz'),'rt') as f:
  raw=csv.reader(f);head=next(raw);index={k:head.index(k) for k in decoded.keys()}
  for i,r in enumerate(raw):
   if i%12==0:year=empty()
   slots+=1;active+=int(bool(r[3]));markers+=len(r[3].split('|')) if r[3] else 0
   assert data['events'].get(str(i),'')==r[3]
   for k,j in index.items():
    a=decoded[k][i]
    assert r[j]==(reasons[a] if k=='reason' else '' if a==None else str(a)),(i,k,r[j],a)
    count+=1
   q=lambda k:int(r[head.index(k)])
   # Allocate the sum of two earned shares in proportion to approved jobs.
   # The residual dollar stays in the non-chain share to reconcile exactly.
   earned=q('participants')+q('ecosystem')
   share=earned*q('onchain')//max(1,q('accepted'))
   joint=q('chainNet')-share;external=q('outsideNet')-(earned-share)
   assert joint+external==q('alphaNet') and 0<=share<=earned
   row=dict(net=q('net'),chainNet=q('chainNet'),alphaNet=q('alphaNet'),assignedShare=share,alphaOnchain=joint,alphaElsewhere=external,settledAtoms=q('onchain')*q('unitAtoms'),feesAtoms=q('onchain')*q('feeAtoms'))
   for k,v in row.items():year[k]+=v
   if i%12==11:records.append(dict(scenario=name,year=2027+i//12,**year))
   if name=='fast':
    for label,hit in [('AGI',6<=i<36),('ASI_2030',36<=i<48),('final_3026',i>=11988),('all',True)]:
     if hit:
      agg=windows.setdefault(label,empty())
      for k,v in row.items():agg[k]+=v
    # Diagnostic draws only. The simulator itself uses analytic finite-population tails.
    if q('verified'):
     n=q('n');N=q('owners');sample=rng.sample(range(N),n)
     assert len(set(sample))==n and 0<=min(sample)<=max(sample)<N
     # Pair controllers, then group every fifth nominal seat under one hidden parent.
     distinct=len({x//2 for x in sample});pool=sum(x%5==0 for x in sample)
     draws.append(dict(month=r[1],pool=N,seats=n,quorum=q('q'),pairedEffective=distinct,sharedSeats=pool,sharedCanBlock=int(pool>n-q('q')),drawSHA256=hashlib.sha256(','.join(map(str,sample)).encode()).hexdigest()))
  assert i==11999
write('design/attribution.csv',records);write('design/selection.csv',draws)
report=dict(displayCells=count,eventSlotsChecked=slots,nonemptyEventMonths=active,individualMarkers=markers,months=slots,fast=windows,seed=seeds,draws=len(draws),sharedCanBlock=sum(x['sharedCanBlock'] for x in draws),pairedCollisions=sum(x['pairedEffective']<x['seats'] for x in draws))
(base/'design/bridge.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
