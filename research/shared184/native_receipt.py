"""Keyless replay for the separately pinned U2 control evidence."""
from pathlib import Path
from shutil import copyfileobj
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'ubuntu184/u4'),str(HERE)]
import study
import contract as c

FILES={'genesis.json','binding.json','certificates.jsonl','rows.json','original.jsonl'}
CASES=('retained','fresh')


def check_one(root):
    # Nine is the developer's affinity, never an Ubuntu allocation.
    cfg=study.config('pair',dict(logical_cpus=9,proof=1<<30,stop_free=2<<30,min_available_outside_budget=2<<30))
    cell=next(x for x in study.cells('pair') if x['method']=='native' and x['kind']=='refund' and x['repeat']==0)
    verify=study.adapter(cell).replay
    old=root/'original.jsonl'
    new=root/'certificates.jsonl'
    count=0
    with old.open('rb') as a,new.open('rb') as b:
        for before,after in zip(a,b,strict=True):
            x,y=c.loads(before),c.loads(after)
            before_box,after_box=x.pop('outboxes'),y.pop('outboxes')
            c.check(x==y and set(before_box)<=set(after_box),'control history changed')
            for role,entries in before_box.items():
                c.check(all(item in after_box[role] for item in entries),'lost original duty')
            count+=1
    c.check(count==2,'incomplete control')
    # The original evidence failure must remain reproducible.
    with TemporaryDirectory() as folder:
        prior=Path(folder)
        for n in FILES-{'original.jsonl'}:
            (prior/n).write_bytes((old if n==new.name else root/n).read_bytes())
        try:
            verify(prior,cfg,cell)
        except ValueError as e:
            c.check(str(e)=='unresolved native duty','unexpected original failure')
        else:
            raise ValueError('original outbox should be insufficient')
    r=verify(root,cfg,cell)
    totals={k:sum(row[k] for row in r['duties'].values()) for k in ('assigned','performed','included')}
    c.check(r['height']==2 and r['active']==25 and r['terminal_escrow']==0 and
            totals==dict(assigned=152,performed=152,included=104),'wrong native control')
    return dict(original=c.sha(old),augmented=c.sha(new),result=c.pin(r),duties=totals,
                identities=r['active'],terminal=r['height'],escrow=r['terminal_escrow'])


def readback(path,expected):
    c.check(c.sha(path)==expected,'incorrect control archive')
    allow={case+'/'+name for name in FILES for case in CASES}
    with TemporaryDirectory() as d, ZipFile(path) as z:
        c.check(set(z.namelist())==allow and len(z.namelist())==len(allow),'wrong control members')
        for name in sorted(allow):
            target=Path(d)/name
            target.parent.mkdir(exist_ok=True)
            with z.open(name) as src,target.open('xb') as dest:
                copyfileobj(src,dest)
        results={case:check_one(Path(d)/case) for case in CASES}
        c.check(results['retained']['augmented']!=results['fresh']['augmented'],'duplicate control')
        return results


if __name__=='__main__':
    c.check(sys.flags.isolated and __debug__ and len(sys.argv)==2,'use isolated Python and control ZIP')
    expected=c.read(HERE/'native-dev.json')
    got=readback(Path(sys.argv[1]),expected['archive'])
    c.check(got==expected['results'],'control mismatch')
    print(c.encode(got).decode())
