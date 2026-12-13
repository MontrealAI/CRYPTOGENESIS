"""Recheck the same signed five-step TEST Job on three 25-role deployments."""
from pathlib import Path
import sys
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from controls import ORDER,arm,c,study

SPLIT=('binding.json','launch.json','finish.json','rows.json','blocks.jsonl')
INTEGRATED=('binding.json','genesis.json','certificates.jsonl','original.jsonl','rows.json')


def files():
    for method in ORDER:
        yield method+'/cost.json'
        for name in INTEGRATED if method=='native' else SPLIT:
            yield method+'/public/'+name


def preservation(public):
    with (public/'original.jsonl').open('rb') as a,(public/'certificates.jsonl').open('rb') as b:
        n=0
        for old,new in zip(a,b,strict=True):
            old,new=c.loads(old),c.loads(new)
            initial,final=old.pop('outboxes'),new.pop('outboxes')
            c.check(old==new and set(initial)<=set(final),'changed original control history')
            for role,packets in initial.items():
                c.check(all(packet in final[role] for packet in packets),'omitted original duty')
            n+=1
        c.check(n==5,'incomplete integrated tape')


def summarize(base,method):
    cfg,cell=arm(method)
    public=base/'public'
    if method=='native':
        preservation(public)
    result=study.adapter(cell).replay(public,cfg,cell)
    c.check(result['height']==5 and result['quorum']==17 and result['active']==25 and
            result['terminal_escrow']==0,'incomplete history')
    row,=result['rows']
    c.check(row['kind']=='paid' and row['heights']==[1,2,3,4,5],'Job sequence')
    exp=c.offers('job',0)
    clock=c.read(base/'cost.json')
    start,end,phases=clock['start'],clock['end'],clock['phases']
    stamps=[start['ns'],*[phases[k] for k in ('idle','service','drain','readback')],end['ns']]
    delta=[b-a for a,b in zip(stamps,stamps[1:])]
    c.check(clock['method']==method and all(t>0 for t in delta) and all(
            64*c.NS<=n<65*c.NS for n in delta[1:3]),'phase measurements')
    total={k:end[k]-start[k] for k in start}
    c.check(min(total.values())>=0 and total['cpu_us']>0,'producer counters')
    stats=c.ladder.metrics(exp,[row],64,total['cpu_us'])
    c.check(stats['finalized']==1 and stats['late']==stats['backlog_drain']==0,'late or missing Job')
    d=result['duties']
    def counts(k):
        if method=='native':
            return {name:group[k] for name,group in d.items()}
        return d[k]
    performed,included=counts('performed'),counts('included')
    for values,n in ((performed,125),(included,85)):
        c.check(values==dict(proposal=5,prevote=n,precommit=n,application=n),'duty mismatch')
    binding=c.read(public/'binding.json')
    c.check(binding['layout']==cfg['layouts'][method],'deployment mismatch')
    return dict(method=method,schedule=cell['schedule'],stacks=binding['layout']['stacks'],
                signers=binding['layout']['signer_processes'],active=result['active'],
                chain=binding['chain']['id'],height=5,tip=result['tip'],escrow=0,settled=1,
                duty_performed=performed,duty_included=included,replay=c.pin(result),
                due_to_final_ns=row['final_ns']-row['due_ns'],included_ns=row.get('included_ns'),
                backlog_cutoff=int(row['final_ns']>64*c.NS),backlog_after=0,
                producer=total,phase_ns=dict(zip(('setup','idle','service','drain','readback'),delta)),
                start_ns=start['ns'],end_ns=end['ns'])


def verify(path,digest):
    c.check(c.sha(path)==digest,'archive mismatch')
    with ZipFile(path) as z, TemporaryDirectory() as temp:
        base=Path(temp)
        c.check(sorted(z.namelist())==sorted(files()),'unexpected ZIP inventory')
        for name in files():
            dest=base/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            with z.open(name) as src,dest.open('xb') as dst:
                shutil.copyfileobj(src,dst)
        rows=[summarize(base/m,m) for m in ORDER]
        c.check(len({r['schedule'] for r in rows})==1 and len({r['chain'] for r in rows})==3
                and all(a['end_ns']<b['start_ns'] for a,b in zip(rows,rows[1:])),'pairing')
        c.check(c.sha(path)==digest,'archive changed')
        return dict(scope='single Debian funded Job per layout, no ranking or scale credit',
                    archive=digest,size=path.stat().st_size,arms=rows)


if __name__=='__main__':
    frozen=c.read(HERE/'results.json')
    receipt=verify(Path(sys.argv[1]),frozen['archive'])
    c.check(c.encode(receipt)==c.encode(frozen),'receipt drift')
    print(c.encode(receipt).decode())
    print('Replayed',c.pin(receipt))
