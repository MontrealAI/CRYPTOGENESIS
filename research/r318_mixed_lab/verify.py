"""Offline replay of one independently pinned mixed-lab history, no signing."""
import argparse
from pathlib import Path
from cryptogenesis import codec
from research.operational_sovereignty.engine import exercise as e,model as m
from sovereign_compute import native
from mixed_r318 import MixedLab

def main():
    p=argparse.ArgumentParser()
    p.add_argument('history',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('--origin',required=True)
    p.add_argument('--tip',required=True)
    p.add_argument('--height',type=int,required=True)
    a=p.parse_args()
    assert a.height>0
    env=e.read(a.history/'origin')
    m.opening.compare_prior(env,e.read(a.history/'opening-prior'))
    ledger=MixedLab(env,a.origin,e.manifest(a.source))
    for h in range(1,a.height+1):
        row=e.read(a.history/str(h))
        receipt=ledger.commit(row['block'])
        e.check(codec.canonical(row)==codec.canonical(dict(receipt=receipt,block=row['block'],state=ledger.state)),'HISTORY_MISMATCH')
        total=sum(x['balance'] for x in ledger.state['accounts'].values())+native.locked_supply(ledger.state)
        e.check(total==10**18,'SUPPLY_MISMATCH')
    e.check(ledger.tip==a.tip,'TERMINAL_MISMATCH')
    print('Independently invoked replay:',ledger.height,'blocks; exact 1B TEST conserved; terminal commitment matches.')
if __name__=='__main__':
    main()
