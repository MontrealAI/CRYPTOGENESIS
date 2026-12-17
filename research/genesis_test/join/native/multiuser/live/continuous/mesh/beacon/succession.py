"""Read two authenticated historical TEST archives with the extracted signer-free observer."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from audit import check, digest, raw, object_graph
source=HERE.parents[1]/'commission/continuity'
check(digest(source/'continuity.py')=='eed832b9693e9cc2435aefaa266cb0acdb747c27db643f5540ad4b0d34b99a6a',
      'Different transition checker')
sys.path.insert(0,str(source))
import continuity


def replay(bundle, mode, path, expected):
    doc=continuity.source(path,expected)
    parts=('seals','checkpoints','receipts')
    profile={k:doc[k] for k in ('genesis','chain','policy','pin')}
    graph,refs=object_graph(dict(profile=profile,rows=[
        dict(zip(parts,row,strict=True)) for row in zip(*(doc[k] for k in parts),strict=True)]))
    cp=doc['checkpoints'][0]
    pins=dict(chain=doc['chain'],cid=refs[0][0],height=1,pin=doc['pin'],
              tip=cp['statement']['block_id'],head=sha256(raw(cp)).hexdigest())
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)/mode
        folder.mkdir(mode=0o700)
        for key,value in graph.items():
            (folder/key).write_bytes(value)
        (folder/'pins').write_bytes(raw(pins))
        (folder/'root').write_text(refs[-1][0])
        result=json.loads(subprocess.check_output(['sh',bundle/'run.sh','check_projection',folder]))
    check(result['executed']==len(refs) and result['v1_root']==refs[-1][0] and
          result['proof']['cid']==refs[1][1] and result['v1_receipt_root']==refs[1][0]
          and result['current_balance'] is None and not result['writes'],'Different receipt or live claim')
    if mode=='registry':
        policy='1a2d58313c8635184b30bf11b332ba46180b2bfbbe14ead6298446b28bc19be8'
        report=continuity.check(port,doc,policy,mode)
        check(report['root']==refs[-1][0],'Transition audit')
        result['transitions']={key:report[key] for key in
            ('admissions','held','payouts','moves','restrictedReaderStop','state')}
    return result


if __name__=='__main__':
    base=Path(os.environ['BEACON_HOME'])/'station1'
    sys.path[:0]=[str(base),str(base/'research/genesis_test/join/native/web')]
    import port
    port.StandardCrypto.sign=port.crypto.OpenSSLCrypto.sign=port.crypto.OpenSSLCrypto.generate=continuity.refuse
    bundle,registry,legacy=map(Path,sys.argv[1:])
    r=replay(bundle,'registry',registry,'07581f1de7e0b86da65d9038becba669b3f5184e838fe761a8b79ccb140d8068')
    l=replay(bundle,'legacy',legacy,'f65b0572e1d5db3bbd8d1d53c11e31c4490b2e343f6bb10a225837395e8262cb')
    check(r['target']['chain']!=l['target']['chain'],'Expected separate histories')
    print(json.dumps(dict(registry=r,legacy=l),indent=2,sort_keys=True))
