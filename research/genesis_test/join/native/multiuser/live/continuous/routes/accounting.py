"""Recompute the transfer, credit, fee and nonce deltas from public TEST objects alone."""
import json
import lzma
from pathlib import Path
import sys
from archive_replay import verify_archive, cid, require
from proof_mirror import prefix, PARTS


def audit(path):
    with lzma.open(path,'rb') as f:
        buf=f.read((32<<20)+1)
    require(__debug__ and len(buf)<=32<<20,'Projection limit')
    x=json.loads(buf)
    require(set(x)=={'root','blocks','pins'},'Projection fields')
    m=json.loads(x['blocks'][x['root']])
    doc=json.loads(x['blocks'][m['profile']])
    for part in PARTS:
        doc[part]=[json.loads(x['blocks'][key]) for key in m[part]]
    rows,blocks=verify_archive(doc,x['pins'],m,x['root'])
    require(blocks==x['blocks'],'Extra or missing proof')
    transfers=[]
    for i,row in enumerate(rows):
        tx=doc['seals'][i]['native_block']['body']['transactions'][0]['body']
        if tx['kind']!='transfer':
            continue
        who=tx['actor']
        dest=tx['payload']['to']
        amount=tx['payload']['amount']
        fee=tx['payload']['fee']
        before=rows[i-1]['accounts']
        after=row['accounts']
        balance,nonce=before[who]
        expected={n:v.copy() for n,v in before.items()}
        expected[who]=[balance-amount-fee,nonce+1]
        expected[dest][0]+=amount
        expected['fees'][0]+=fee
        txid,=row['ids']
        require(expected==after and fee==row['fees']==9 and sum(r['ids'].count(txid) for r in rows)==1
                and len(row['settlements'])==1 and len(row['certificate'])==3,'Accounting mismatch')
        transfers.append(dict(height=i+1,id=txid,amount=amount,fee=fee,sender=[before[who],after[who]],
            recipient=[before[dest],after[dest]],fees=[before['fees'],after['fees']],
            certificate=row['certificate'],receipt=m['receipts'][i],settlement=row['settlements'][0],
            root=cid(prefix(m,i+1)),tip=row['receipt']['block_hash']))
    require(len(rows) in (7,13) and [t['amount'] for t in transfers]==[7,5,3]*((len(rows)-1)//6),
            'Unexpected drill history')
    if len(rows)==13:
        previous=json.loads((path.parent/'room7.json').read_bytes())
        require(previous['pins']==x['pins'] and previous['root']==cid(prefix(m,7))
                and previous['payments']==transfers[:3], 'Different history')
    return dict(pins=x['pins'],objects=len(blocks),root=x['root'],payments=transfers)


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
