"""Verify payment of settled earnings on the original certified participant history."""
import json
from pathlib import Path
import sys
from check_work import audit,read,cid,raw,replay,rebuild,require,JOB

KEYS=('seals','checkpoints','receipts')


def prefix(data,height):
    m=json.loads(data['blocks'][data['root']])
    require(len(m['seals'])>=height>0,'Wrong height')
    keep={m['profile']}
    for h in range(1,height+1):
        short=dict(m,**{k:m[k][:h] for k in KEYS})
        root=cid(raw(short))
        keep.add(root)
        keep.update(short[k][-1] for k in KEYS)
    return dict(root=root,pins=data['pins'],blocks={k:data['blocks'][k] for k in sorted(keep)})


def payments(data):
    before=prefix(data,11)
    origin=audit(before)
    require(origin['state']=='settled','Job not settled')
    def get(key):
        buf=data['blocks'][key].encode()
        require(len(buf)<=1048576 and cid(buf)==key,'Wrong object')
        return json.loads(buf)
    require(set(data)=={'blocks','root','pins'},'Unknown fields')
    m=get(data['root'])
    doc=get(m['profile'])
    for k in KEYS:
        doc[k]=[get(key) for key in m[k]]
    chain,_,rows=replay(doc,False,recover=True)
    saved=dict(doc=doc,pins=data['pins'],root=data['root'],manifest=m,states=[dict(tip=chain.tip)])
    require(rebuild(saved)[2]==data['blocks'] and chain.height in (12,13),'Wrong extension')
    job=chain.state['compute']['jobs'][JOB]
    worker=job['worker']
    require(job['status']=='settled' and job['escrow']==0,'Settlement changed')
    for h in range(12,chain.height+1):
        row=rows[h-1]
        prior=rows[h-2]['accounts']
        now=row['accounts']
        body=doc['seals'][h-1]['native_block']['body']['transactions'][0]['body']
        amount,balance=(7,118) if h==12 else (5,104)
        require(body['kind']=='transfer' and body['actor']==worker and body['payload']['to']=='bob'
                and body['payload']['amount']==amount and row['fees']==9,'Unexpected payment')
        require(now[worker]==[balance,h-9] and prior[worker][0]-balance==amount+9 and
                now['bob'][0]-prior['bob'][0]==amount and now['fees'][0]-prior['fees'][0]==9,'Wrong credit')
        require(all(now[k]==v for k,v in prior.items() if k not in (worker,'bob','fees'))
                and sum(a[0] for a in now.values())==10000,'Unexpected state effect')
        origin['events'].append(dict(height=h,action='transfer',root=prefix(data,h)['root'],
            tx=row['ids'][0],receipt=m['receipts'][h-1],settlement=row['settlements'][0],
            block=row['receipt']['block_hash'],signers=row['certificate'],fee=9,escrow=0,
            to='bob',amount=amount,worker_balance=balance))
    origin['balances']['worker']=rows[-1]['accounts'][worker][0]
    origin['objects']=len(data['blocks'])
    return origin


def continuation(base,tail):
    require(set(tail)=={'parent','root','blocks'} and tail['parent']==base['root'],'Wrong parent')
    require(not set(tail['blocks']).intersection(base['blocks']),'Existing CID overwritten')
    merged=dict(base,root=tail['root'],blocks={**base['blocks'],**tail['blocks']})
    require(prefix(merged,11)==base,'History does not extend the settled Job')
    return merged


def load(path):
    data=read(path)
    if 'parent' in data:
        base=read(Path(__file__).parent/'evidence/work-settled.json.xz')
        data=continuation(base,data)
    return data


if __name__=='__main__':
    data=load(Path(sys.argv[1]))
    print(json.dumps(payments(data),indent=2))
    if len(sys.argv)==3:
        import lzma
        base=read(Path(__file__).parent/'evidence/work-settled.json.xz')
        tail=dict(parent=base['root'],root=data['root'],
                  blocks={k:v for k,v in data['blocks'].items() if k not in base['blocks']})
        require(continuation(base,tail)==data,'Changed prefix')
        with lzma.open(sys.argv[2],'xb',preset=2) as f:
            f.write(raw(tail))
