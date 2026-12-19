"""Read public fixture proofs only. No custody material or network necessary."""
import json,sys
from pathlib import Path
import port as p
from proof_mirror import raw,cid
if not __debug__:raise RuntimeError("Assertions required")
doc=json.loads(Path('history.json').read_bytes())
summary=json.loads(Path('result.json').read_bytes())
for k,v in summary['profile'].items():assert doc[k]==v
out=p.replay(doc,False)
assert len(out['rows'])==36
ids=[t for r in out['rows'] for t in r['ids']]
assert len(ids)==len(set(ids))==36
assert len(summary['rows'])==len(summary['submits'])==6
for i,(expected,log) in enumerate(zip(summary['rows'],summary['submits']),30):
 row=out['rows'][i]
 assert row['ids']==[expected['id']]==[log[2]]
 assert expected['height']==i+1==log[1]
 assert log[0]==(8891 if i<32 else 8892)
 assert expected['tip']==doc['checkpoints'][i]['statement']['block_id']
 assert expected['balance']==row['accounts']['guest' if i in (32,33) else 'visitor'][0]==[100,84,100,88,70,60][i-30]
 assert expected['votes']==len(row['certificate'])>=3
 assert expected['cid']==cid(raw(dict(seal=doc['seals'][i],cp=doc['checkpoints'][i],receipt=doc['receipts'][i][0])))
 owner='guest' if i in (32,33) else 'visitor'
 print(i+1,row['ids'][0],owner,row['accounts'][owner],row['fees'],len(row['certificate']))
assert out['tip']==summary['rows'][-1]['tip']
assert sum(v[0] for v in out['rows'][-1]['accounts'].values())==10000
print('PASS 36 unique transactions. Total 10000 TEST. Tip',out['tip'])
prefix=dict(doc,**{k:doc[k][:31] for k in ('seals','receipts','checkpoints')})
chain,anchor,_=p.replay(prefix,False,recover=True)
seal=doc['seals'][31]
cp=doc['checkpoints'][31]
advanced=p.verify_certified(chain,seal)
neg=p.refuse_cases(chain,seal,advanced,doc,cp)
assert len(neg)==12
print('height 32 refusals',json.dumps(neg,sort_keys=True))
from crosscheck import observe
pins=json.loads(Path('objects/pins.json').read_bytes())
print('NODE observer',observe(pins,doc,out['rows']))
