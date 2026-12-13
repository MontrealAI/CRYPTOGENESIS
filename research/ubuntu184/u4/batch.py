"""Unprivileged U4 controller. The transient unit owns the entire process tree."""
import fcntl
import os
from pathlib import Path
import signal
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import contract as c
import host
import rotating
import runner
from contract import check, read, pin, sha, encode

# Expiry is an operational lease. Elapsed time never earns credit.
LEASE = 7*86400
# Public inventory commitments from #184, comment 7659222920.
U2=dict(sovereign='9231b1e7a56540972d09de30052d58d5c349633bd5a86e3eb8558028ca711ef5',
        ethereum='35ec15b3c392e41603b70a69de1a0c945900e491a991a8dd57375abbb1647af5')


def predecessors(root):
    for arm,digest in U2.items():
        path=root/'u2'/arm
        check(sha(path/'index.json')==digest and
              runner.inventory(path,arm,True)==read(path/'index.json'),f'U2 {arm} evidence drift')
    return U2


def profiles():
    rows = []
    for n in c.RUNGS:
        cfg = c.config(n,dict(logical_cpus=1,proof=1))
        runner.admit(cfg)
        cells = list(c.programme(cfg))
        heights = [sum(1 for _ in rotating.schedule(cfg,x)) for x in cells if x['arm']=='sovereign']
        check(all(a['schedule']==b['schedule'] and a['arm']!=b['arm']
                  for a,b in zip(cells[::2],cells[1::2],strict=True)), 'schedule mismatch')
        # Counterfactual placements are admission checks only. The locked campaign
        # dispatches exactly the registered, supported pair of separate diagnostics.
        layouts=[]
        for native_stacks,eth_stacks in ((1,1),(n,1),(n,n)):
            a=c.layout(n,native_stacks,n,'sovereign','rotating')
            b=c.layout(n,eth_stacks,1,'ethereum')
            layouts.append(dict(stacks=[native_stacks,eth_stacks],comparison=c.classification(a,b),
                                holds=c.operations.assess(n,native_stacks,eth_stacks,n,1,'rotating')))
        rows.append(dict(n=n,layouts=layouts,arms=len(cells),programme=pin(cells),heights=heights,
                         stacks=[n,1],comparison=cfg['comparison'],observed=None))
    return dict(schema=c.VERSION,source=c.sources(),builds=c.BUILDS,predecessors=U2,profiles=rows,
                lease_seconds=LEASE,admission='trailing-30s-stride-1s-v1',spend=0,score=False,launcher=sha(HERE/'launch'),operator=sha(HERE/'operator'),checks=sha(HERE/'check'))


