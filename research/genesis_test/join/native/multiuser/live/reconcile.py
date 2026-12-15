"""Keyless native replay, one receipt per admitted state change."""
import hashlib, json, sys
from pathlib import Path
from importlib.metadata import version
from port import replay
def inspect(path):
    assert version('wasmtime')=='51.0.0'
    doc=json.loads(path.read_bytes())
    data=doc['history']
    ch,anchor,rows=replay(data,False,recover=True)
    events=[]
    for i,(row,seal,cp) in enumerate(zip(rows,data['seals'],data['checkpoints'],strict=True),1):
        assert len(row['ids'])==1 and len(row['certificate'])>=3
        assert row['receipt']['block_hash']==doc['states'][i]['tip']
        assert cp['statement']['state_root']==row['receipt']['state_root']
        body=seal['native_block']['body']['transactions'][0]['body']
        p=body['payload']
        j=doc['states'][i]['job']
        events.append(dict(height=i,block=row['receipt']['block_hash'],tx=row['ids'][0],settlement=row['settlements'][0],signers=row['certificate'],
            action=p.get('stage',p.get('action',body['kind'])),fees=row['fees'],job=j and [j['status'],j['escrow']]))
    assert len(set(e['tx'] for e in events))==len(events)
    fees=sum(e['fees'] for e in events)
    assert fees==rows[-1]['accounts']['fees'][0]
    escrow=sum(j['escrow'] for j in ch.state.get('compute',{}).get('jobs',{}).values())
    assert sum(b for b,n in rows[-1]['accounts'].values())+escrow==10000
    return dict(chain=data['chain'],pin=data['pin'],escrow=escrow,fees=fees,accounts=rows[-1]['accounts'],events=events)
if __name__=='__main__':print(json.dumps(inspect(Path(sys.argv[1])),indent=2))
