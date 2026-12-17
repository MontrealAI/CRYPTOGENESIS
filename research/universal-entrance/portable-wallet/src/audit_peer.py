"""Independent signer-disabled native replay of the six-block TEST exercise."""
from pathlib import Path
from contextlib import closing
import sys,json,lzma,sqlite3,hashlib
from hashlib import sha256
archive_trial,app,file=map(Path,sys.argv[1:4])
sys.path.insert(0,str(archive_trial))
from installed import bind
bind(app)
import reader
reader.engine.keyless()
from proof_mirror import PARTS,raw,cid,local
def require(cond):
 if not cond: raise ValueError('Inconsistent private TEST evidence')
def export(root):
 store=root/'verified'
 target=json.loads((root/'target.json').read_bytes())
 pins=json.loads((store/'pins.json').read_bytes())
 reader.validate(target,pins)
 require(target['height']==6)
 def get(k):
  b=local(store,k)
  require(cid(b)==k)
  return json.loads(b)
 rows=[]
 key=target['root']
 for h in range(6,0,-1):
  entry=get(key)
  if h==6: profile=entry['profile']
  reader.check_chunk(entry,h,profile)
  rows.append({k:get(entry[k]) for k in PARTS})
  key=entry['previous']
 return dict(pins=pins,target=target,profile=get(profile),rows=rows[::-1])
def verify(obj):
 pins,target,profile,rows=[obj[k] for k in ('pins','target','profile','rows')]
 reader.validate(target,pins)
 require(len(rows)==target['height']==6)
 chain=reader.StandardNativeLedger(profile['genesis'],reader.c)
 require(chain.chain_id==pins['chain']==profile['chain'] and reader.browser_access.test_network(chain))
 require(pins['pin']==profile['pin'])
 reader.history.require_dual_family_witnesses(profile['policy'])
 parties=[];events=[];previous=prior=None
 with closing(sqlite3.connect(':memory:')) as seen:
  seen.execute('CREATE TABLE seen(id TEXT PRIMARY KEY)')
  for h,row in enumerate(rows,1):
   seal=row['seals']
   chain,prior,ids=reader.advance(chain,profile,pins,prior,seal,row['checkpoints'],row['receipts'],seen)
   tx,=ids
   item,=seal['native_block']['body']['transactions']
   body=item['body'];terms=body['payload']
   if h==1: require(body['kind']=='advance_profile' and terms['stage']=='compute')
   elif h<=4:
    require(body['kind']=='sponsor_account' and terms['amount']==100 and terms['fee']==14)
    parties.append(terms['account'])
   else:
    require(body['kind']=='transfer' and body['actor']==parties[h-4] and terms==dict(to=parties[7-h],fee=9,amount=7 if h==5 else 11))
   refs={k:cid(raw(row[k])) for k in PARTS}
   if h==1:
    require(cid(raw(dict(schema='join-native-history-1',profile=cid(raw(profile)),**{k:[v] for k,v in refs.items()})))==pins['cid'])
   previous=cid(raw(dict(schema='node-native-chunk-1',profile=cid(raw(profile)),previous=previous,height=h,**refs)))
   events.append(dict(height=h,kind=body['kind'],tx=tx,receipt=refs['receipts']))
 require(previous==target['root'] and chain.tip==target['tip'])
 a=chain.state['accounts']
 balances=[a[k]['balance'] for k in parties]
 require(balances==[100,95,87] and a['fees']['balance']==60 and sum(v['balance'] for v in a.values())==10000)
 return dict(root=previous,events=events,balances=balances,fees=60,total=10000,field=False)
if len(sys.argv)==6 and sys.argv[4]=='--from-run':
 obj=export(Path(sys.argv[5]))
 report=verify(obj)
 with file.open('xb') as f:f.write(lzma.compress(raw(obj)))
elif len(sys.argv)==6 and sys.argv[4]=='--sha256':
 b=file.read_bytes()
 require(len(b)<8<<20 and sha256(b).hexdigest()==sys.argv[5])
 dec=lzma.LZMADecompressor(memlimit=64<<20)
 data=dec.decompress(b,max_length=16<<20)
 require(dec.eof and not dec.unused_data)
 report=verify(json.loads(data))
else: raise SystemExit('Supply --from-run FRESH_ROOM or --sha256 INDEPENDENT_DIGEST')
print(json.dumps(dict(report,sha256=sha256(file.read_bytes()).hexdigest()),indent=2))
