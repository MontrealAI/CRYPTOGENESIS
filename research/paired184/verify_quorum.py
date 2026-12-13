"""Verify the Debian supplement control. No physical or hosted credit."""
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'ubuntu184/u4'))
import study
import contract as c

ARCHIVE='12458081417175af1b9aa27a4bd68fc47e3378844aa70ee892e56baffdf1ccb7'
REPLAY='decf99e7a95567bc5ec0ed7c464149555431cedd266281e22f70dbe6fc4b1390'


def verify(path):
    c.check(c.sha(path)==ARCHIVE,'wrong original control')
    cfg=study.config('quorum',dict(logical_cpus=9,proof=1<<30,stop_free=2<<30,
                                    min_available_outside_budget=2<<30))
    cell,=list(study.cells('quorum'))
    with TemporaryDirectory() as temp,ZipFile(path) as z:
        files=['binding.json','launch.json','finish.json','blocks.jsonl','rows.json']
        c.check(z.namelist()==files,'changed inventory')
        for name in files:
            with z.open(name) as src,(Path(temp)/name).open('xb') as dst:
                shutil.copyfileobj(src,dst)
        result=study.adapter(cell).replay(Path(temp),cfg,cell)
        f=result['outage']
        c.check(c.sha(path)==ARCHIVE and c.pin(result)==REPLAY,'replay drift')
        c.check(len(f['available'])==15 and f['height']==3 and result['active']==25 and
                result['height']==8 and result['terminal_escrow']==0 and len(result['rows'])==3
                and result['settlements']==dict(settled=1,refunded=1),'recovery mismatch')
        return dict(scope='Debian TEST split adapter only',physical_credit=False,hosted_credit=False,
                    archive=ARCHIVE,replay=REPLAY,observed=result['active'],duties=result['duties'],
                    recovery_ns=f['recovery_ns'],reachable=15,quorum=result['quorum'],
                    terminal=result['height'],tip=result['tip'],escrow=0,settlements=result['settlements'])


if __name__=='__main__':
    c.check(sys.flags.isolated and __debug__,'use isolated installed Python')
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
