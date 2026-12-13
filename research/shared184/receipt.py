"""Recompute the development results with just the public TEST transcripts."""
import json
from pathlib import Path
from shutil import copyfileobj
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from common import (ComponentCrypto,LIB,StandardNativeLedger,c,check,encode,loads,
                    native,pin,plan,seal_for,sha,workload)
from qualification.unified_network import verify_certified
from shared_replay import replay

FILES={'launch.json','blocks.jsonl','finish.json'}
PREFIX={'launch.json','blocks.jsonl','seal-6'}
REJOIN={'launch.json','blocks.jsonl','seal-3','heads.json'}


def adverse(root,h=6):
    # Earlier builds stopped at h6 and h3. Only the certificates and the
    # state transitions can be credited. No assertion of durable convergence.
    launch=c.read(root/'launch.json')
    chain=StandardNativeLedger(launch['genesis'],ComponentCrypto(LIB))
    balances,jobs=native.model(chain.genesis,25)
    rows,_=workload('loss',0)
    actions=[step for row in rows for step in plan.native_actions(row)]
    with (root/'blocks.jsonl').open('rb') as f:
        for line,step in zip(f,actions[:h-1],strict=True):
            obj=loads(line)
            roles=sorted(chain._state['validators'])
            seal=seal_for(obj['anchor'],obj['body'],obj['votes'],roles)
            child=verify_certified(chain,seal)
            native.check_step(chain,seal,step,balances,jobs,certified=child)
            chain=child
    seal=c.read(root/f'seal-{h}')
    child=verify_certified(chain,seal)
    native.check_step(chain,seal,actions[h-1],balances,jobs,certified=child)
    check(child.height==h and h in (3,6) and actions[5][1]=='job_settle','adverse record')
    if h==3:
        heads=c.read(root/'heads.json')
        check(heads==[[3,child.tip]]*3+[[2,chain.tip]]*2,'reported replica tips')
    return dict(qualification='HOLD',tape_height=chain.height,certified=child.height,tip=child.tip,
                received={name:sha(root/name) for name in (PREFIX if h==6 else REJOIN)},complete=False)


def inspect(directory):
    report={'interrupted':adverse(directory/'interrupted'),'rejoin':adverse(directory/'rejoin',3)}
    for name,kind,nodes,workers in [('single','compact',1,1),('loss','loss',5,25),('halt','fault',5,25)]:
        result=replay(directory/name)
        check((result['kind'],result['nodes'],result['workers'],result['active'],result['height'])==
              (kind,nodes,workers,25,8),'development case mismatch')
        check(sum(result['performed'].values())==(593 if kind=='loss' else 608)
              and sum(result['included'].values())==416,'duty count')
        result.pop('outage')
        report[name]=result
    return report


def verify(path):
    ref=c.read(HERE/'dev-receipts.json')
    check(sha(path)==ref['archive'],'archive digest')
    names={folder+'/'+f for folder in ref['results']
           for f in (PREFIX if folder=='interrupted' else REJOIN if folder=='rejoin' else FILES)}
    with TemporaryDirectory() as d, ZipFile(path) as z:
        check(set(z.namelist())==names and len(z.namelist())==len(names),'unexpected evidence')
        for name in sorted(names):
            target=Path(d)/name
            target.parent.mkdir(exist_ok=True)
            with z.open(name) as src,target.open('xb') as out:
                copyfileobj(src,out)
        report=inspect(Path(d))
        check(encode(report)==encode(ref['results']),'receipt mismatch')
        return {k:pin(v) for k,v in report.items()}


if __name__=='__main__':
    check(sys.flags.isolated and __debug__ and len(sys.argv)==2,'use isolated Python and evidence ZIP')
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True))
