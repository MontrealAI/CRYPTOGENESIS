"""Signer-free report from a cold copy of public JOIN objects and two external root pins."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent), str(HERE.parent/'single_host')]
from edge import linked_front as link
from eternal.archive import check, cid, digest, PARTS, raw, transaction_id
from port import replay


def report(public, first, end):
    def read(key):
        check(link.CID.fullmatch(key), 'Invalid CID')
        data=link.read(public/key)
        check(cid(data)==key, 'Changed public proof')
        value=json.loads(data)
        check(raw(value)==data, 'Noncanonical object')
        return value
    m=read(end)
    doc=read(m['profile'])
    n=len(m['seals'])
    check(m['schema']=='join-native-history-1' and all(len(m[k])==n for k in PARTS), 'History')
    doc.update({k:[read(key) for key in m[k]] for k in PARTS})
    chain,_,events=replay(doc,False,recover=True)
    check(chain.height==n==len(events) and not chain.state['compute']['jobs'], 'Unexpected obligations')
    results=[]
    ids=set()
    for i,row in enumerate(events):
        h=i+1
        prefix=dict(m,**{k:m[k][:h] for k in PARTS})
        root=cid(raw(prefix))
        check(read(root)==prefix and (h!=1 or root==first), 'Wrong historical root')
        block=doc['seals'][i]['native_block']
        tx,=block['body']['transactions']
        body=tx['body']
        tid=transaction_id(tx)
        check(tid not in ids and row['ids']==[tid] and len(row['certificate'])==3, 'Duplicate or quorum')
        ids.add(tid)
        accounts=row['accounts']
        check(sum(v[0] for v in accounts.values())==10000,'Supply drift')
        results.append(dict(height=h,txid=tid,request=sha256(raw(body)).hexdigest(),kind=body['kind'],
                            sender=body['actor'],nonce=body.get('nonce'),amount=body['payload'].get('amount'),
                            fee=row['fees'],root=root,block=row['receipt']['block_hash'],votes=row['certificate'],
                            seal=m['seals'][i],certificate=digest(block['certificate']),
                            checkpoint=m['checkpoints'][i],receipt=m['receipts'][i],accounts=accounts))
    return dict(chain=chain.chain_id,genesis=digest(doc['genesis']),first=first,root=end,
                height=n,tip=chain.tip,state=chain.state_commitment(),outstanding_jobs=0,
                account_fields=['balance','next_nonce'],events=results)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('report.py PUBLIC_COPY FIRST_CID FINAL_CID')
    print(json.dumps(report(link.directory(Path(sys.argv[1])),*sys.argv[2:]),indent=2))
