"""Check the actual development payment transcript, without any service, keys or journals."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import contract as c
import l1
import beacon


def verify(root):
    # This isolated development run began with the U3 plan shape and U4 launcher.
    original=l1.module('baseline',HERE.parent/'u3/contract.py')
    cfg=original.config(64,cpus=2,adapter='rotating',proof_bytes=1<<30)
    cell=list(original.programme(cfg))[1]
    c.check(cell['arm']=='ethereum' and cell['kind']=='payment' and cell['repeat']==0,'wrong smoke')
    result=l1.replay(root,cfg,cell)
    rows=result.pop('rows')
    window=c.read(root/'execution.json')['epoch']
    bound=c.read(root/'binding.json')
    records=[c.loads(line) for line in (root/'beacon.jsonl').read_bytes().splitlines()]
    post=c.read(root/'execution.json')['terminal']
    for mode in ('gap','substitution'):
        altered=records.copy()
        if mode=='gap':
            del altered[1]
        else:
            i=window*32-bound['chain']['pre']['slot']
            altered[i]=dict(altered[i],signature=records[i+1]['signature'])
        try:
            beacon.verify(bound,altered,[window],[post])
        except ValueError as e:
            c.check(str(e)==('broken signed ancestry' if mode=='gap' else 'proposal signature or assignment'),
                    'unexpected failure mode '+str(e))
        else:
            raise AssertionError('accepted '+mode)
    result.pop('balances')
    result.update(scope='private development TEST only',score=False,ubuntu=False,kind='payment',
                  offered=cell['offered'],verified=len(rows),schedule=cell['schedule'],
                  backlog_cutoff=sum(r['final_ns']>64*c.NS for r in rows),backlog_terminal=cell['offered']-len(rows),
                  rejected=['gap','substituted proposal signature'],builds=c.ETH_PINS,
                  transcript={name:c.sha(root/name) for name in
                              ['binding.json','rows.json','inclusion.json','execution.json','beacon.jsonl']})
    print(c.encode(result).decode())


if __name__=='__main__':
    verify(Path(sys.argv[1]))
