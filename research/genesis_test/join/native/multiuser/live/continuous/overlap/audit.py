"""Replay a pinned TEST proof copy from raw CID files, with no signer or relay."""
import hashlib, json, re, sys
from pathlib import Path
from exercise import cid, raw
from port import replay


def audit(source, first, root, dest=None):
    seen=set()
    if dest is not None:
        dest.mkdir(mode=0o700)
    def read(key):
        if not re.fullmatch('bafkrei[a-z2-7]{52}',key):
            raise ValueError('Unexpected CID')
        path=source/key
        if path.is_symlink() or not path.is_file() or path.stat().st_size>1048576:
            raise ValueError('Missing or oversized object')
        data=path.read_bytes()
        if cid(data)!=key:
            raise ValueError('CID mismatch')
        if dest is not None and key not in seen:
            with (dest/key).open('xb') as f:f.write(data)
        seen.add(key)
        return json.loads(data)
    manifest=read(root)
    keys=('seals','checkpoints','receipts')
    n=len(manifest['seals'])
    if manifest['schema']!='join-native-history-1' or not n or any(len(manifest[k])!=n for k in keys):
        raise ValueError('Invalid manifest')
    doc=read(manifest['profile'])
    links=[]
    for h in range(1,n+1):
        prefix=dict(manifest,**{k:manifest[k][:h] for k in keys})
        key=cid(raw(prefix))
        if (h==1 and key!=first) or (h==n and key!=root) or read(key)!=prefix:
            raise ValueError('Wrong prefix')
        links.append(key)
    doc.update({k:[read(key) for key in manifest[k]] for k in keys})
    chain,_,rows=replay(doc,False,recover=True)
    if chain.height!=n or len(rows)!=n or chain.chain_id!=doc['chain']:
        raise ValueError('Unmatched native state')
    records=[]
    grants=set()
    for h,(row,seal) in enumerate(zip(rows,doc['seals']),1):
        item,=seal['native_block']['body']['transactions']
        txid=hashlib.sha256(raw(item)).hexdigest()
        if row['ids']!=[txid] or len(set(row['certificate']))!=3:
            raise ValueError('Unverified payment')
        body=item['body']
        rec=dict(height=h,txid=txid,root=links[h-1],kind=body['kind'])
        if h>1:
            p=body['payload']
            if body['kind']=='sponsor_account':
                if p['account'] in grants or p['amount']!=100:
                    raise ValueError('Repeated or incorrect grant')
                grants.add(p['account'])
                rec['claim']=hashlib.sha256(raw(body)).hexdigest()
            elif body['kind']=='transfer':
                if p['to']!='bob' or p['fee']!=9 or body['actor'] not in grants:
                    raise ValueError('Unexpected payment')
            else:raise ValueError('Unexpected operation')
            rec.update(amount=p['amount'],fee=p['fee'])
        records.append(rec)
    if len({r['txid'] for r in records})!=len(records):
        raise ValueError('Duplicate transaction')
    return dict(chain=chain.chain_id,objects=len(seen),blocks=records,
                balances=sorted(chain.state['accounts'][a]['balance'] for a in grants))

if __name__=='__main__':
    path,a,b,*save=sys.argv[1:]
    print(json.dumps(audit(Path(path),a,b,Path(save[0]) if save else None),indent=2))
