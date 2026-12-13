"""Offline U4 signed schedule controls. No service, network, launch token or performance credit."""
from hashlib import sha256
import os
from pathlib import Path
from shutil import copyfileobj, disk_usage
from zipfile import ZipFile
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from types import SimpleNamespace

HERE=Path(__file__).resolve()
U4=HERE.parents[1]
sys.path.insert(0,str(U4))
import batch
import contract as c
from contract import check
import native
import rotating
import runner

FILES={'certificates.jsonl','rows.json','binding.json','genesis.json'}


def space(root):
    check(disk_usage(root).free>512*1024**2,'insufficient scratch space for offline control')


def schedule(kind):
    check(kind in c.WORK,'unregistered fixture')
    # Unit-test inputs only. No host sizing or controller admission here.
    cfg=c.config(64,dict(logical_cpus=1,proof=1<<30))
    cell,=[x for x in c.programme(cfg) if x['arm']=='sovereign' and x['kind']==kind and x['repeat']==0]
    return cfg,cell


def generate(root,stage,kind,provider):
    from cryptogenesis.peer_tls import Endpoint
    from qualification.committee_test_transport import CommitteeTestTransport
    from qualification.unified_network import verify_certified
    from plan import deliver
    import overlap
    cfg,cell=schedule(kind)
    names=native.names(cfg['n'])
    endpoints={r:Endpoint('127.0.0.1',8800+i,r,sha256(r.encode()).hexdigest()) for i,r in enumerate(names)}
    tls=CommitteeTestTransport(endpoints,[e.pin for e in endpoints.values()])
    ctx=rotating.material(cfg['n'],cfg['topology']['committee'],provider,tls)
    chain,keys=ctx[:2]
    c.write(root/'genesis.json',chain.genesis)
    plan,events=rotating.stage(SimpleNamespace(chain=chain,private=stage,tls=tls),ctx,cfg,cell)
    # Fixture identifiers stand in for processes. They cannot be used for a service receipt.
    ids=list(range(1,65))
    rows=c.offers(kind,0)
    for row in rows:
        row.update(heights=[],txs=[])
    start=monotonic_ns()
    with (root/'certificates.jsonl').open('xb') as tape:
        for label,data in events:
            if label=='work' and not (root/'binding.json').exists():
                c.write(root/'binding.json',rotating.inventory(chain,cfg,cell,ids))
            space(root)
            item=plan.intent(chain)
            seal=overlap.seal(chain,keys,item)
            outboxes=overlap.outboxes(chain,keys,seal)
            chain=verify_certified(chain,seal)
            plan.check(chain)
            states={r:[i,chain.height,chain.tip,r in chain._state['validators']]
                    for r,i in zip(names,ids,strict=True)}
            tape.write(c.encode(dict(seal=seal,states=states,outboxes=outboxes))+b'\n')
            if label=='work':
                i,step=data
                row=rows[i]
                row['heights'].append(chain.height)
                row['txs'].append(c.pin(item))
                if step[1]=='job_commission' and kind=='job':
                    deliver(row)
                if step[1] in ('job_settle','job_cancel','transfer'):
                    # Only presence is used by the prefix reader. No latency credit.
                    row['final_ns']=monotonic_ns()-start
    c.write(root/'rows.json',rows)
    check(chain.height==len(events),'missing staged event')
    return dict(tip=chain.tip,height=chain.height,balances={r:v['balance'] for r,v in chain._state['accounts'].items()})


