"""Replay two consecutive UI participants and all public seat/witness data."""
from pathlib import Path
import json
import sys

from verify import read, HERE, raw, cid, rebuild, replay, require, validate_renewal, history


def audit(projection, certificates):
    data=read(projection)
    require(set(data)=={'root','blocks','pins'},'Unexpected data')
    def get(key):
        b=data['blocks'][key].encode()
        require(cid(b)==key and len(b)<=1048576,'Proof mismatch')
        return json.loads(b)
    m=get(data['root'])
    doc=get(m['profile'])
    for k in ('receipts','seals','checkpoints'):
        doc[k]=[get(ref) for ref in m[k]]
    chain,_,rows=replay(doc,False,recover=True)
    saved=dict(doc=doc,pins=data['pins'],manifest=m,root=data['root'],states=[dict(tip=chain.tip)])
    require(rebuild(saved)[2]==data['blocks'],'Unexpected object or root')
    steps=['compute','job_commission','job_submit','job_review','job_accept','job_settle',
           'sponsor_account','transfer','sponsor_account','transfer','transfer']
    require(chain.height==len(steps) and len(rows)==len(steps),'Height')
    events=[]
    holders=[]
    total=0
    for h,(seal,row,step) in enumerate(zip(doc['seals'],rows,steps,strict=True),1):
        body=seal['native_block']['body']['transactions'][0]['body']
        p=body['payload']
        require(p.get('stage',p.get('action',body['kind']))==step,'Action')
        prefix=dict(m,**{k:m[k][:h] for k in ('seals','checkpoints','receipts')})
        root=cid(raw(prefix))
        require(get(root)==prefix,'Prefix')
        total+=row['fees']
        escrow=10000-sum(a[0] for a in row['accounts'].values())
        require(escrow==(40 if 2<=h<6 else 0),'Escrow')
        if h in (7,9):
            account=p['account']
            require(p['amount']==100 and account.startswith('guest-') and account not in holders,'Grant')
            holders.append(account)
            require(row['accounts'][account]==[100,0],'Balance after grant')
        if h in (8,10,11):
            require(body['actor']==holders[-1] and p['to']=='bob' and
                    p['amount']==(5 if h==11 else 7) and row['fees']==9,'Payment')
            require(row['accounts'][holders[-1]]==([70,2] if h==11 else [84,1]),'Balance')
        if h>=8:
            require(row['accounts'][holders[0]]==[84,1],'First wallet changed')
        events.append(dict(height=h,action=step,root=root,block=row['receipt']['block_hash'],
                           tx=row['ids'][0],settlement=row['settlements'][0],certificate=row['certificate'],
                           fee=row['fees'],escrow=escrow))
    require(rows[-1]['accounts']['fees'][0]==total,'Fees')
    require([j['status'] for j in chain.state['compute']['jobs'].values()]==['settled'],'Settlement')
    renewals=[]
    for bundle in read(certificates):
        s=bundle['statement']
        h=s['height']
        require(6<=h<=11,'Renewal height')
        base=history.retained_anchor(doc['checkpoints'][h-1]['statement'])
        partial=dict(doc,checkpoints=doc['checkpoints'][:h],seals=doc['seals'][:h])
        check=validate_renewal(dict(saved,doc=partial),bundle,base,s['issued_at'])
        renewals.append(dict(height=h,cid=cid(raw(bundle)),issued=check['issued_at']))
    require({x['height'] for x in renewals}==set(range(6,12)),'Incomplete renewals')
    return dict(chain=chain.chain_id,pins=data['pins'],events=events,fees=total,
                objects=len(data['blocks']),renewals=renewals)


if __name__=='__main__':
    base=HERE/'evidence'
    print(json.dumps(audit(base/'flow.json.xz',base/'witness.json.xz'),indent=2))
