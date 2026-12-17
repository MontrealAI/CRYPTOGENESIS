"""Convert verified TEST output to native linked IPFS inputs."""
from pathlib import Path
import json,hashlib
from proof_mirror import raw,cid
from port import digest,transaction_id
doc=json.loads(Path('history.json').read_bytes())
r=json.loads(Path('result.json').read_bytes())
out=Path('objects')
out.mkdir(mode=0o700)
def put(o):
 b=raw(o)
 assert len(b)<=1048576
 k=cid(b)
 (out/k).write_bytes(b)
 return k
profile=put(r['profile'])
prev=None
targets=[]
for h,(seal,cp,receipts) in enumerate(zip(doc['seals'],doc['checkpoints'],doc['receipts'],strict=True),1):
 parts=dict(seals=put(seal),checkpoints=put(cp),receipts=put(receipts))
 prev=put(dict(schema='node-native-chunk-1',height=h,previous=prev,profile=profile,**parts))
 tip=cp['statement']['block_id']
 if h==1:
    first=put(dict(schema='join-native-history-1',profile=profile,**{k:[v] for k,v in parts.items()}))
    pins=raw(dict(height=1,chain=doc['chain'],tip=tip,cid=first,head=digest(cp),pin=doc['pin']))
    (out/'pins.json').write_bytes(pins)
 if h in (12,31,32,33,34,35,36):
    targets.append(dict(schema='node-native-target-1',chain=doc['chain'],height=h,tip=tip,root=prev,first=first))
 if h>=31:
    row=r['rows'][h-31]
    assert tip==row['tip'] and transaction_id(seal['native_block']['body']['transactions'][0])==row['id']
    assert cid(raw(dict(seal=seal,cp=cp,receipt=receipts[0])))==row['cid']
 if h==32: receipt=parts['receipts']
assert len(targets)==7 and h==36
Path('anchors.json').write_bytes(raw(dict(targets=targets,digest=hashlib.sha256(pins).hexdigest(),receipt=receipt)))
