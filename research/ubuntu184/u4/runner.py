"""Run one fresh isolated arm or recheck an already pinned signer-free bundle."""
import argparse
from importlib.metadata import distribution
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import contract as c
import host
import operations
import admission
import outcomes
import pilot
from contract import NS, SYSTEMS, check, pin, sha, read, write, loads, encode

FILES = dict(sovereign={'genesis.json','certificates.jsonl'},
             ethereum={'execution.json','inclusion.json','beacon.jsonl'})
COMMON = {'intent.json','binding.json','rows.json','meter.jsonl','phases.jsonl'}
STAGES = ('startup','idle','service','drain','readback','stopped')


def assets(wheel, bins):
    check(sys.flags.isolated and __debug__ and platform.python_version()==c.BUILDS['python'],
          'use isolated pinned Python')
    pilot.dependencies()
    check(wheel.is_absolute() and sha(wheel)==c.sovereign.WHEEL, 'shared-proof wheel')
    package=distribution('cryptogenesis-omega')
    with ZipFile(wheel) as z:
        names = {p for p in z.namelist() if '.dist-info/' not in p and not p.endswith('/')}
        for path in names:
            check(z.read(path)==Path(package.locate_file(path)).read_bytes(),'installed file drift')
        for root in ('cryptogenesis','qualification','sovereign_compute'):
            installed = Path(package.locate_file(root)).resolve()
            check({root+'/'+p.relative_to(installed).as_posix() for p in installed.rglob('*.py')}==
                  {x for x in names if x.startswith(root+'/') and x.endswith('.py')},'module inventory')
    import cryptogenesis.ledger,qualification.unified_network,sovereign_compute.native
    for obj in (cryptogenesis.ledger,qualification.unified_network,sovereign_compute.native):
        check(Path(obj.__file__).resolve().is_relative_to(Path(package.locate_file('')).resolve()),'shadow install')
    lib=Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO'])
    check(lib.is_absolute() and sha(lib)==pilot.PROVIDER,'provider drift')
    if bins is not None:
        check(bins.is_absolute() and pilot.pins('ethereum',bins)==c.ETH_PINS,'ETH stack')
    return lib


def available():
    line, = (r for r in Path('/proc/meminfo').read_text().splitlines() if r.startswith('MemAvailable:'))
    return int(line.split()[1])*1024


def scope(root,limits,child=False):
    check(platform.freedesktop_os_release().get('ID')=='ubuntu' and
          platform.freedesktop_os_release().get('VERSION_ID')=='24.04','physical Ubuntu 24.04 only')
    check(root.is_absolute() and root.resolve()==root and
          root==Path(os.environ['APPROVED_SSD_WORKSPACE']),
          'use approved SSD workspace')
    check(root.stat().st_uid==os.getuid()!=0 and root.stat().st_dev!=Path('/').stat().st_dev,
          'dedicated owner SSD')
    report=host.screen(root)
    issues = set(report['holds'])-{'initial_free'}
    check(not issues,'preflight '+','.join(sorted(issues)))
    cg,cpus=host.group(),sorted(os.sched_getaffinity(0))
    check(len(cpus)==limits['logical_cpus'] and (cg/'cpu.max').read_text().split()[0]=='max','CPU allowance')
    check(int((cg/'memory.max').read_text())==limits['memory'] and
          (cg/'memory.swap.max').read_text().strip()=='0','memory or swap allowance')
    check((cg/'io.stat').is_file() and (cg/'memory.peak').is_file(),'fresh I/O accounted scope')
    members = set((cg/'cgroup.procs').read_text().split())
    if child:
        check(os.getsid(0)==os.getpid() and members=={str(os.getpid()),str(os.getppid())},'supervisor')
    else:
        check(members=={str(os.getpid())} and not any(p.is_dir() for p in cg.iterdir()),'occupied scope')
    core = Path('/sys/devices/system/cpu')
    def physical(i):
        d=core/f'cpu{i}/topology'
        return tuple(int((d/p).read_text()) for p in ('physical_package_id','core_id'))
    all_ids={i:physical(i) for i in range(os.cpu_count())}
    selected={all_ids[i] for i in cpus}
    check(len(set(all_ids.values())-selected)>=2 and
          all((i in cpus)==(p in selected) for i,p in all_ids.items()),'reserve complete sibling pairs')
    host.snapshot(cg,root)
    return cg,dict(cpus=cpus,cores=len(selected),limits=limits,
                   boot_device_commitment=pin([Path('/proc/sys/kernel/random/boot_id').read_text(),
                                               root.stat().st_dev,root.stat().st_ino,report['facts']['block_bytes']]))


