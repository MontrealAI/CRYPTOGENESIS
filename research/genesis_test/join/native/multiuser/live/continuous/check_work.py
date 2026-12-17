"""Native replay of a participant Job. Reads only keyless TEST history."""
import json
import sys
from pathlib import Path

from verify import read,HERE,raw,cid,rebuild,replay,require
from cryptogenesis.codec import digest
from work_trial import SPEC,EVIDENCE,VERDICT,JOB,ROLES


def audit(data):
    require(set(data)=={'pins','root','blocks'},'Unknown fields')
    def get(k):
        b=data['blocks'][k].encode()
        require(cid(b)==k and len(b)<=1048576,'Wrong proof')
        return json.loads(b)
    m=get(data['root'])
    doc=get(m['profile'])
    keys=('seals','receipts','checkpoints')
    for name in keys:
        doc[name]=[get(k) for k in m[name]]
    chain,_,rows=replay(doc,False,recover=True)
    saved=dict(doc=doc,pins=data['pins'],root=data['root'],manifest=m,states=[dict(tip=chain.tip)])
    require(rebuild(saved)[2]==data['blocks'],'Wrong object set')
    steps=['compute']+['sponsor_account']*4+['job_commission','commerce','job_submit','job_review','job_accept','job_settle']
    require(chain.height in (7,8,9,10,11) and len(rows)==chain.height,'Wrong trial')
    people={}
    events=[]
    for h,(step,seal,row) in enumerate(zip(steps[:chain.height],doc['seals'],rows,strict=True),1):
        block=seal['native_block']['body']
        require(len(block['transactions'])==1,'Transaction count')
        body=block['transactions'][0]['body']
        p=body['payload']
        require(p.get('stage',p.get('action',body['kind']))==step,'Action')
        if 2<=h<=5:
            guest=p['account']
            require(guest.startswith('guest-') and guest not in people.values() and
                    p['amount']==100 and row['fees']==14 and row['accounts'][guest]==[100,0],'Grant')
            people[ROLES[h-2]]=guest
        if step.startswith('job_'):
            role={6:'sponsor',8:'worker',9:'reviewer',10:'sponsor',11:'worker'}[h]
            require(body['actor']==people[role] and p['input']['job']==JOB and row['fees']==3,'Job')
        root=cid(raw(dict(m,**{k:m[k][:h] for k in keys})))
        escrow=10000-sum(balance for balance,_ in row['accounts'].values())
        require(escrow==(40 if 6<=h<=10 else 0),'Escrow')
        events.append(dict(height=h,action=step,root=root,tx=row['ids'][0],receipt=m['receipts'][h-1],
                            settlement=row['settlements'][0],block=row['receipt']['block_hash'],
                            signers=row['certificate'],fee=row['fees'],escrow=escrow))
    job=chain.state['compute']['jobs'][JOB]
    require(all(job[k]==people[k] for k in ROLES),'Role binding')
    require(job['spec']==digest('join-job-text-1',['spec',SPEC]),'Spec')
    grants=sum(r['fees'] for r in rows[1:5])
    require(f'Four grants of 100 TEST each. Total {100*len(people)} TEST. Grant fees {grants} TEST.'==EVIDENCE,'Work')
    require(job['status']=={7:'open',8:'submitted',9:'approved',10:'accepted',11:'settled'}[chain.height],'Phase')
    for height,field,text in [(8,'evidence',EVIDENCE),(9,'verdict',VERDICT)]:
        if chain.height>=height:
            require(job[field]==digest('join-job-text-1',[field,text]),field)
    if chain.height==11:
        require(job['escrow']==0,'Settlement')
        expected=dict(sponsor=[54,2],worker=[134,2],reviewer=[97,1],arbiter=[100,0])
        require({k:rows[-1]['accounts'][v] for k,v in people.items()}==expected,'Final balances')
    else:
        require(job['escrow']==40,'Open Job')
    return dict(pins=data['pins'],events=events,objects=len(data['blocks']),result=EVIDENCE,
                state=job['status'],balances={k:rows[-1]['accounts'][v][0] for k,v in people.items()})


if __name__=='__main__':
    path=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'evidence/work.json.xz'
    result=audit(read(path) if path.suffix=='.xz' else json.loads(path.read_bytes()))
    print(json.dumps(result,indent=2))
