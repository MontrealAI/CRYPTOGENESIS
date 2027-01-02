"""Detached, no-signing verification of the separately pinned recovery profile."""
import argparse
from pathlib import Path
from recovery_profile import readback
from research.operational_sovereignty.engine import exercise as e
from sovereign_compute import native

def main():
    p=argparse.ArgumentParser()
    p.add_argument('history',type=Path);p.add_argument('source',type=Path)
    p.add_argument('--origin',required=True);p.add_argument('--tip',required=True);p.add_argument('--height',required=True,type=int)
    a=p.parse_args()
    e.check(a.height>0,'HEIGHT')
    l=readback(a.history,e.manifest(a.source),a.origin,a.height,a.tip)
    e.check(sum(x['balance'] for x in l.state['accounts'].values())+native.locked_supply(l.state)==10**18,'SUPPLY')
    print('DETACHED RECOVERY REPLAY',l.height,'blocks, exact terminal state and 1B TEST')
if __name__=='__main__':main()
