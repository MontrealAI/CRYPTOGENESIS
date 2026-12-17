"""Independent no-signing checks of the #200 and #204 historical controls."""
import hashlib,json,lzma,sys,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from exercise import raw,cid
from port import replay
import reconcile

def require_file(path,digest):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError('Wrong input '+path.name)

def legacy(path):
    require_file(path,'e3b39fd21360e61e5b133f45ee8bcaeefbd574cde2242350c7c744b5358041a9')
    doc=json.loads(lzma.decompress(path.read_bytes()))
    chain,_,rows=replay(doc,False,recover=True)
    assert chain.height==len(rows)==4
    ops=[seal['native_block']['body']['transactions'][0]['body'] for seal in doc['seals']]
    assert [op['kind'] for op in ops].count('sponsor_account')==1
    who=ops[1]['payload']['account']
    assert [r['accounts'][who][0] for r in rows[1:]]==[100,107,93]
    assert ops[-1]['actor']==who and ops[-1]['payload']['amount']==5 and rows[-1]['fees']==9
    ids=[r['ids'][0] for r in rows]
    assert ids[1]=='04ca016313e3f5a0b64d96dce195b7a1f4c0102ae75f7c09868b9dc0fd7db671'
    assert ids[-1]=='506f0f5b18db2ecae343a6e375bc1981e42ff0f6efe832a167bce1800aec768d'
    assert len(set(ids))==len(ids)
    receipts=[cid(raw(x)) for x in doc['receipts']]
    assert receipts[1]=='bafkreietqtlsdvxhvpm6db3zurvxjpyxvu3bime6ntqbkrrpzrhx4hehie'
    assert receipts[-1]=='bafkreigctuqez2omj62lmgzg3nqd5yfqpltljthd45kuya7kacezsdcmq4'
    print('LEGACY-REPLAY',chain.chain_id)
    for i in (1,3):print('RECEIPT',i+1,ids[i],receipts[i])
    print('SYNTHETIC-ONLY 100 107 93')

def journey(path):
    require_file(path,'12ff1a8765299e16e8e96b8f88ce17762f1cf5a5e520edd0c9d74bbb32224e8d')
    require_file(Path(reconcile.__file__),'d9e5f83075e0a3106588201395470962f3121fb1ddde8fcb65d8e37d5ae6cf88')
    with TemporaryDirectory() as tmp, zipfile.ZipFile(path) as archive:
        archive.extractall(tmp,[k for k in archive.namelist() if k.startswith('history/')])
        d=Path(tmp)/'history'
        require_file(d/'reconciliation.json','bfe1edcf5b51ec7d1d0cc74babe9cead0a4188db7031f734056f29451aabaa73')
        report=reconcile.inspect(d)
        assert report==json.loads((d/'reconciliation.json').read_bytes())
        rows=json.loads((d/'run.json').read_bytes())['blocks']
        print('JOURNEY-REPLAY',report['chain'])
        for h in (8,10,11,14,15,21,23,26,27):
            print('BLOCK',h,report['events'][h-1]['action'],rows[h-1]['ids'][0],rows[h-1]['cid'])
        print('OBJECTS',report['inventory'],'SUPPLY',report['supply'],'FEES',report['fees'],
              'OPEN',len(report['outstanding']),'DUPLICATES-REFUSED',len(report['refusals']))

if __name__=='__main__':
    if not __debug__: raise SystemExit('Enable assertions')
    legacy(Path(sys.argv[1]))
    journey(Path(sys.argv[2]))
