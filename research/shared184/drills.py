"""Replay the three frozen 25-identity Debian TEST controls using public bytes only."""
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'ubuntu184'/'u4'),str(HERE)]
import contract as c
import study
from outcomes import quantiles

ARMS = {'single':0,'loss':24,'halt':25}
FILES = ('binding.json','launch.json','finish.json','rows.json','blocks.jsonl')


def summary(folder, cell, cfg):
    result = study.adapter(cell).replay(folder,cfg,cell)
    import shared_replay
    native = shared_replay.replay(folder,embedded=True)
    rows = result['rows']
    f = result['outage']
    failure = None
    if f:
        failure = {k:f[k] for k in ('height','halt_ns','commit_ns','restart_ns','recovery_ns') if k in f}
        failure['reachable'] = len(f['available']) if 'available' in f else 25-len(f['absent'])
        c.check(result['settlements']=={'settled':1,'refunded':1},'obligation mismatch')
    stamps = ['due_ns','sent_ns','included_ns','verified_ns','final_ns']
    phases = {a[:-3]+'_to_'+b[:-3]:quantiles([r[b]-r[a] for r in rows])
              for a,b in zip(stamps,stamps[1:])}
    return dict(replay=c.pin(result),native_receipt=native['receipt'],nodes=native['nodes'],
                signer_processes=native['workers'],sites=native['sites'],duty_totals=result['duties'],
                terminal_escrow=result['terminal_escrow'],settlements=result['settlements'],outage=failure,
                height=result['height'],tip=result['tip'],active=result['active'],latency=phases,
                metrics=native['metrics'],schedule=cell['schedule'])


def verify(path, expected):
    c.check(c.sha(path)==expected,'archive digest mismatch')
    cfg = study.config('pair',dict(logical_cpus=9,proof=1<<30,stop_free=2<<30,
                                   min_available_outside_budget=2<<30))
    cells = list(study.cells('pair'))
    with TemporaryDirectory() as temp, ZipFile(path) as z:
        files = [f'{a}/{name}' for a in ARMS for name in FILES]
        c.check(sorted(z.namelist())==sorted(files),'unexpected ZIP inventory')
        for a in ARMS:
            (Path(temp)/a).mkdir()
        for name in files:
            with z.open(name) as src, (Path(temp)/name).open('xb') as dst:
                shutil.copyfileobj(src,dst)
        arms = {a:summary(Path(temp)/a,cells[i],cfg) for a,i in ARMS.items()}
        c.check(c.sha(path)==expected,'archive changed')
        return dict(scope='Debian TEST adapter controls only',archive=expected,bytes=path.stat().st_size,arms=arms)


if __name__=='__main__':
    reference = c.read(HERE/'drills.json')
    receipt = verify(Path(sys.argv[1]),reference['archive'])
    c.check(c.encode(receipt)==c.encode(reference),'changed replay')
    print(c.encode(receipt).decode())
    print('Verified replay SHA-256',c.pin(receipt))