def size(profile, ram, free, cpus, previous):
    # Fresh measurements, a host safety margin, and observed prior costs.
    n = profile['n']
    reserve = (ram+4)//5
    memory = (ram-reserve-ram//10)//4096*4096
    stop = (free+9)//10
    h = max(profile['heights'])
    # U3 retained ~376 KiB per certified height excluding alternate proofs.
    # Allow full outboxes, additional subsets and per-peer local journals.
    proof = max(h*2**20, max((r['archive_bytes']*h//r['max_height'] for r in previous),default=0))
    workspace = h*n*65536 + n*2**20
    need = workspace + 4*proof
    for row in previous:
        scale = (n+row['n']-1)//row['n']
        need = max(need, row['growth']*scale*scale)
        check(row['peak']*scale < memory,
              f"{n} projected RAM {row['peak']*scale} >= available budget {memory}")
    check(memory>0 and cpus>0,'no available RAM or CPU')
    check(need+stop < free,f'{n} SSD needs {need} plus {stop} reserve, available {free}')
    return dict(logical_cpus=cpus,memory=memory,min_available_outside_budget=reserve,
                min_free=need+stop,expected_growth=need,growth=free-stop,stop_free=stop,
                proof=(free-stop-workspace)//4,seconds=LEASE)


def persist(path, data):
    tmp = path.with_suffix('.pending')
    with tmp.open('xb') as f:
        f.write(encode(data)+b'\n')
        f.flush()
        os.fsync(f.fileno())
    check(not path.exists(),'checkpoint already exists')
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def device(root):
    check(root.is_absolute() and root.resolve()==root and root.stat().st_uid==os.getuid()!=0
          and root.stat().st_dev!=Path('/').stat().st_dev and root.stat().st_mode&0o077==0,
          'private dedicated owner SSD directory required')
    block=host.device(root)
    size=int((block/'size').read_text())*512
    check((block/'queue/rotational').read_text().strip()=='0' and not any((block/'slaves').iterdir())
          and not block.is_relative_to('/sys/devices/virtual') and not 7*10**12<=size<=9*10**12,
          'direct non-archive SSD required')
    return pin([root.stat().st_dev,root.stat().st_ino,size,Path('/proc/sys/kernel/random/boot_id').read_text()])


def cores():
    groups={}
    for cpu in sorted(os.sched_getaffinity(0)):
        topo=Path(f'/sys/devices/system/cpu/cpu{cpu}/topology')
        key=tuple((topo/k).read_text() for k in ('physical_package_id','core_id'))
        groups.setdefault(key,[]).append(cpu)
    check(len(groups)>2,'reserve two physical cores')
    return sorted(sum(list(groups.values())[2:],[]))


def inputs(root):
    return root/'runtime.whl',root/'clients'


def approve(root):
    # Run locally under the workstation owner before the single Terminal launch.
    wheel,bins=inputs(root)
    runner.assets(wheel,bins)
    check(Path(sys.executable)==root/'venv/bin/python' and
          Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO'])==root/'libcrypto.so.3','runtime location drift')
    public=read(HERE/'plan.json')
    check(encode(public)==encode(profiles()),'source or programme drift')
    return dict(plan=sha(HERE/'plan.json'),ssd=device(root),cpus=cores(),u2=predecessors(root),
                python=sha(Path(sys.executable)),provider=sha(root/'libcrypto.so.3'))


def verify(root,digest):
    check(sha(root/'approval.json')==digest and encode(read(root/'approval.json'))==encode(approve(root)),
          'approval or artifact drift')
    return read(root/'approval.json')


def arm_receipt(run, plan, i, prior, batch, restored=None):
    out=run/'keyless' if restored is None else restored
    row=read(run/'verified.json')
    cell=plan['cells'][i]
    cfg=plan['config']
    intent=read(out/'intent.json')
    check(row['host']==intent['host'] and row['prior']==prior==intent['prior'] and row['plan']==pin(plan)
          and intent['plan']==plan and intent['index']==i and row['cell']==cell==intent['cell']
          and row['active']==cfg['n'] and row['qualification']=='verified' and row['metrics']['late']==0 and row['metrics']['backlog_stable'] is True and row['terminal_escrow']==0
          and row['metrics']['finalized']==cell['offered'] and row['metrics']['backlog_drain']==0,
          'wrong or incomplete predecessor')
    check(sha(out/'index.json')==row['evidence'] and read(out/'index.json')==
          runner.inventory(out,cell['arm'],True,cell) and sha(run/'proof.zip')==row['archive'],
          'predecessor archive changed')
    return dict(batch=batch,plan=pin(plan),admission=pin(intent['noise']),builds=cfg['builds'],n=cfg['n'],cell=cell,
                prior=prior,receipt=sha(run/'verified.json'),archive=row['archive'],
                archive_bytes=(run/'proof.zip').stat().st_size,evidence=row['evidence'],
                observed=row['active'],duties=row['duties'],max_height=max_height(cfg),
                simultaneous_seats=row.get('simultaneous_seats'),terminal_escrow=0,
                finality=dict(height=row['height'],tip=row['tip'],epoch=row.get('finalized_epoch')),
                metrics=row['metrics'],peak=row['peak_including_recovery'],
                growth=sum(max(0,x['volume_growth']) for x in [*row['phases'].values(),
                         row['restore_and_keyless_replay']]),recovery=row['restore_and_keyless_replay'],
                phases=row['phases'],comparison='NOT COMPARABLE',replay='PASS',status='PASS',
                score=False)


def max_height(cfg):
    return max(sum(1 for _ in rotating.schedule(cfg,x)) for x in c.programme(cfg)
               if x['arm']=='sovereign')


def read_journal(root):
    path=root/'dispatch.jsonl'
    check(path.is_file() and not path.is_symlink(),'missing or redirected dispatch journal')
    raw=path.read_bytes()
    check(raw.endswith(b'\n') and b'\r' not in raw,'torn dispatch journal')
    lines=raw[:-1].split(b'\n')
    check(all(lines) and len(lines)<=1+24*len(c.RUNGS),'invalid dispatch count')
    return lines


def claim_row(plan,i,prior,noise):
    index=c.RUNGS.index(plan['config']['n'])*24+i
    return encode(dict(index=index,prior=prior,plan=pin(plan),cell=plan['cells'][i],admission=pin(noise)))


def reserve(root,run,plan,i,prior,machine,expected):
    """Unprivileged supervisor in the final cgroup, under the inherited exclusive lock."""
    import study
    cfg=plan['config']
    index=c.RUNGS.index(cfg['n'])*24+i
    journal=root/'dispatch.jsonl'
    check(run==root/f'arm-{index:03}' and 0<=i<24,'unregistered ladder path')
    while True:
        noise=study.quiet(root,machine['cpus'],cfg,i,root)
        study.verify_sample(noise,machine['cpus'],cfg,i)
        c.plan_entry(plan,i)
        approval=read(root/'approval.json')
        check(approval['cpus']==machine['cpus'] and device(root)==approval['ssd'],'machine drift')
        lines=read_journal(root)
        check(len(lines)==index+1 and sha(journal)==expected and
              lines[0]==encode(dict(approval=sha(root/'approval.json'))),'journal or approval changed')
        stage=read(root/f"stage-{cfg['n']}.json")
        check(stage['limits']==cfg['limits'] and (i or stage['prior']==prior),'allocation drift')
        predecessor=root/f'receipt-{index-1:03}.json' if index else root/'approval.json'
        check(sha(predecessor)==prior and not predecessor.is_symlink(),'predecessor changed')
        safe_resume(run,False)
        check(not (root/f'receipt-{index:03}.json').exists(),'orphan receipt')
        limits=cfg['limits']
        check(host.volume(root)>=limits['min_free'] and
              runner.available()>=limits['memory']+limits['min_available_outside_budget'],'capacity drift')
        check(not (root/'STOP').exists(),'operator stop')
        age=time.monotonic_ns()-noise['finished_ns']
        check(age>=0,'clock regression')
        if age>30*c.NS:
            continue
        claim=claim_row(plan,i,prior,noise)
        with journal.open('ab') as f:
            f.write(claim+b'\n')
            f.flush()
            os.fsync(f.fileno())
        run.mkdir(mode=0o700)
        persist(run/'admitted.json',noise)
        return noise


def dispatch(root, run, plan, i, prior, cpus):
    # A fresh sibling cgroup under the transient unit. No D-Bus or sudo in the service.
    control=host.group()
    check(control.name=='control','expected delegated control subgroup')
    parent=control.parent
    (parent/'cgroup.subtree_control').write_text('+cpu +memory +io +pids')
    cg=parent/run.name
    cg.mkdir()
    limits=plan['config']['limits']
    tasks=int(Path('/proc/sys/kernel/threads-max').read_text())-int(Path('/proc/loadavg').read_text().split()[3].split('/')[1])
    check(tasks//2>2*plan['config']['n']+5,'insufficient host task slots with reserve')
    (cg/'pids.max').write_text(str(tasks//2))
    (cg/'memory.max').write_text(str(limits['memory']))
    (cg/'memory.swap.max').write_text('0')
    start=host.volume(root)
    journal_pin=None if plan['config'].get('study') else sha(root/'dispatch.jsonl')
    attempt_ns=time.time_ns()
    pid=os.fork()
    if pid==0:
        try:
            (cg/'cgroup.procs').write_text(str(os.getpid()))
            os.sched_setaffinity(0,cpus)
            path=root/(run.name+f'-preflight-{attempt_ns}.log')
            with path.open('xb') as log:
                os.dup2(log.fileno(),1)
                os.dup2(log.fileno(),2)
                runner.execute(root,run,plan,i,prior,*inputs(root),journal_pin=journal_pin)
            os._exit(0)
        except BaseException as e:
            import traceback
            traceback.print_exc()
            try:
                error=run/'error.json' if run.is_dir() else root/(run.name+f'-preflight-{attempt_ns}.json')
                persist(error,dict(error=type(e).__name__,detail=str(e)))
            finally:
                os._exit(1)
    try:
        while True:
            done,status=os.waitpid(pid,os.WNOHANG)
            if done:
                if status:
                    detail=run/'error.json' if run.is_dir() else root/(run.name+f'-preflight-{attempt_ns}.json')
                    reason=read(detail) if detail.exists() else dict(error=status)
                    raise ValueError(str(reason))
                check(not (cg/'cgroup.procs').read_text().strip(),'surviving descendants')
                return
            check(not (root/'STOP').exists(),'operator stop')
            free=host.volume(root)
            check(free>limits['stop_free'] and start-free<limits['growth'],'SSD reserve')
            check(runner.available()>=limits['min_available_outside_budget'],'host memory reserve')
            time.sleep(.25)
    finally:
        if (cg/'cgroup.procs').read_text().strip():
            (cg/'cgroup.kill').write_text('1')
            for _ in range(100):
                if not (cg/'cgroup.procs').read_text().strip():
                    break
                time.sleep(.05)
        cg.rmdir()


def safe_resume(run, committed):
    if committed:
        check(run.is_dir() and run.resolve()==run,'missing committed arm')
    else:
        check(not run.exists() and not run.is_symlink(),'unresolved dispatch, never repeat automatically')


def checkpoint(root, name, value):
    target=root/name
    if target.exists():
        check(encode(read(target))==encode(value),'changed checkpoint '+name)
    else:
        persist(target,value)
    return sha(target)


def controller(root, digest):
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        return locked(root,digest)
    finally:
        os.close(fd)


def check_prefix(root,count):
    # A lost journal suffix must never turn later results into new work.
    allowed={f'arm-{i:03}' for i in range(count)}
    for path in root.glob('arm-*'):
        if '-preflight-' not in path.name:
            check(path.name in allowed,'orphan arm beyond journal')
    receipts={f'receipt-{i:03}.json' for i in range(count)}
    check(all(p.name in receipts for p in root.glob('receipt-*')),'orphan receipt beyond journal')
    check(all(p.name in {f'pass-{n}.json' for n in c.RUNGS[:count//24]}
              for p in root.glob('pass-*')),'orphan stage beyond journal')


def advance(record,boundary):
    end,chains=boundary
    check(record['start']>end and record['chain'] not in chains,'cross-stage overlap or history reuse')
    chains.add(record['chain'])
    return record['end'],chains


def locked(root,digest):
    private=verify(root,digest)
    bundle=read(HERE/'plan.json')
    history=[]
    prior=digest
    # The sequenced write-ahead log is independent of per-arm result files.
    journal=root/'dispatch.jsonl'
    if not journal.exists():
        check(not list(root.glob('arm-*')),'missing dispatch journal')
        persist(journal,dict(approval=digest))
    lines=read_journal(root)
    check(lines[0]==encode(dict(approval=digest)),'foreign batch')
    claims=lines[1:]
    check(len(claims)<=24*len(c.RUNGS),'unexpected dispatch count')
    check_prefix(root,len(claims))
    boundary=(0,set())
    prefix=lines[:1]
    index=0
    for profile in bundle['profiles']:
        n=profile['n']
        stage=root/f'stage-{n}.json'
        if not stage.exists():
            check(index>=len(claims),'missing registered allocation')
            ram,free=runner.available(),host.volume(root)
            limits=size(profile,ram,free,len(private['cpus']),history)
            persist(stage,dict(prior=prior,limits=limits,ram=ram,free=free))
        allocation=read(stage)
        check(allocation['prior']==prior,'stage predecessor mismatch')
        check(allocation['limits']==size(profile,allocation['ram'],allocation['free'],len(private['cpus']),history),
              'resource allocation drift')
        plan=c.freeze(c.config(n,allocation['limits']))
        check(pin(plan['cells'])==profile['programme'],'programme drift')
        records=[]
        summary=[]
        for i,cell in enumerate(plan['cells']):
            run=root/f'arm-{index:03}'
            receipt=root/f'receipt-{index:03}.json'
            if index<len(claims):
                safe_resume(run,True)
                check(receipt.exists(),'unresolved prior dispatch, preserve private evidence')
            else:
                safe_resume(run,False)
                check(not receipt.exists(),'orphan receipt')
                check(not (root/'STOP').exists(),'operator stop')
                check(verify(root,digest)==private,'approval drift')
                check(host.volume(root)>=allocation['limits']['min_free'],'insufficient free SSD for registered arm')
                check(runner.available()>=sum(allocation['limits'][k] for k in ('memory','min_available_outside_budget')),
                      'insufficient available RAM for registered arm')
                check(not (root/'STOP').exists(),'operator stop')
                if index:
                    check(sha(root/f'receipt-{index-1:03}.json')==prior,'predecessor changed')
                    previous=root/f'arm-{index-1:03}'
                    last=read(root/f'receipt-{index-1:03}.json')
                    check(sha(previous/'proof.zip')==last['archive'] and
                          sha(previous/'verified.json')==last['receipt'] and
                          sha(previous/'keyless/index.json')==last['evidence'],'predecessor evidence drift')
                check(read_journal(root)==prefix,'changed dispatch prefix')
                print(f'PREFLIGHT {n} {index} {cell["arm"]} {cell["kind"]}',flush=True)
                dispatch(root,run,plan,i,prior,private['cpus'])
            result=arm_receipt(run,plan,i,prior,digest)
            admitted=read(run/'admitted.json')
            claim=claim_row(plan,i,prior,admitted)
            prefix.append(claim)
            check(pin(admitted)==result['admission'] and read_journal(root)[:index+2]==prefix,
                  'unmatched prior dispatch')
            records.append(read(run/'verified.json'))
            check(records[-1]['host']['cpus']==private['cpus'],'CPU selection changed')
            c.ensure_serial(records,plan)
            boundary=advance(records[-1],boundary)
            prior=checkpoint(root,receipt.name,result)
            summary.append(result)
            index+=1
        check(len(summary)==24,'incomplete stage')
        checkpoint(root,f'pass-{n}.json',dict(batch=digest,stage=n,plan=pin(plan),
                   status='PASS',comparison='NOT COMPARABLE',score=False,arms=summary))
        history=summary
        print(f'PASS {n} separate observations only',flush=True)
    print('Batch closed',flush=True)


def main():
    os.umask(0o077)
    root=Path(os.environ['APPROVED_SSD_WORKSPACE'])
    check(sys.flags.isolated and __debug__ and os.getuid()!=0,'isolated owner only')
    if sys.argv[1:]==['prepare']:
        persist(root/'approval.json',approve(root))
        print(sha(root/'approval.json'))
        return
    check(len(sys.argv)==3 and sys.argv[1]=='service','fixed service only')
    digest=sys.argv[2]
    check(os.environ.get('INVOCATION_ID') and host.group().name=='control','transient service required')
    check(device(root)==read(root/'approval.json')['ssd'],'SSD changed')
    def interrupted(*_):
        raise InterruptedError('operator stop or lease expired')
    signal.signal(signal.SIGTERM,interrupted)
    try:
        controller(root,digest)
    except BaseException as exc:
        # Full diagnostics stay local. Never echo client output or paths into public reports.
        index=len(list(root.glob('receipt-*.json')))
        run=root/f'arm-{index:03}'
        stage=index//24
        plan=read(HERE/'plan.json')
        hold=dict(batch=digest,index=index,status='HOLD',replay='unverified',observed=None,
                  error=type(exc).__name__,score=False,plan=sha(HERE/'plan.json'),builds=plan['builds'],
                  n=c.RUNGS[stage] if stage<len(c.RUNGS) else None,arm=index%24,
                  worker='spawn recorded' if (run/'keyless/worker.json').is_file() else 'unconfirmed',
                  outcomes=None,backlog=None,
                  finality=None,duties=None,costs=None,comparison='NOT COMPARABLE')
        if (run/'keyless/phases.jsonl').is_file():
            try:
                stamps=[c.loads(x) for x in (run/'keyless/phases.jsonl').read_bytes().splitlines()]
                hold['costs']={k:stamps[-1][k]-stamps[0][k] for k in ('ns','cpu_us','writes','tx')}
                hold['costs']['peak_bytes']=stamps[-1]['memory_peak']
            except (ValueError,KeyError,IndexError,OSError):
                pass
        timestamp=time.time_ns()
        persist(root/f'hold-{timestamp}.json',hold)
        persist(root/f'private-{timestamp}.json',dict(detail=str(exc)))
        print('HOLD',index,type(exc).__name__,flush=True)
        raise SystemExit(1)


if __name__=='__main__':
    main()
