"""Offline TEST proof verifier. Accept only independently pinned room digests."""
import base64
import hashlib
import json
from pathlib import Path
import sys

STANDING = 'ff44b144ffc08830ee2af9045e92a482ffb8dbf8b5d3d9425a4166228bb4cf05'
PILOT = 'db4fcb53fe36cd79221b5faa89d4abd5dda6c04b12fdc6c054a887a37aed67ae'
LIMIT = 48 * 1024 * 1024

def require(value, why):
    if not value:
        raise ValueError(why)

def cid(data):
    return 'b'+base64.b32encode(bytes((1,85,18,32))+hashlib.sha256(data).digest()).decode().lower().rstrip('=')

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()

def verify(proof):
    from port import replay,digest
    require(proof['format']=='sovereign-test-proof-1','unknown format')
    room=proof['room']
    require(room in (STANDING,PILOT),'unrecognized room')
    conf=proof['session'].encode()
    require(len(conf)<=16384 and hashlib.sha256(conf).hexdigest()==room,'bootstrap mismatch')
    pins=json.loads(conf)['pins']
    blocks=proof['blocks']
    def read(key):
        data=blocks[key].encode()
        require(len(data)<=1048576 and cid(data)==key,'CID mismatch')
        obj=json.loads(data)
        require(canonical(obj)==data,'noncanonical proof')
        return obj
    m=read(proof['root'])
    names=('seals','receipts','checkpoints')
    n=len(m['seals'])
    require(m['schema']=='join-native-history-1' and 0<n<=40 and
            all(len(m[k])==n for k in names) and len(blocks)==2+3*n,'shape')
    first=dict(m,**{k:m[k][:1] for k in names})
    require(pins['height']==1 and cid(canonical(first))==pins['cid'],'wrong first block')
    doc=read(m['profile'])
    require(doc['chain']==pins['chain'] and doc['pin']==pins['pin'],'wrong chain')
    for k in names:
        doc[k]=[read(key) for key in m[k]]
    require(digest(doc['checkpoints'][0])==pins['head'],'wrong witness')
    ch,_,rows=replay(doc,False,recover=True)
    require(rows[0]['receipt']['block_hash']==pins['tip'],'wrong tip')
    tx=proof['tx']
    matches=[(h,row,row['ids'].index(tx)) for h,row in enumerate(rows,1) if tx in row['ids']]
    require(len(matches)==1,'transaction absent or repeated')
    h,row,i=matches[0]
    return dict(chain=ch.chain_id,height=h,through=n,block=row['receipt']['block_hash'],
                transaction=tx,settlement=row['settlements'][i],signers=row['certificate'],
                root=proof['root'],objects=len(blocks))

if __name__=='__main__':
    path=Path(sys.argv[1])
    require(path.stat().st_size<=LIMIT,'oversized proof')
    print(json.dumps(verify(json.loads(path.read_bytes())),indent=2))
