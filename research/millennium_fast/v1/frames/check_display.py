"""Check every decoded value against the CSV, including both new FAST variants."""
import csv,gzip,hashlib,base64,json,sys
from pathlib import Path
base,addition=map(Path,sys.argv[1:3])
page=(addition/'Millennium-12.html').read_text()
reasons,paths=json.loads(gzip.decompress(base64.b64decode(page.split('id="data">')[1].split('</script>')[0])))
assert set(paths)==set('monthly persistent fast earlier slow noASI interrupted abundant decline correlated loss empty'.split())
slots=markers=count=0
for name,data in paths.items():
 arr={}
 for key,v in data.items():
  if key=='events':continue
  values=[]
  for entry in v:
   delta,n=entry if isinstance(entry,list) else (entry,1)
   for i in range(n):
    prior=values[-1] if values else 0
    values.append(None if delta is None else delta+(prior or 0))
  assert len(values)==12000
  arr[key]=values
 p=addition/name/'fast.csv.gz' if name in ['persistent','monthly'] else base/'research/data'/(name+'.csv.gz')
 with gzip.open(p,'rt') as f:
  raw=csv.reader(f);cols=next(raw)
  where={k:cols.index(k) for k in arr}
  for i,r in enumerate(raw):
   assert r[3]==data['events'].get(str(i),'')
   slots+=1;markers+=len(r[3].split('|')) if r[3] else 0
   for k,j in where.items():
    a=arr[k][i]
    assert r[j]==(reasons[a] if k=='reason' else '' if a==None else str(a)),(i,k,r[j],a)
    count+=1
  assert i==11999
assert count==6048000 and slots==144000
print('PASS',slots,'monthly observations,',count,'decoded fields,',markers,'events')