def screen(cpus,limits):
    before,io,t=host.cpu_sample(cpus),host.pressure(),time.monotonic_ns()
    values=[]
    for _ in range(30):
        values.append(available())
        time.sleep(1)
    check(min(values)>=limits['memory']+limits['min_available_outside_budget'],'incumbent RAM reserve')
    return dict(busy_pct=host.busy(before,host.cpu_sample(cpus)),min_available=min(values),
                io_pct=(host.pressure()-io)*100000/(time.monotonic_ns()-t))


def guard(a,b,limits):
    for k in ('ns','cpu_us','tx','writes','memory_peak','io_pressure_us'):
        check(b[k]>=a[k]>=0,'counter reset '+k)
    check(b['free']>limits['stop_free'] and a['free']-b['free']<limits['growth'],'disk reserve')
    check(b['memory_peak']<limits['memory'] and b['oom_kill']==0,'RAM limit')
    check(b['throttled_us']==a['throttled_us'] and a['throttled_us'] is not None,'throttling')


def append(path, row):
    with path.open('ab') as f:
        f.write(encode(row)+b'\n')


def adapter(cfg,cell=None):
    if cfg.get('study'):
        import study
        return study.adapter(cell)
    check(cfg['topology']['adapter']=='rotating','no full-roster fallback')
    import rotating
    return rotating


def admit(cfg):
    if cfg.get('study'):
        import study
        check(cfg==study.config(cfg['study'],cfg['limits']),'altered comparison')
        return
    c.validate(cfg)
    check(not cfg['holds'],' | '.join(cfg['holds']))
    check(all(x['implemented'] for x in cfg['layouts']),'unsupported adapter')
    check(cfg['n'] in (*c.RUNGS,*cfg['extend']),'unregistered milestone. Generate and review a prospective ladder first')


def sample_host(cg,root):
    snap=host.snapshot(cg,root)
    devices=[dict(pair.split('=') for pair in line.split()[1:])
             for line in (cg/'io.stat').read_text().splitlines()]
    snap['disk_reads']=sum(int(d['rbytes']) for d in devices)
    return snap


def child(args):
    run=args.run
    out=run/'keyless'
    intent=read(out/'intent.json')
    cfg,cell=intent['plan']['config'],intent['cell']
    check(run.parent==args.root and cell==c.plan_entry(intent['plan'],intent['index']),'wrong workspace or arm')
    admit(cfg)
    if cfg.get('study'):
        admission.entered(args.root,run,intent)
    cg,machine=scope(args.root,cfg['limits'],True)
    check(machine==intent['host'],'machine mismatch')
    lib=assets(args.wheel,args.bins)
    def phase(name):
        append(out/'phases.jsonl',dict(phase=name,**sample_host(cg,run)))
    if cell['arm']=='sovereign':
        adapter(cfg,cell).run(run/'work',out,cfg,cell,lib,phase)
    else:
        import l1
        l1.run(run/'work',out,cfg,cell,args.bins,phase)


def supervise(run,cg,cmd,limits):
    out=run/'keyless'
    first=sample_host(cg,run)
    append(out/'phases.jsonl',dict(phase='startup',**first))
    env=dict(os.environ,HOME=str(run),TMPDIR=str(run),NO_PROXY='127.0.0.1,localhost',
             no_proxy='127.0.0.1,localhost',PYTHONDONTWRITEBYTECODE='1')
    with (run/'private.log').open('xb') as stream:
        check(not (run.parent/'STOP').exists(),'operator stop before spawn')
        proc=subprocess.Popen(cmd,env=env,cwd=run,stdin=subprocess.DEVNULL,stdout=stream,
                              stderr=subprocess.STDOUT,start_new_session=True)
        try:
            bound=None
            while proc.poll() is None:
                sample=sample_host(cg,run)
                if (out/'binding.json').is_file() and (out/'phases.jsonl').stat().st_size>0:
                    markers=(out/'phases.jsonl').read_bytes().splitlines()
                    if len(markers)>=2:
                        current=sha(out/'binding.json')
                        if bound is None:
                            check(len(markers)==2,'missed pre-service commitment')
                            bound=current
                            print('Pre-service binding SHA-256',bound,flush=True)
                        check(bound==current,'roster changed during service')
                        sample['binding']=bound
                        if len(markers)<5:
                            live=set((cg/'cgroup.procs').read_text().split())
                            pids=read(out/'binding.json')['pids']
                            present=[p for p in pids if str(p) in live]
                            check(present==pids,'assigned process absent')
                            sample['resident']=pin(present)
                append(out/'meter.jsonl',sample)
                guard(first,sample,limits)
                check(available()>=limits['min_available_outside_budget'],'host headroom')
                check(sample['ns']-first['ns']<limits['seconds']*NS,'arm timeout')
                time.sleep(.25)
            check(proc.returncode==0,'driver failed, preserve private.log')
            check(set((cg/'cgroup.procs').read_text().split())=={str(os.getpid())},'leaked descendants')
        except BaseException:
            for sig in (signal.SIGTERM,signal.SIGKILL):
                try:
                    os.killpg(proc.pid,sig)
                except ProcessLookupError:
                    break
                time.sleep(1)
            proc.wait(timeout=15)
            raise
        finally:
            append(out/'phases.jsonl',dict(phase='stopped',**sample_host(cg,run)))


