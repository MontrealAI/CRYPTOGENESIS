"""Reconstruct the interrupted run from public CID data. No signing state."""
from pathlib import Path
import json
import lzma
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'restart'))
from service import cid,raw,rebuild,require,replay,validate_renewal,history


def read(path):
    with lzma.open(path) as f:
        buf=f.read(24*1024*1024+1)
    require(__debug__ and len(buf)<=24*1024*1024,'Size or interpreter')
    return json.loads(buf)


def verify():
    base=read(HERE.parent/'restart/evidence/process/reader.json.xz')
    extension=read(HERE/'evidence/extension.json.xz')
    blocks=base['blocks'].copy()
    require(not set(blocks).intersection(extension['added']),'Overwritten history')
    blocks.update(extension['added'])
    def take(key):
        b=blocks[key].encode()
        require(len(b)<=1048576 and cid(b)==key,'Wrong CID')
        return json.loads(b)
    doc=None
    renewals=[]
    for h in (9,10,11):
        root=extension['roots'][str(h)]
        require(h!=9 or root==base['root'],'Base root')
        m=take(root)
        doc=take(m['profile'])
        for k in ('seals','checkpoints','receipts'):
            doc[k]=[take(i) for i in m[k]]
        chain,_,rows=replay(doc,False,recover=True)
        require(chain.height==h,'Height')
        saved=dict(doc=doc,pins=base['pins'],root=root,manifest=m,states=[dict(tip=chain.tip)])
        _,_,verified=rebuild(saved)
        require(verified.items()<=blocks.items(),'Noncanonical history')
        bundle=extension['renewals'][str(h)]
        prior=history.retained_anchor(doc['checkpoints'][-1]['statement'])
        when=bundle['statement']['issued_at']
        current=validate_renewal(saved,bundle,prior,when)
        if h==9:
            require(when>=doc['checkpoints'][-1]['statement']['valid_until'],'No expiry crossed')
        renewals.append(dict(height=h,root=root,checkpoint=cid(raw(bundle)),
                             age=when-prior['issued_at'],tip=current['block_id']))
    require(verified==blocks and len(blocks)==45,'Unreferenced or missing object')
    bodies=[s['native_block']['body']['transactions'][0]['body'] for s in doc['seals'][-2:]]
    grant,payment=bodies
    holder=payment['actor']
    require(grant['kind']=='sponsor_account' and grant['payload']['account']==holder and
            grant['payload']['amount']==100 and rows[9]['accounts'][holder]==[100,0],'Grant')
    require(payment['kind']=='transfer' and payment['payload']['to']=='bob' and
            payment['payload']['amount']==7 and rows[10]['fees']==9 and
            rows[10]['accounts'][holder]==[84,1],'Payment')
    return dict(chain=chain.chain_id,renewals=renewals,actions=[
        dict(height=h,transaction=rows[h-1]['ids'][0],signers=rows[h-1]['certificate'],
             settlement=rows[h-1]['settlements'][0],balance=rows[h-1]['accounts'][holder][0])
        for h in (10,11)])


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
