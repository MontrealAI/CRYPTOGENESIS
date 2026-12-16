"""Replay participant balances and look up exact signed Job retries without a signer."""
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from check_work import audit,read,raw,require,replay,ROLES,JOB
from intake import consume,request_id
from service import write


def balances(height):
    expected=dict(sponsor=[57,1],worker=[100,0],reviewer=[100,0],arbiter=[100,0])
    if height>=8:
        expected['worker']=[97,1]
    if height>=9:
        expected['reviewer']=[97,1]
    if height>=10:
        expected['sponsor']=[54,2]
    if height==11:
        expected['worker']=[134,2]
    return expected


async def retry(doc,tx,record):
    # Pass no signer or submission endpoint. A duplicate must finish at lookup.
    key=request_id('intent',tx)
    require(key==record['tx'],'Changed ID')
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        write(path/'inbox',raw(dict(id=key,key='intent',item=tx)))
        changed=await consume(None,dict(doc=doc),path,{}, {},None,write)
        found=json.loads((path/'response').read_bytes())
        require(not changed and not (path/'inbox').exists() and
                found==dict(id=key,tx=key,status='verified',height=record['height']),'Retry effect')


async def check(data):
    report=audit(data)
    def get(k):
        return json.loads(data['blocks'][k])
    manifest=get(data['root'])
    doc=get(manifest['profile'])
    keys=('receipts','checkpoints','seals')
    for k in keys:
        doc[k]=[get(i) for i in manifest[k]]
    stages=[]
    people={role:doc['seals'][i]['native_block']['body']['transactions'][0]['body']['payload']['account']
            for i,role in enumerate(ROLES,1)}
    prev=None
    payouts=0
    for h in range(6,len(doc['seals'])+1):
        prefix={k:(v[:h] if k in keys else v) for k,v in doc.items()}
        chain,_,rows=replay(prefix,False,recover=True)
        job=chain.state['compute']['jobs'][JOB]
        expected=('open','open','submitted','approved','accepted','settled')[h-6]
        require(job['status']==expected and job['escrow']==(0 if h==11 else 40),'Incorrect release')
        if h==7:
            require(job==prev,'Job changed at Commerce admission')
        accounts={k:rows[-1]['accounts'][who] for k,who in people.items()}
        require(accounts==balances(h),'Unexpected debit, credit or nonce')
        row=report['events'][h-1]
        if prev and prev['escrow']!=job['escrow']:
            delta=accounts['worker'][0]-stages[-1]['accounts']['worker'][0]
            require(prev['status']=='accepted' and row['action']=='job_settle' and
                    delta+row['fee']==prev['escrow'] and payouts==0,'Unexpected settlement')
            payouts+=1
        prev=job
        stages.append(dict(height=h,state=expected,escrow=job['escrow'],accounts=accounts))
        if h!=7:
            item=prefix['seals'][-1]['native_block']['body']['transactions'][0]
            await retry(prefix,item,row)
            if h<len(doc['seals']):
                await retry(doc,item,row)
    return dict(root=data['root'],balances_and_nonces=stages,duplicate_lookup='verified without signing',
                payouts=payouts)


if __name__=='__main__':
    print(json.dumps(asyncio.run(check(read(Path(sys.argv[1])))),indent=2))
