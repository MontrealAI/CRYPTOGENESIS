"""Reconstruct every preflight receipt and prefix from a public, keyless replica."""
from pathlib import Path
from hashlib import sha256
import json
import lzma
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from exercise import cid, raw
from port import digest, replay

HERE = Path(__file__).resolve().parent
LIMIT = 48*1024*1024


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify(session, blocks, report):
    require(sha256(session.encode()).hexdigest()==report['room'], 'room')
    pins = json.loads(session)['pins']
    require(pins['height']==1 and pins['chain']==report['chain'], 'anchor')
    checked = {}
    def get(key):
        value = blocks[key].encode()
        require(len(value)<=1048576 and cid(value)==key, 'raw block')
        item = json.loads(value)
        require(raw(item)==value, 'encoding')
        checked[key]=value
        return item

    events=report['events']
    n=len(events)
    require(1<=n<=40 and n==report['height'], 'size')
    m=get(events[-1]['root'])
    require(m['schema']=='join-native-history-1', 'schema')
    profile=get(m['profile'])
    require(profile['pin']==pins['pin'] and profile['chain']==pins['chain'],'chain')
    fields=('seals','receipts','checkpoints')
    for k in fields:
        require(len(m[k])==n,'shape')
        profile[k]=[get(ref) for ref in m[k]]
    require(set(checked)==set(blocks), 'extra data')
    require(pins['head']==digest(profile['checkpoints'][0]),'first witness')
    chain,_,rows=replay(profile, False, recover=True)
    require(rows[0]['receipt']['block_hash']==pins['tip'] and events[0]['root']==pins['cid'], 'first tip')
    for i,(row,event) in enumerate(zip(rows,events,strict=True),1):
        prefix=raw(dict(m,**{k:m[k][:i] for k in fields}))
        key=cid(prefix)
        require(key==event['root'] and event['height']==i,'manifest')
        require(row['certificate']==event['signers'] and row['ids']==[event['transaction']]
                and row['settlements']==[event['settlement']] and row['fees']==event['fee']
                and row['receipt']['block_hash']==event['block'],'receipt')
        checked[key]=prefix
    escrow=sum(x['escrow'] for x in chain.state['compute']['jobs'].values())
    require(sum(b for b,_ in rows[-1]['accounts'].values())+escrow==report['total']==10000, 'accounting')
    require(escrow==report['escrow'] and rows[-1]['accounts']['fees'][0]==report['fees'], 'fees')
    return checked


if __name__=='__main__':
    report=json.loads((HERE/'evidence/preflight.json').read_bytes())
    archive=HERE/'evidence/preflight.json.xz'
    with lzma.open(archive) as f:
        payload=f.read(LIMIT+1)
    require(len(payload)<=LIMIT,'oversized')
    proof=json.loads(payload)
    data=verify(proof['session'],proof['blocks'],report)
    if len(sys.argv)>1:
        out=Path(sys.argv[1])
        out.mkdir(mode=0o700)
        for key,value in data.items():
            (out/key).write_bytes(value)
    print(json.dumps(dict(roots=len(report['events']),objects=len(data),bytes=sum(map(len,data.values())))))