def allowed_files(arm,cell=None):
    common=COMMON|({'worker.json'} if cell and 'method' in cell else set())
    if cell and cell.get('method') in ('one','five','loss','fault'):
        return common|{'launch.json','blocks.jsonl','finish.json'}
    return common|FILES[arm]|({'collector.jsonl'} if cell and 'width' in cell else set())


def inventory(out,arm,final=False,cell=None):
    allowed=allowed_files(arm,cell)
    check(out.resolve()==out and {p.name for p in out.iterdir()}==
          allowed|({'index.json'} if final else set()), 'unexpected or missing evidence')
    for p in out.iterdir():
        check(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1,'redirected evidence')
    return {name:sha(out/name) for name in sorted(allowed)}


def accounting(out,cell,limits):
    stages = [loads(line) for line in (out/'phases.jsonl').read_bytes().splitlines()]
    check(tuple(s['phase'] for s in stages)==STAGES,'missing phase')
    start,stop = stages[0],stages[-1]
    check(start['free']>=limits['min_free'],'initial reserve')
    samples = [loads(line) for line in (out/'meter.jsonl').read_bytes().splitlines()]
    check(samples and stop['io_devices']>0 and (stop['tx']>start['tx'] or cell.get('method') in ('one','five','loss','fault') and stop['tx']==start['tx']) and stop['writes']>start['writes'],
          'unobserved I/O')
    digest=sha(out/'binding.json')
    check(any(s.get('binding')==digest and stages[1]['ns']<=s['ns']<stages[2]['ns'] for s in samples)
          and all(s.get('binding')==digest for s in samples if stages[2]['ns']<=s['ns']<stages[4]['ns']),
          'unbound service sample')
    trail=[start,*samples,stop]
    check(all(0<b['ns']-a['ns']<=2*NS for a,b in zip(trail,trail[1:])),'monitor gap')
    for series in (trail,stages):
        for a,b in zip(series,series[1:]):
            guard(start,b,limits)
            guard(a,b,limits)
    deltas={}
    for a,b in zip(stages,stages[1:]):
        phase = deltas[a['phase']]={k:b[k]-a[k] for k in ('ns','cpu_us','writes','tx','io_pressure_us')}
        if 'method' in cell:
            phase['disk_reads']=b['disk_reads']-a['disk_reads']
            check(phase['disk_reads']>=0,'disk counter reset')
        phase['volume_growth']=a['free']-b['free']
        phase['sampled_memory_max']=max([a['memory_current'],b['memory_current']]+
                [s['memory_current'] for s in samples if a['ns']<=s['ns']<=b['ns']])
        if a['phase'] in ('idle','service'):
            expected=(64 if a['phase']=='idle' else cell['interval_s'])*NS
            check(expected<=phase['ns']<expected+NS,'phase duration')
    check('width' in cell or deltas['drain']['ns']<=300*NS,'drain overrun')
    return deltas,stop['memory_peak'],start['ns'],stop['ns']


