"""Independent process, native archival readback only. Checks retained control and candidate."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from runtime import *
source=Path(sys.argv[2])
d=source/PROFILE
other=source/('historical-study' if PROFILE=='successor' else 'successor')
r=json.loads((d/'record.json').read_text())
alt=json.loads((other/'record.json').read_text())
path=d/'terminal.archive'
def load_frame(p,n):
    with p.open('rb') as f:
        for _ in range(n):next(f)
        return loads(next(f).rstrip())
c=crypto()
states=[]
def collect(l,f):
    states.append(status(l))
    if l.height==3:
        before=status(l);foreign=load_frame(other/'terminal.archive',4)
        try:l.prepare_block(foreign['body']['transactions'])
        except L.LedgerError as err:
            need('chain' in str(err).lower(),'wrong reason '+str(err))
        else:raise ValueError('accepted payment from another chain')
        need(before==status(l),'cross-origin effect')
actual=r['states'][-1]
anchor=dict(schema=1,chain_id=actual['origin'],height=4,block_id=r['states'][4]['head'])
after=open_archive(c,path,anchor,actual['head'],r['archive'],observe=collect)
need(states==r['states'] and states[-1]==status(after),'record inaccurate')
try:
    open_archive(c,path,dict(anchor,chain_id=alt['states'][0]['origin']),actual['head'],r['archive'])
except node.NodeError:pass
else:raise ValueError('foreign origin accepted')
print(PROFILE,'archive verified, alternate origin and cross-chain transfer refused at the matched H3 parent')
