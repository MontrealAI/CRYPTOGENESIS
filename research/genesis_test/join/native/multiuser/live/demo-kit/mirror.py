"""Read-only TEST mirror. Verify every object against the published index and replay natively."""
from pathlib import Path
import base64, hashlib, json, sys, urllib.request, os
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here/'lib'),str(here/'repo')]
sodium=here/'lib/libsodium.so.23'
if hashlib.sha256(sodium.read_bytes()).hexdigest()!='85e2e494494f4f50c4b6d2b4ae90e885da1bfdefd52c4cc5767fd10abff62505':
    raise ValueError('Native library digest mismatch')
os.environ['CRYPTOGENESIS_LIBSODIUM']=str(sodium)
from port import replay,digest

def cid(b):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(b).digest()).decode().lower().rstrip('=')

def verify(folder,source=None):
    if not __debug__: raise ValueError('Use normal Python')
    proof=json.loads((here/'index.json').read_bytes())
    keys=proof['objects']
    def read(k):
        if k not in keys: raise ValueError('Unknown proof')
        if source:
            with urllib.request.urlopen(source.rstrip('/')+'/ipfs/'+k+'?format=raw',timeout=15) as f:
                b=f.read(1048577)
                if f.url.split('?')[0]!=source.rstrip('/')+'/ipfs/'+k: raise ValueError('Redirect')
        else: b=(folder/k).read_bytes()
        if len(b)>1048576 or cid(b)!=k: raise ValueError('Bad CID '+k)
        if source: (folder/k).write_bytes(b)
        return json.loads(b)
    if source: folder.mkdir(mode=0o700)
    objects={k:read(k) for k in keys}
    root=proof['root']
    m=objects[root]
    doc=objects[m['profile']].copy()
    parts=('seals','receipts','checkpoints')
    for name in parts: doc[name]=[objects[k] for k in m[name]]
    chain,_,rows=replay(doc,False,recover=True)
    pins=proof['pins']
    if (chain.chain_id!=pins['chain'] or doc['pin']!=pins['pin'] or pins['head']!=digest(doc['checkpoints'][0])
            or pins['tip']!=rows[0]['receipt']['block_hash'] or chain.height!=len(proof['events'])):
        raise ValueError('Wrong chain')
    used={m['profile']}
    for i,(e,r) in enumerate(zip(proof['events'],rows,strict=True),1):
        prefix=dict(m,**{k:m[k][:i] for k in parts})
        if (objects[e['root']]!=prefix or (i==1 and e['root']!=pins['cid']) or e['height']!=i
            or e['block']!=r['receipt']['block_hash'] or e['receipt']!=m['receipts'][i-1]
            or r['settlements']!=[e['settlement']] or r['fees']!=e['fee']
            or r['ids']!=[e['tx']] or len(r['certificate'])<3 or r['certificate']!=e['signers']):
            raise ValueError('Incorrect receipt')
        used.add(e['root'])
        used.update(prefix[k][-1] for k in parts)
        print(i,e['tx'],e['receipt'])
    if used!=set(keys) or proof['events'][-1]['root']!=root: raise ValueError('Object set')
    print('Verified',chain.height,'blocks',len(used),'objects',root)

if __name__=='__main__':
    if len(sys.argv)==1: verify(here/'ipfs')
    elif len(sys.argv)==3: verify(Path(sys.argv[2]),sys.argv[1])
    else: sys.exit('mirror.py [http://127.0.0.1:8091 NEW_EMPTY_DESTINATION]')