def replay(out,digest):
    index=out/'index.json'
    check(sha(index)==digest,'wrong external SHA-256')
    hashes=read(index)
    check(sha(out/'intent.json')==hashes['intent.json'],'changed intent')
    intent=read(out/'intent.json')
    plan,cell=intent['plan'],intent['cell']
    check(cell==c.plan_entry(plan,intent['index']),'wrong attempt')
    arm=cell['arm']
    check(inventory(out,arm,True,cell)==hashes,'substituted evidence')
    check(intent['noise']['busy_pct']<=plan['config']['policy']['max_background_busy_pct'] and
          intent['noise']['io_pct']<=plan['config']['policy']['max_io_pressure_pct'] and
          intent['noise']['min_available']>=sum(plan['config']['limits'][key]
                for key in ('memory','min_available_outside_budget')),'inadmissible pre-service conditions')
    check(intent['host']['limits']==plan['config']['limits'] and
          len(set(intent['host']['cpus']))==plan['config']['limits']['logical_cpus'],'host budget drift')
    cfg=plan['config']
    admit(cfg)
    phases,peak,start,end=accounting(out,cell,cfg['limits'])
    observed_start=admission.readback(out,intent,start,end) if cfg.get('study') else None
    if arm=='sovereign':
        verify=adapter(cfg,cell).replay
    else:
        from l1 import replay as verify
    result=verify(out,cfg,cell)
    cpu=sum(phases[k]['cpu_us'] for k in ('service','drain'))
    rows=result.pop('rows')
    if cell.get('method') in ('loss','fault'):
        check(len(rows)==3 and result['outage'] and result['terminal_escrow']==0,'outage accounting')
        metrics=dict(finalized=3,backlog_drain=0,late=0,diagnostic='mixed fault drill')
    elif 'width' in cell:
        check(result['active']==64 and result['terminal_escrow']==0,'unverified status cohort')
        on_clock=[r for r in rows if r['final_ns']<=364*NS]
        metrics=c.ladder.metrics(c.offers('payment',0),on_clock,64,cpu)
        metrics['censored']=len(rows)-len(on_clock)
        metrics['gate']='PASS' if (result['height']==184 and not metrics['late'] and
            not metrics['backlog_drain'] and phases['drain']['ns']<=300*NS) else 'HOLD'
    else:
        metrics=c.ladder.metrics(c.offers(cell['kind'],cell['repeat']),rows,cell['interval_s'],cpu)
    if arm=='sovereign':
        for r in rows:
            stamps=r['steps_ns']
            check(len(stamps)==len(r['txs']) and all(type(t) is int for t in stamps)
                  and all(a<b for a,b in zip([r['sent_ns']]+stamps,stamps))
                  and stamps[-1]==r['final_ns'],'invalid step timing')
    check(0 < max(r['final_ns'] for r in rows) <= phases['service']['ns']+phases['drain']['ns'],
          'outcome after measured interval')
    check(cpu>0 and result['active']==cfg['n'],'outcome or duty failure')
    if 'width' not in cell and cell.get('method') not in ('loss','fault'):
        check(metrics['finalized']==cell['offered'] and metrics['backlog_drain']==0 and metrics['late']==0,
              'outcome failure')
        check(all(r['final_ns']-r['due_ns']<=c.ladder.DEADLINES[cell['kind']]*NS for r in rows),'late control')
    metrics['backlog_windows']=[sum(r['due_ns']<t*NS<r['final_ns'] for r in rows)
                                + (cell['offered']-len(rows) if 'width' in cell else 0)
                                for t in range(64,cell['interval_s']+1,64)]
    queue=metrics['backlog_windows']
    stable=len(queue)<2 or queue[-1]<=queue[-2]
    metrics.update(backlog_stable=stable,finalized_per_offer_s=metrics['finalized']/cell['interval_s'],
                   offered_per_s=cell['offered']/cell['interval_s'],
                   cpu_s_per_completed=cpu/1e6/metrics['finalized'] if cell['kind'] not in ('refund','loss','fault') and metrics['finalized'] else None)
    check(stable,'growing backlog in final service window '+str(queue))
    binding=read(out/'binding.json')
    identity=binding['chain']
    lower=start+phases['startup']['ns']+phases['idle']['ns']
    upper=lower+phases['service']['ns']+phases['drain']['ns']
    observed=pin(binding['pids'])
    with (out/'meter.jsonl').open('rb') as meter:
        sampled=[s.get('resident') for s in map(loads,meter) if lower<s['ns']<upper]
    check(sampled and all(x==observed for x in sampled),'unverified concurrent service processes')
    metrics.update(concurrent_service_processes=len(binding['pids']),residency_samples=len(sampled))
    if arm=='sovereign':
        blocks=result['height']-identity.get('enrolled_height',0)
    else:
        blocks=result['height']-identity['pre']['height']
    check(blocks>0,'no finalized service history')
    # Ratios describe the whole observed service and drain, never a per-process CPU sample.
    usage={k:sum(phases[p][k] for p in ('service','drain')) for k in ('cpu_us','writes','tx')}
    counts=dict(observed_identity=result['active'],finalized_block=blocks)
    if arm=='sovereign':
        counts['pool']=cfg['topology']['pool_count']
    metrics['normalized']={name:{k:v/count for k,v in usage.items()} for name,count in counts.items()}
    chain=identity['id'] if arm=='sovereign' else identity['identity']['el_genesis']
    if cfg.get('study'):
        result['admission']=observed_start
        result['outcomes']=outcomes.report(cell,rows,metrics,phases,peak,result)
    return dict(plan=pin(plan),cell=cell,host=intent['host'],start=start,end=end,phases=phases,
                peak_bytes=peak,metrics=metrics,chain=chain,
                qualification='observation' if 'width' in cell else 'verified',comparison=cfg['comparison'],score_eligible=False,
                evidence=digest,**result)


