"""Correlate exactly three independent wallet request IDs with a keyless native replay."""
from hashlib import sha256
from pathlib import Path
import json
import sys


def audit(node, folder, anchor, pin, root, requests):
    live=node/'research/genesis_test/join/native/multiuser/live'
    sys.path[:0]=list(map(str,[live/'continuous/mesh',live/'continuous',live,live.parent,
                              live.parent.parent/'web',node]))
    from proof_mirror import raw, local, prefix, cid, require, PARTS
    from crosscheck import engine, observe
    from port import replay, digest
    require(__debug__ and len(requests)==len(set(requests))==3, 'Three different request IDs required')
    b=anchor.read_bytes()
    require(sha256(b).hexdigest()==pin, 'Untrusted origin')
    a=json.loads(b)
    pins=a.get('session',a)['pins']
    def obj(k):
        data=local(folder,k)
        value=json.loads(data)
        require(raw(value)==data,'Encoding')
        return value
    m=obj(root)
    require(set(m)=={'profile','schema',*PARTS} and m['schema']=='join-native-history-1'
            and 1<=len(m['seals'])<=512 and cid(prefix(m,1))==pins['cid'], 'Unsupported graph')
    doc=obj(m['profile'])
    require(doc['chain']==pins['chain'] and doc['pin']==pins['pin'] and pins['height']==1, 'Profile')
    for k in PARTS:
        require(len(m[k])==len(m['seals']), 'Missing references')
        doc[k]=[obj(id) for id in m[k]]
    engine.keyless()
    chain,_,rows=replay(doc,False,recover=True)
    require(rows[0]['receipt']['block_hash']==pins['tip'] and digest(doc['checkpoints'][0])==pins['head'],
            'Unpinned start')
    observe(pins,doc,rows)
    hits=[]
    owners=set()
    paid=[]
    for i,seal in enumerate(doc['seals']):
        for item in seal['native_block']['body']['transactions']:
            tx=item['body']
            if tx['kind']!='sponsor_account':
                continue
            q=tx['payload']
            paid.append(q['account'])
            request=sha256(raw(tx)).hexdigest()
            if request not in requests:
                continue
            who=q['account']
            require(i>0 and len(rows[i]['ids'])==1 and tx['actor']=='sponsor' and
                    who.startswith('guest-') and q['amount']==100 and q['fee']==14,'Unexpected sponsorship')
            prior=rows[i-1]['accounts']
            expected={k:v.copy() for k,v in prior.items()}
            require(who not in prior and tx['nonce']==prior['sponsor'][1], 'Reused account or nonce')
            expected[who]=[100,0]
            expected['sponsor'][0]-=114
            expected['sponsor'][1]+=1
            expected['fees'][0]+=14
            require(rows[i]['accounts']==expected and rows[i]['fees']==14,'Incorrect accounting')
            owners.add(digest(q['policy']))
            hits.append(dict(request=request,tx=rows[i]['ids'][0],height=i+1,receipt=m['receipts'][i],
                             sponsor_nonce=tx['nonce'],account=who,settlement=rows[i]['settlements'][0]))
    require(len(hits)==3 and len(owners)==3 and {h['request'] for h in hits}==set(requests)
            and all(paid.count(h['account'])==1 for h in hits),'Missing or repeated grant')
    for h in hits:
        del h['account']
    return dict(scope='Historical accounting only. Separate wallet tap and overlap evidence required.',
                chain=chain.chain_id,root=root,grants=hits,credited=300,sponsor_fees=42)


if __name__=='__main__':
    node,folder,anchor,pin,root,*requests=sys.argv[1:]
    print(json.dumps(audit(Path(node).resolve(),Path(folder),Path(anchor),pin,root,requests),indent=2))
