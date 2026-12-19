"""Exercise the original verifier on altered histories after a trusted positive replay."""
from pathlib import Path
from copy import deepcopy
import sys
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base/'audit'),str(base/'baseline')]
from review import read,replay
data,proof,reported,pins=[read(base/(k+'.json')) for k in ['history','browser','replay','pins']]
def trial(name,mutate):
    d=deepcopy(data)
    mutate(d)
    try: replay(d,proof,reported,pins)
    except ValueError as e: print(name,type(e).__name__,str(e)[:95])
    else: raise RuntimeError('Accepted '+name)
def certificate(d): return d['seals'][-1]['native_block']['certificate']
def corrupt(d):
    sig=next(iter(certificate(d).values()))
    key=next(iter(sig))
    sig[key]=('A' if sig[key][0]!='A' else 'B')+sig[key][1:]
trial('wrong chain',lambda d:d.update(chain='0'*64))
trial('receipt',lambda d:d['receipts'][-1][0].update(packet={}))
trial('insufficient quorum',lambda d:certificate(d).popitem())
trial('signature',corrupt)
