"""Recover historical information from a stopped trial. No signing or continuation."""
from pathlib import Path
import json
import sys

from reconcile import reconstruct, replay, digest


def audit(folder):
    run,doc,n=reconstruct(folder)
    chain,_,rows=replay(doc,True,recover=True)
    assert n==4*chain.height+1 and chain.height==len(run['blocks'])
    assert all(a['ids']==b['ids'] and sorted(b['voters'])==a['certificate']
               for a,b in zip(rows,run['blocks'],strict=True))
    jobs = chain.state.get('compute',{}).get('jobs',{})
    unspent = {name:v['escrow'] for name,v in jobs.items() if v['escrow']}
    circulating = sum(v[0] for v in rows[-1]['accounts'].values())
    assert circulating+sum(unspent.values())==10000
    return dict(chain=chain.chain_id,genesis=digest(doc['genesis']),height=chain.height,
                checkpoint=digest(doc['checkpoints'][-1]),tip=chain.tip,root=run['blocks'][-1]['cid'],
                blocks=n,fees=rows[-1]['accounts']['fees'][0],accountTotal=circulating,
                outstanding=unspent,authorityToResume=False)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    print(json.dumps({Path(name).name:audit(Path(name)) for name in sys.argv[1:]},indent=2))