def replay(root,kind):
    cfg,cell=schedule(kind)
    names=FILES
    check({p.name for p in root.iterdir()}==names and
          all(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1 for p in root.iterdir()),'fixture inventory')
    result=rotating.replay(root,cfg,cell)
    check(result['active']==64 and result['terminal_escrow']==0 and
          result['height']==len(list(rotating.schedule(cfg,cell))) and
          len(result['rows'])==cell['offered'] and all('final_ns' in r for r in result['rows']) and
          sum(result['balances'].values())==900000,'terminal outcome')
    for phase,count in result['duties'].items():
        check(0<count['included']<=count['performed']==count['assigned'],'incomplete '+phase)
    summary=dict(kind=kind,schedule=cell['schedule'],offers=cell['offered'],
                 height=result['height'],tip=result['tip'],balances=c.pin(result['balances']),
                 supply=sum(result['balances'].values()),terminal_escrow=result['terminal_escrow'],
                 signed_roles=result['active'],maximum_seats=result['simultaneous_seats'],
                 duties=result['duties'],evidence={name:c.sha(root/name) for name in sorted(names)})
    if kind=='payment':
        # All 34 outcomes can exist while the final election is missing.
        tape=root/'certificates.jsonl'
        with tape.open('rb') as f:
            for _ in range(182):
                check(f.readline().endswith(b'\n'),'short fixture')
            offset=f.tell()
        with tape.open('r+b') as f:
            f.truncate(offset)
        try:
            rotating.replay(root,cfg,cell)
        except ValueError as exc:
            check(str(exc)=='missing terminal event','unexpected terminal refusal')
        else:
            raise AssertionError('accepted 182 of 184')
        rows=root/'rows.json'
        rows.rename(root/'partial.json')
        prefix=rotating.audit_interruption(root,cfg,cell,root/'partial.json')
        check(prefix['height']==182 and prefix['completed']==34 and prefix['status']=='HOLD'
              and prefix['dispatch'] is False and prefix['score'] is False,'prefix promoted')
        summary['truncated_control']={k:prefix[k] for k in ('height','completed','status','dispatch','score')}
    return summary


def main():
    check(sys.flags.isolated and __debug__ and os.getuid()!=0,'isolated unprivileged controls only')
    os.umask(0o077)
    if len(sys.argv)==5 and sys.argv[1]=='read':
        archive,external,kind=Path(sys.argv[2]),sys.argv[3],sys.argv[4]
        check(c.sha(archive)==external,'archive commitment changed')
        with TemporaryDirectory() as temp,ZipFile(archive) as z:
            dest=Path(temp)
            entries=z.infolist()
            check(len(entries)==len(FILES) and {f.filename for f in entries}==FILES and
                  all(f.compress_type==0 and f.file_size==f.compress_size for f in entries)
                  and sum(f.file_size for f in entries)+512*1024**2<disk_usage(dest).free,
                  'unexpected control archive or insufficient scratch')
            for name in sorted(FILES):
                with z.open(name) as src,(dest/name).open('xb') as out:
                    copyfileobj(src,out)
            # Negative tests mutate only this temporary restoration.
            print(c.encode(replay(dest,kind)).decode())
        return
    check(len(sys.argv)==2,'supply only the pinned installed wheel path')
    provider=runner.assets(Path(sys.argv[1]).resolve(strict=True),None)
    check(c.encode(batch.profiles())+b'\n'==(U4/'plan.json').read_bytes(),'plan drift')
    summary=dict(scope='U4 offline signed fixtures only, simulated process identifiers and reports',
                 service=False,capacity=False,score=False,dispatch=False,live_identities=None,
                 wheel=c.sovereign.WHEEL,provider=c.pilot.PROVIDER,plan=c.sha(U4/'plan.json'),
                 control=c.sha(HERE),results=[])
    for kind in c.WORK:
        with TemporaryDirectory() as d:
            archive=Path(d)/'control.zip'
            with TemporaryDirectory() as a,TemporaryDirectory() as b:
                print(kind,'signing',file=sys.stderr,flush=True)
                root=Path(a)
                space(root)
                expected=generate(root,Path(b),kind,provider)
                check({p.name for p in root.iterdir()}==FILES,'unexpected signing output')
                with ZipFile(archive,'x') as z:
                    for name in sorted(FILES):
                        space(root)
                        z.write(root/name,name)
            digest=c.sha(archive)
            print(kind,'restoring',file=sys.stderr,flush=True)
            raw=subprocess.check_output([sys.executable,'-I','-B',str(HERE),'read',str(archive),digest,kind],
                                        cwd=d,stdin=subprocess.DEVNULL)
            got=c.loads(raw)
            check(got['tip']==expected['tip'] and got['height']==expected['height'] and
                  got['balances']==c.pin(expected['balances']),'fresh replay diverged')
            check(c.sha(archive)==digest,'source changed during restore')
            got.update(archive_sha256=digest,archive_bytes=archive.stat().st_size)
            summary['results'].append(got)
            print(kind,'verified',got['height'],file=sys.stderr,flush=True)
    print(c.encode(summary).decode())


if __name__=='__main__':
    main()
