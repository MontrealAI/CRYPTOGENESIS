"""Run one fresh isolated arm or recheck an already pinned signer-free bundle."""
import argparse
import fcntl
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import platform
import shutil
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
    check(not report['holds'],'preflight '+','.join(report['holds']))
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
    for k in ('tx','writes'):
        check(b[k]-a[k]<limits[k],'excess '+k)
    check(b['free']>limits['stop_free'] and a['free']-b['free']<limits['growth'],'disk reserve')
    check(b['memory_peak']<limits['memory'] and b['oom_kill']==0,'RAM limit')
    check(b['throttled_us']==a['throttled_us'] and a['throttled_us'] is not None,'throttling')


def append(path, row):
    with path.open('ab') as f:
        f.write(encode(row)+b'\n')


def adapter(cfg):
    if cfg['topology']['adapter']=='rotating':
        import rotating
        return rotating
    import native
    return native


def admit(cfg):
    c.validate(cfg)
    check(not cfg['holds'],' | '.join(cfg['holds']))
    check(all(x['implemented'] for x in cfg['layouts']),'unsupported adapter')
    check(cfg['n'] in (*c.RUNGS,*cfg['extend']),'unregistered milestone. Generate and review a prospective ladder first')


def child(args):
    run=args.run
    out=run/'keyless'
    intent=read(out/'intent.json')
    cfg,cell=intent['plan']['config'],intent['cell']
    check(run.parent==args.root and cell==c.plan_entry(intent['plan'],intent['index']),'wrong workspace or arm')
    admit(cfg)
    cg,machine=scope(args.root,cfg['limits'],True)
    check(machine==intent['host'],'machine mismatch')
    lib=assets(args.wheel,args.bins)
    def phase(name):
        append(out/'phases.jsonl',dict(phase=name,**host.snapshot(cg,run)))
    if cell['arm']=='sovereign':
        adapter(cfg).run(run/'work',out,cfg,cell,lib,phase)
    else:
        import l1
        l1.run(run/'work',out,cfg,cell,args.bins,phase)


def supervise(run,cg,cmd,limits):
    out=run/'keyless'
    first=host.snapshot(cg,run)
    append(out/'phases.jsonl',dict(phase='startup',**first))
    env=dict(os.environ,HOME=str(run),TMPDIR=str(run),NO_PROXY='127.0.0.1,localhost',
             no_proxy='127.0.0.1,localhost',PYTHONDONTWRITEBYTECODE='1')
    with (run/'private.log').open('xb') as stream:
        proc=subprocess.Popen(cmd,env=env,cwd=run,stdin=subprocess.DEVNULL,stdout=stream,
                              stderr=subprocess.STDOUT,start_new_session=True)
        try:
            bound=None
            while proc.poll() is None:
                sample=host.snapshot(cg,run)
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
                check(sample['ns']-first['ns']<3600*NS,'harness timeout')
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
            append(out/'phases.jsonl',dict(phase='stopped',**host.snapshot(cg,run)))


