"""Reconcile recorded IDs against public, natively executed TEST proofs. No writes."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from proof_mirror import PARTS, local, prefix, raw, cid, require
from port import replay
from crosscheck import engine, observe
from cryptogenesis.codec import canonical
from hashlib import sha256


def reconcile(folder, pins, root, old, pending):
    require(__debug__ and old != pending, 'Distinct receipts required')
    def get(key):
        data = local(folder,key)
        value = json.loads(data)
        require(raw(value)==data,'Noncanonical')
        return value
    manifest = get(root)
    require(manifest['schema']=='join-native-history-1' and set(manifest)=={'profile','schema',*PARTS}
            and 1<=len(manifest['seals'])<=512,'Manifest')
    doc = get(manifest['profile'])
    require(set(doc)=={'chain','genesis','pin','policy'} and doc['chain']==pins['chain'] and
            doc['pin']==pins['pin'] and cid(prefix(manifest,1))==pins['cid'],'Network')
    for k in PARTS:
        require(len(manifest[k])==len(manifest['seals']),'Length')
        doc[k]=[get(id) for id in manifest[k]]
    engine.keyless()
    chain,_,rows=replay(doc,False,recover=True)
    require(chain.height==len(rows) and pins['height']==1 and
            rows[0]['receipt']['block_hash']==pins['tip'] and
            sha256(canonical(doc['checkpoints'][0])).hexdigest()==pins['head'],'Origin')
    observe(pins,doc,rows)
    def find(txid):
        hits=[i for i,row in enumerate(rows) if txid in row['ids']]
        require(len(hits)==1,'Missing or repeated receipt')
        i=hits[0]
        r=rows[i]
        j=r['ids'].index(txid)
        return i,dict(tx=txid,height=i+1,receipt=manifest['receipts'][i],
                      root=cid(prefix(manifest,i+1)),settlement=r['settlements'][j],
                      certificate=r['certificate'],block=r['receipt']['block_hash'])
    h,prior=find(old)
    i,payment=find(pending)
    require(h<i and rows[i]['ids']==[pending],'Expected later single payment')
    body=doc['seals'][i]['native_block']['body']['transactions'][0]['body']
    require(body['kind']=='transfer','Not a payment')
    sender=body['actor']
    payload=body['payload']
    dest,amount,fee=payload['to'],payload['amount'],payload['fee']
    require(len({sender,dest,'fees'})==3 and fee==rows[i]['fees']==9,'Unsupported payment')
    before=rows[i-1]['accounts']
    after=rows[i]['accounts']
    expected={k:v.copy() for k,v in before.items()}
    expected[sender][0]-=amount+fee
    expected[sender][1]+=1
    expected[dest][0]+=amount
    expected['fees'][0]+=fee
    require(expected==after and body['nonce']==before[sender][1],'Payment deltas')
    return dict(chain=pins['chain'],root=root,old=prior,payment=payment,occurrences=1,
                amount=amount,fee=fee,sender=[before[sender],after[sender]],
                recipient=[before[dest],after[dest]],collector=[before['fees'],after['fees']],
                scope='Historical accounting only. No device, path or outage attestation.')


if __name__=='__main__':
    folder,trust,digest,root,old,pending=sys.argv[1:]
    trust=Path(trust).read_bytes()
    require(sha256(trust).hexdigest()==digest,'Wrong anchor')
    data=json.loads(trust)
    pins=data.get('session',data)['pins']
    print(json.dumps(reconcile(Path(folder),pins,root,old,pending),indent=2))
