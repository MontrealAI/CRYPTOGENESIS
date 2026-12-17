"""Offline verification of the public CID set for the two-process wallet test."""
from pathlib import Path
import json
import lzma
import sys
from service import cid, raw, rebuild, replay, require


def audit(path, *, expected_height=9):
    opener=lzma.open if path.suffix=='.xz' else open
    with opener(path,'rb') as f:
        data=f.read(24*1024*1024+1)
    require(__debug__ and len(data)<=24*1024*1024,'Unexpected size or interpreter')
    reader=json.loads(data)
    require(set(reader)=={'pins','root','blocks'},'Unexpected projection')
    blocks=reader['blocks']
    def take(key):
        b=blocks[key].encode()
        require(cid(b)==key and len(b)<=1048576,'Wrong proof CID')
        return json.loads(b)
    m=take(reader['root'])
    doc=take(m['profile'])
    for k in ('seals','receipts','checkpoints'):
        doc[k]=[take(i) for i in m[k]]
    chain,_,rows=replay(doc,False,recover=True)
    saved=dict(doc=doc,pins=reader['pins'],manifest=m,root=reader['root'],states=[dict(tip=chain.tip)])
    require(rebuild(saved)[2]==blocks,'Proof set mismatch')
    require(expected_height in (8,9) and chain.height==len(rows)==expected_height,'Unexpected length')
    steps=['compute','job_commission','job_submit','job_review','job_accept','job_settle',
           'sponsor_account','transfer','transfer'][:expected_height]
    events=[]
    total=0
    for h,(seal,row,step) in enumerate(zip(doc['seals'],rows,steps,strict=True),1):
        body=seal['native_block']['body']['transactions'][0]['body']
        p=body['payload']
        action=p.get('stage',p.get('action',body['kind']))
        require(action==step,'Action order')
        prefix=dict(m,**{k:m[k][:h] for k in ('seals','checkpoints','receipts')})
        root=cid(raw(prefix))
        require(take(root)==prefix,'Invalid prefix')
        total+=row['fees']
        escrow=10000-sum(a[0] for a in row['accounts'].values())
        require(escrow==(40 if 2<=h<6 else 0),'Escrow')
        if h==7:
            holder=p['account']
            require(p['amount']==100 and holder.startswith('guest-'),'Grant')
        if h>7:
            require(body['actor']==holder and p['to']=='bob' and
                    p['amount']==(7 if h==8 else 5) and row['fees']==9,'Payment')
        if h>=7:
            require(row['accounts'][holder]==[{7:100,8:84,9:70}[h],h-7],'Balance')
        events.append(dict(height=h,action=action,root=root,block=row['receipt']['block_hash'],
                           tx=row['ids'][0],settlement=row['settlements'][0],certificate=row['certificate'],
                           fee=row['fees'],escrow=escrow))
    require(rows[-1]['accounts']['fees'][0]==total,'Fees')
    require([j['status'] for j in chain.state['compute']['jobs'].values()]==['settled'],'Job')
    return dict(chain=chain.chain_id,pins=reader['pins'],events=events,fees=total,objects=len(blocks))


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
