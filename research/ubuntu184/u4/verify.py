"""Independent signer-free readback. Requires the externally recorded approval and receipt digests."""
from pathlib import Path
import os
import sys
import tempfile
from zipfile import ZipFile
from shutil import copyfileobj

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import batch
import runner
import contract as c
from contract import check, read, sha, pin


def restore(archive, dest, arm):
    expected=runner.COMMON|runner.FILES[arm]|{'index.json','worker.json'}
    with ZipFile(archive) as z:
        check(len(z.namelist())==len(expected) and set(z.namelist())==expected,'foreign archive entry')
        for name in sorted(expected):
            with z.open(name) as f,(dest/name).open('xb') as out:
                copyfileobj(f,out)


def verify(root,approval,terminal):
    check(sha(root/'approval.json')==approval and read(root/'approval.json')['plan']==sha(HERE/'plan.json')
          and read(HERE/'plan.json')==batch.profiles(),'approval or programme mismatch')
    batch.predecessors(root)
    runner.assets(root/'runtime.whl',None)
    boundary=(0,set())
    cpus=read(root/'approval.json')['cpus']
    prior=approval
    completed=[]
    history=[]
    for index in range(len(c.RUNGS)*24):
        receipt=root/f'receipt-{index:03}.json'
        row=read(receipt)
        n=c.RUNGS[index//24]
        i=index%24
        if i==0:
            stage=read(root/f'stage-{n}.json')
            profile=read(HERE/'plan.json')['profiles'][index//24]
            check(stage['prior']==prior and stage['limits']==batch.size(profile,stage['ram'],stage['free'],
                  len(cpus),history),'changed allocation')
            history=[]
            completed=[]
            plan=c.freeze(c.config(n,stage['limits']))
        run=root/f'arm-{index:03}'
        archive=run/'proof.zip'
        saved=read(run/'verified.json')
        check(saved['host']['cpus']==cpus,'CPU selection changed')
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            dest=Path(tmp)
            check(sha(archive)==row['archive'] and sha(run/'verified.json')==row['receipt'],'changed receipt or archive')
            restore(archive,dest,plan['cells'][i]['arm'])
            check(c.encode(row)==c.encode(batch.arm_receipt(run,plan,i,prior,approval,dest)),'receipt mismatch')
            got=runner.replay(dest,row['evidence'])
            check(all(c.encode(saved[k])==c.encode(v) for k,v in got.items()),'replay differs')
        completed.append(got)
        c.ensure_serial(completed,plan)
        boundary=batch.advance(got,boundary)
        history.append(row)
        prior=sha(receipt)
        if prior==terminal:
            print(c.encode(dict(verified_arms=index+1,last_receipt=prior,complete_stages=(index+1)//24,
                                comparison='NOT COMPARABLE',score=False)).decode())
            return
    raise ValueError('terminal digest absent')


if __name__=='__main__':
    check(len(sys.argv)==3 and sys.flags.isolated and os.getuid()!=0,'isolated owner required')
    verify(Path(os.environ['APPROVED_SSD_WORKSPACE']),*sys.argv[1:])