def execute(root, run, plan, i, prior, wheel, bins):
    cfg = plan['config']
    cell = c.plan_entry(plan, i)
    admit(cfg)
    limits = cfg['limits']
    cg, machine = scope(root, limits)
    assets(wheel, bins)
    issues = operations.preflight(root, cfg)
    check(not issues, ' | '.join(issues))
    if cfg.get('study'):
        # All expensive scope, installation and capacity checks precede sampling.
        run,record=admission.commit(root,run,plan,i,prior,machine)
        noise=record['noise']
    else:
        noise = screen(machine['cpus'], limits)
    check(noise['busy_pct'] <= cfg['policy']['max_background_busy_pct'] and
          noise['io_pct'] <= cfg['policy']['max_io_pressure_pct'], 'incumbent pressure')
    check(host.volume(root) >= limits['min_free'], 'retention allowance lost')
    out = run/'keyless'
    out.mkdir()
    (run/'work').mkdir()
    intent=dict(plan=plan,index=i,cell=cell,host=machine,noise=noise,prior=prior)
    if cfg.get('study'):
        intent['admission']=record
    write(out/'intent.json',intent)
    cmd = [sys.executable,'-I','-B',str(HERE/'runner.py')]
    supervise(run,cg,cmd+['worker',str(root),str(run),str(wheel),str(bins)],limits)
    write(out/'index.json',inventory(out,cell['arm'],cell=cell))
    digest = sha(out/'index.json')
    before = sample_host(cg,root)
    restored = run/'restore'
    # Package only the fixed public inventory. Store uncompressed for exact sizing.
    public=set(read(out/'index.json'))|{'index.json'}
    needed=sum((out/name).stat().st_size+4096 for name in public)
    check(before['free']>limits['stop_free']+2*needed+65536,'archive and restore would consume reserve')
    with ZipFile(run/'proof.zip','x',allowZip64=True) as z:
        for name in sorted(public):
            z.write(out/name,name)
    packaged=sample_host(cg,root)
    guard(before,packaged,limits)
    with ZipFile(run/'proof.zip') as z:
        check(len(z.namelist())==len(public) and set(z.namelist())==public,'invalid archive members')
        restored.mkdir()
        from shutil import copyfileobj
        for name in sorted(public):
            with z.open(name) as source,(restored/name).open('xb') as dest:
                copyfileobj(source,dest)
    unpacked=sample_host(cg,root)
    guard(packaged,unpacked,limits)
    with (run/'replay.log').open('xb') as log:
        result = subprocess.run(cmd+['replay',str(restored),digest,str(wheel)],cwd=restored,
            env=dict(os.environ,HOME=str(restored),TMPDIR=str(run)),check=True,
            stdout=subprocess.PIPE,stderr=log,timeout=limits['seconds'])
    row = loads(result.stdout)
    after = sample_host(cg,root)
    guard(unpacked,after,limits)
    guard(before,after,limits)
    recovered = {k:after[k]-before[k] for k in ('ns','cpu_us','writes','tx')}
    recovered['volume_growth'] = before['free']-after['free']
    row.update(prior=prior,restore_and_keyless_replay=recovered,
               peak_including_recovery=after['memory_peak'],archive=sha(run/'proof.zip'))
    if cfg.get('study'):
        span={}
        for label,a,b in [('package',before,packaged),('extract',packaged,unpacked),('replay',unpacked,after)]:
            span[label]={k:b[k]-a[k] for k in ('ns','cpu_us','writes','disk_reads','tx')}
            span[label]['free_drop']=a['free']-b['free']
        row.update(recovery_phases=span,archive_bytes=(run/'proof.zip').stat().st_size)
    write(run/'verified.json',row)


if __name__=='__main__':
    if len(sys.argv)==6 and sys.argv[1]=='worker':
        root,run,wheel,bins=map(Path,sys.argv[2:])
        child(argparse.Namespace(root=root,run=run,wheel=wheel,bins=bins))
    elif len(sys.argv)==5 and sys.argv[1]=='replay':
        assets(Path(sys.argv[4]),None)
        print(encode(replay(Path(sys.argv[2]),sys.argv[3])).decode())
    else:
        raise SystemExit('internal worker or isolated replay only')