def inventory(out,arm,final=False):
    allowed=COMMON|FILES[arm]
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
    check(samples and stop['io_devices']>0 and stop['tx']>start['tx'] and stop['writes']>start['writes'],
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
        phase['volume_growth']=a['free']-b['free']
        phase['sampled_memory_max']=max([a['memory_current'],b['memory_current']]+
                [s['memory_current'] for s in samples if a['ns']<=s['ns']<=b['ns']])
        if a['phase'] in ('idle','service'):
            expected=(64 if a['phase']=='idle' else cell['interval_s'])*NS
            check(expected<=phase['ns']<expected+NS,'phase duration')
    check(deltas['drain']['ns']<=300*NS,'drain overrun')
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
    check(inventory(out,arm,True)==hashes,'substituted evidence')
    check(intent['noise']['busy_pct']<=plan['config']['policy']['max_background_busy_pct'] and
          intent['noise']['io_pct']<=plan['config']['policy']['max_io_pressure_pct'] and
          intent['noise']['min_available']>=sum(plan['config']['limits'][key]
                for key in ('memory','min_available_outside_budget')),'inadmissible pre-service conditions')
    check(intent['host']['limits']==plan['config']['limits'] and
          len(set(intent['host']['cpus']))==plan['config']['limits']['logical_cpus'],'host budget drift')
    cfg=plan['config']
    admit(cfg)
    phases,peak,start,end=accounting(out,cell,cfg['limits'])
    if arm=='sovereign':
        verify=adapter(cfg).replay
    else:
        from l1 import replay as verify
    result=verify(out,cfg,cell)
    cpu=sum(phases[k]['cpu_us'] for k in ('service','drain'))
    rows=result.pop('rows')
    metrics=c.ladder.metrics(c.offers(cell['kind'],cell['repeat']),rows,cell['interval_s'],cpu)
    if arm=='sovereign':
        for r in rows:
            stamps=r['steps_ns']
            check(len(stamps)==len(r['txs']) and all(type(t) is int for t in stamps)
                  and all(a<b for a,b in zip([r['sent_ns']]+stamps,stamps))
                  and stamps[-1]==r['final_ns'],'invalid step timing')
    check(0 < max(r['final_ns'] for r in rows) <= phases['service']['ns']+phases['drain']['ns'],
          'outcome after measured interval')
    check(cpu>0 and metrics['finalized']==cell['offered'] and metrics['backlog_drain']==0
          and metrics['late']==0 and result['active']==cfg['n'],'outcome or duty failure')
    check(all(r['final_ns']-r['due_ns']<=c.ladder.DEADLINES[cell['kind']]*NS for r in rows),'late control')
    metrics['backlog_windows']=[sum(r['due_ns']<t*NS<r['final_ns'] for r in rows)
                                for t in range(64,cell['interval_s']+1,64)]
    queue=metrics['backlog_windows']
    stable=len(queue)<2 or queue[-1]<=queue[-2]
    metrics.update(backlog_stable=stable,offered_per_s=len(rows)/cell['interval_s'],
                   cpu_s_per_completed=cpu/1e6/len(rows) if cell['kind']!='refund' else None)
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
    return dict(plan=pin(plan),cell=cell,host=intent['host'],start=start,end=end,phases=phases,
                peak_bytes=peak,metrics=metrics,chain=chain,
                qualification='verified',comparison=cfg['comparison'],score_eligible=False,
                evidence=digest,**result)

def previous(root,plan,attempts):
    records=[]
    for run,digest in attempts:
        path=root/run
        check(path.parent==root and path.resolve()==path and path.name.startswith('u3-'),'invalid attempt')
        check(sha(path/'verified.json')==digest,'receipt substitution')
        row=read(path/'verified.json')
        check(sha(path/'keyless/index.json')==row['evidence'] and
              read(path/'keyless/index.json')==inventory(path/'keyless',row['cell']['arm'],True),
              'earlier archive changed')
        check(row['prior']==pin(attempts[:len(records)]),'history splice')
        records.append(row)
    c.ensure_serial(records,plan)
    return records


def room(records,limits):
    # Exploratory admission screen only. A doubled footprint must fit each registered limit.
    if not records or not all('phases' in r and 'restore_and_keyless_replay' in r for r in records):
        return False
    for r in records:
        phases=list(r['phases'].values())+[r['restore_and_keyless_replay']]
        if (2*max(r['peak_bytes'],r.get('peak_including_recovery',0))>=limits['memory'] or
            any(2*sum(p[k] for p in phases)>=limits[k] for k in ('tx','writes')) or
            2*sum(max(p.get('volume_growth',0),0) for p in phases)>=limits['growth'] or
            any(2*p['cpu_us']*1000>=limits['logical_cpus']*p['ns'] for p in phases if p['ns']>=NS)):
            return False
    return True


def campaign(plan,records):
    n=plan['config']['n']
    count=c.ensure_serial(records,plan)
    complete=count==len(plan['cells']) and n!=7
    return dict(n=n,verified_arms=count,complete=complete,verified_repeats=3 if complete else 0,
                replay_verified=complete,comparison=plan['config']['comparison'],headroom_ok=complete and room(records,plan['config']['limits']),
                score_eligible=False,verdict='GO for supported layouts only' if complete else 'HOLD')


def launch(args):
    root=args.root
    plan=read(args.plan)
    cfg=plan['config']
    c.validate(cfg)
    check(sha(args.plan)==args.digest,'wrong plan SHA-256')
    admit(cfg)
    cg,machine=scope(root,cfg['limits'])
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        book=root/('u3-'+pin(plan)+'.jsonl')
        history=[loads(line) for line in book.read_bytes().splitlines()] if book.exists() else []
        records=previous(root,plan,history)
        overlap=cfg['n']==25 and cfg['topology']['adapter']=='rotating'
        if cfg['n'] not in (7,25) or overlap:
            check(args.prior is not None,'required predecessor')
            before=read(args.prior)
            check(before==c.freeze(before['config']),'source or policy drift')
            journal=root/('u3-'+pin(before)+'.jsonl')
            old=previous(root,before,[loads(s) for s in journal.read_bytes().splitlines()])
            check(old and old[0]['host']==machine,'predecessor allocation')
            check(before['config']['series']==cfg['series'],'changed progression contract')
            prior=campaign(before,old)
            if overlap:
                check(prior['n']==25 and prior['complete'] and before['config']['topology']['adapter']=='full',
                      'complete the full 25 diagnostic before a rotating overlap')
            else:
                c.advance(prior,cfg['n'],cfg['extend'])
        i=len(history)
        cell=c.plan_entry(plan,i)
        check(not records or records[0]['host']==machine,'different host or allocation')
        run=root/f'u3-{pin(plan)}-{i:03d}'
        # Exclusive, persistent: a failure stays visible and cannot be skipped or overwritten.
        run.mkdir(mode=0o700)
        out=run/'keyless'
        out.mkdir(mode=0o700)
        (run/'work').mkdir(mode=0o700)
        try:
            assets(args.wheel,args.bins)
            issues=operations.preflight(root,cfg)
            check(not issues,' | '.join(issues))
            noise=screen(machine['cpus'],cfg['limits'])
            check(noise['busy_pct']<=cfg['policy']['max_background_busy_pct'] and
                  noise['io_pct']<=cfg['policy']['max_io_pressure_pct'],'incumbent pressure. Postpone')
            write(out/'intent.json',dict(plan=plan,index=i,cell=cell,host=machine,noise=noise,prior=pin(history)))
            cmd=[sys.executable,'-I','-B',str(HERE/'runner.py')]
            supervise(run,cg,cmd+['worker',str(root),str(run),str(args.wheel),str(args.bins)],cfg['limits'])
            write(out/'index.json',inventory(out,cell['arm']))
            digest=sha(out/'index.json')
            print('Inventory SHA-256',digest,flush=True)
            # Restore the allowlist to a new directory. No signer paths in the replay arguments.
            restored=run/'restored'
            before=host.snapshot(cg,root)
            shutil.copytree(out,restored)
            with (run/'replay.log').open('xb') as log:
                result=subprocess.run(cmd+['replay',str(restored),digest,str(args.wheel)],
                           cwd=restored,env=dict(os.environ,HOME=str(restored),TMPDIR=str(run)),
                           check=True,stdout=subprocess.PIPE,stderr=log,timeout=3600)
            row=loads(result.stdout)
            after=host.snapshot(cg,root)
            guard(before,after,cfg['limits'])
            recovered={k:after[k]-before[k] for k in ('ns','cpu_us','writes','tx')}
            recovered['volume_growth']=before['free']-after['free']
            row.update(prior=pin(history),restore_and_keyless_replay=recovered,
                       peak_including_recovery=after['memory_peak'])
            c.ensure_serial(records+[row],plan)
            write(run/'verified.json',row)
            append(book,[run.name,sha(run/'verified.json')])
            print(json.dumps(campaign(plan,records+[row]),sort_keys=True))
        except BaseException as exc:
            write(run/'hold.json',dict(index=i,cell=cell,reason=str(exc),status='HOLD'))
            raise
    finally:
        os.close(fd)



def transient(root,plan_path,plan,wheel,bins,cpus,before):
    """One new, system-managed, unprivileged cgroup per arm. No changes to host units."""
    budget=plan['config']['limits']
    check(len(set(cpus))==len(cpus)==budget['logical_cpus'] and
          all(type(i) is int and i>=0 for i in cpus),'CPU selection')
    cmd=['systemd-run','--quiet','--wait','--collect','--pipe','--no-ask-password',
         '--uid='+str(os.getuid()),'--gid='+str(os.getgid()),
         '--property=PrivateNetwork=yes','--property=NoNewPrivileges=yes','--property=UMask=0077',
         '--property=MemoryAccounting=yes','--property=CPUAccounting=yes','--property=IOAccounting=yes',
         '--property=MemorySwapMax=0','--property=MemoryMax='+str(budget['memory']),
         '--property=AllowedCPUs='+','.join(map(str,cpus)),
         '--setenv=APPROVED_SSD_WORKSPACE='+str(root),
         '--setenv=CRYPTOGENESIS_BUNDLED_LIBCRYPTO='+os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO'],
         '--setenv=TMPDIR='+str(root),
         sys.executable,'-I','-B',str(HERE/'runner.py'),'next',str(root),str(plan_path),
         sha(plan_path),str(wheel),str(bins)]
    if before:
        cmd.extend(['--prior',str(before)])
    return cmd


def series(args):
    # An existing, authorized scope manager is required. Never request privileges in this loop.
    check(platform.freedesktop_os_release().get('ID')=='ubuntu' and os.getuid()!=0,'Ubuntu owner only')
    root=args.root
    check(root.is_absolute() and root.resolve()==root and root==Path(os.environ['APPROVED_SSD_WORKSPACE'])
          and root.stat().st_uid==os.getuid() and root.stat().st_dev!=Path('/').stat().st_dev,'SSD path')
    check(args.plan.is_absolute() and sha(args.plan)==args.digest,'plan digest')
    plan=read(args.plan)
    c.plan_entry(plan,0)
    cfg=plan['config']
    admit(cfg)
    check(cfg['n']==25 and cfg['topology']['adapter']=='full','series begins at full 25')
    assets(args.wheel,args.bins)
    cpus=[int(x) for x in args.cpu_list.split(',')]
    before=None
    for profile in cfg['series']:
        n=profile['n']
        if n==25:
            path=args.plan
        else:
            limits=cfg['limits']
            plan=c.freeze(c.config(**profile,cpus=limits['logical_cpus'],ram=limits['memory']//host.GIB,
                                 series_proof_bytes=cfg['series'][-1]['proof_bytes'],
                                 series_committee=cfg['series'][-1]['committee'],extend=cfg['extend']))
            path=root/('plan-'+pin(plan)+'.json')
            if not path.exists():
                write(path,plan)
        check(plan==read(path),'changed plan')
        admit(plan['config'])
        book=root/('u3-'+pin(plan)+'.jsonl')
        def entries():
            return [loads(line) for line in book.read_bytes().splitlines()] if book.exists() else []
        prior=previous(root,plan,entries())
        for i in range(len(prior),len(plan['cells'])):
            check(read(path)==plan and len(entries())==i,'concurrent campaign')
            cmd=transient(root,path,plan,args.wheel,args.bins,cpus,before)
            subprocess.run(cmd,check=True,stdin=subprocess.DEVNULL)
            check(len(entries())==i+1,'missing scope receipt')
        verified=campaign(plan,previous(root,plan,entries()))
        check(verified['complete'],'incomplete ladder rung')
        before=path


def main():
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    subs=cli.add_subparsers(dest='action',required=True)
    p=subs.add_parser('plan')
    p.add_argument('file',type=Path)
    for key,default in dict(n=25,native=None,eth=1,native_signers=None,eth_signers=1,cpus=16,ram=96).items():
        p.add_argument('--'+key.replace('_','-'),type=int,default=default)
    p.add_argument('--adapter',choices=['full','rotating'],default='full')
    p.add_argument('--committee',type=int)
    p.add_argument('--extend',type=int,nargs='+')
    p.add_argument('--proof-bytes',type=int)
    p.add_argument('--pool-sizes',type=int,nargs='+')
    p.add_argument('--series-proof-bytes',type=int,default=1<<30)
    p.add_argument('--series-committee',type=int,default=5)
    p=subs.add_parser('preflight')
    p.add_argument('plan',type=Path)
    p.add_argument('digest')
    p.add_argument('root',type=Path)
    p.add_argument('wheel',type=Path)
    p.add_argument('bins',type=Path)
    p=subs.add_parser('replay')
    p.add_argument('out',type=Path)
    p.add_argument('digest')
    p.add_argument('wheel',type=Path)
    for name in ('next','worker','series'):
        p=subs.add_parser(name)
        p.add_argument('root',type=Path)
        if name in ('next','series'):
            p.add_argument('plan',type=Path)
            p.add_argument('digest')
            if name=='series':
                p.add_argument('--cpu-list',required=True)
            else:
                p.add_argument('--prior',type=Path)
        else:
            p.add_argument('run',type=Path)
        p.add_argument('wheel',type=Path)
        p.add_argument('bins',type=Path)
    args=cli.parse_args()
    if args.action=='plan':
        values={k:v for k,v in vars(args).items() if k not in ('file','action')}
        write(args.file,c.freeze(c.config(**values)))
        print(sha(args.file))
        print('\n'.join(c.config(**values)['holds']),file=sys.stderr)
    elif args.action=='preflight':
        check(sha(args.plan)==args.digest,'plan SHA-256')
        plan=read(args.plan)
        c.plan_entry(plan,0)
        cfg=plan['config']
        admit(cfg)
        _,machine=scope(args.root,cfg['limits'])
        assets(args.wheel,args.bins)
        issues=operations.preflight(args.root,cfg)
        check(not issues,' | '.join(issues))
        noise=screen(machine['cpus'],cfg['limits'])
        check(noise['busy_pct']<=cfg['policy']['max_background_busy_pct'] and
              noise['io_pct']<=cfg['policy']['max_io_pressure_pct'],'background pressure')
        print(encode(dict(preflight='PASS',dispatch=False,observed_identities=None,noise=noise,
                          plan=pin(plan),host=pin(machine))).decode())
    elif args.action=='replay':
        assets(args.wheel,None)
        print(encode(replay(args.out,args.digest)).decode())
    elif args.action=='series':
        series(args)
    elif args.action=='worker':
        child(args)
    else:
        launch(args)


if __name__=='__main__':
    main()
