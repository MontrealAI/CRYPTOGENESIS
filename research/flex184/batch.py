"""Restartable serial private TEST runner. One successful cold replay per advance."""
import argparse
import fcntl
from itertools import count
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import time
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import build, c, check, encode, pin, placement, schedule, sha, validate, workload
from run import execute, sync
sys.path.insert(0, str(HERE))
from verify import inventory
import host

PY = [sys.executable, '-I', '-B']
ORDER = ((5,25,1), (1,5,25), (5,25,1), (25,1,5))
MiB = 1024**2


def programme(mode, layout=None, pool=None):
    if layout:
        yield dict(p=validate(layout), kind='compact', repeat=1)
        return
    for rep,order in enumerate(ORDER):
        for d in order:
            yield dict(p=placement(25,d,25), kind='compact' if rep else 'fault', repeat=rep)
    n = 25
    while True:
        if mode=='ubuntu':
            # Fixed signer count first. The ETH companion varies signer clients too.
            for companion in ([False, True] if n==25 else [False]):
                for rep,order in enumerate(ORDER):
                    for j,kind in enumerate(c.WORK):
                        for d in (order if j%2==0 else order[::-1]):
                            if companion and d==25:
                                continue
                            yield dict(p=placement(n,d,d if companion else n,25 if n==25 else 5),
                                       kind=kind,repeat=rep)
        elif n>25:
            yield dict(p=placement(n,5,min(pool or n,n),5),kind='compact',repeat=1)
        n = 64 if n==25 else 2*n


def memory():
    row = next(s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
    return int(row.split()[1])*1024


def capacity(root,cell,history,scope):
    free,ram = shutil.disk_usage(root).free,memory()
    p = cell['p']
    n,k,w,d = p['n'],p['committee'],len(p['workers']),len(p['nodes'])
    h = len(list(schedule(p,workload(cell['kind'],cell['repeat'])[0])))
    disk = h*(3*(1+3*k)*28000 + (2400000 if n!=k else 240000))
    peak = (12*w+22*d+160)*MiB
    matched = [x for x in history if x['nodes']==d and x['committee']==k and x['kind']==cell['kind']
               and x['repeat']==cell['repeat'] and x['identities']!=n]
    if matched:
        last = matched[-1]
        peak = max(peak,round(last['metrics']['sampled_peak_pss']*max(1,w/last['workers'])*1.10))
        if len(matched)>=2 and matched[-1]['identities']==2*matched[-2]['identities']==n//2:
            disk = round(1.15*h*max((x['metrics']['setup_allocated']+x['metrics']['disk_growth'])
                                   /x['height'] for x in matched[-2:]))
    fs = max((line.split()[1:3] for line in Path('/proc/mounts').read_text().splitlines()
              if root.is_relative_to(line.split()[1])),key=lambda x:len(x[0]))[1]
    if fs in ('tmpfs','ramfs'):
        peak += disk
    reasons = []
    # Preserve space for exporting the completed arm as well as its journals.
    if peak+ram//5>=ram or scope and peak>=int((scope/'memory.max').read_text()):
        reasons.append('RAM headroom')
    if disk+free//10>=free:
        reasons.append('disk headroom')
    nofile = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
    if nofile!=resource.RLIM_INFINITY and nofile<max(2*(w+d)+20,n+20,4*((n+w-1)//w)+16):
        reasons.append('file descriptors')
    return dict(ram=ram,free=free,ram_floor=ram//5,disk_floor=free//10,projected_ram=peak,
                projected_disk=disk,filesystem=fs,heights=h,hold=reasons)


def check_result(x,cell,cpus,seen):
    p = cell['p']
    rows,_ = workload(cell['kind'],cell['repeat'])
    check(x['placement']==pin(p) and x['active']==p['n'] and x['kind']==cell['kind']
          and x['repeat']==cell['repeat'] and x['cpus']==cpus and x['chain'] not in seen
          and x['terminal_escrow']==0 and x['sites']==1 and x['trace']==pin(rows),'result mismatch')
    values = list(x['metrics']['outcomes'].values())
    check(sum(v['finalized'] for v in values)==len(rows) and
          not any(v['backlog_after'] for v in values),'unresolved workload')
    if x['kind'] in c.WORK:
        check(max(v['p99_s'] for v in values)<=c.ladder.DEADLINES[x['kind']],'deadline breach')
    seen.add(x['chain'])


def supervise(path,start,scope,workspace):
    limits = start['limits']
    with (path/'private.log').open('xb') as out, (path/'meter.jsonl').open('xb') as log:
        proc = subprocess.Popen(PY+[str(HERE/'batch.py'),'worker',str(path)],stdout=out,
                                stderr=out,start_new_session=True)
        bound = None
        observed = False
        try:
            while proc.poll() is None:
                check(not (workspace/'STOP').exists() and not (path.parent/'STOP').exists(),'operator stop')
                check(memory()>limits['ram_floor'] and
                      shutil.disk_usage(path).free>limits['disk_floor'],'lost headroom')
                if scope is not None:
                    snapshot = host.snapshot(scope,workspace)
                    check(not snapshot['oom_kill'] and snapshot['memory_current']<
                          int((scope/'memory.max').read_text()),'scope memory')
                    launch = path/'public/launch.json'
                    if launch.exists() and (path/'public/blocks.jsonl').exists():
                        digest = sha(launch)
                        check(bound is None or bound==digest,'launch binding changed')
                        bound = digest
                        row = c.read(launch)
                        assigned = [s[0] for s in row['signers']]+[s[1] for s in row['initial']]
                        live = set(map(int,(scope/'cgroup.procs').read_text().split()))
                        snapshot.update(binding=bound,present=sorted(live.intersection(assigned)))
                        if len(snapshot['present'])==len(assigned):
                            observed = True
                        elif start['cell']['kind']!='fault' and not (path/'public/finish.json').exists():
                            raise ValueError('assigned process disappeared')
                    log.write(encode(snapshot)+b'\n')
                    log.flush()
                time.sleep(.5)
            check(proc.returncode==0,'producer failed, preserve original directory')
            if scope:
                check(observed and bound==sha(path/'public/launch.json'),'unobserved placement')
                check((scope/'cgroup.procs').read_text().split()==[str(os.getpid())],'live descendants')
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                proc.wait()


def controller(root,mode,layout,pool,through):
    check(root.is_absolute() and root.resolve()==root and root.is_dir() and
          root.stat().st_uid==os.getuid()!=0 and root.stat().st_mode & 0o077==0,'private workspace')
    lock = os.open(root,os.O_DIRECTORY)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    target = root/('flex-'+mode+('-'+pin(layout) if layout else ''))
    target.mkdir(exist_ok=True,mode=0o700)
    check(target.resolve()==target and target.stat().st_uid==os.getuid(),'batch location')
    cpus = sorted(os.sched_getaffinity(0))
    scope = None
    if mode=='ubuntu':
        import platform
        from control import controls
        check(root==Path(os.environ['APPROVED_SSD_WORKSPACE']) and
              platform.freedesktop_os_release()['VERSION_ID']=='24.04','approved Ubuntu workspace')
        check(not set(host.screen(root)['holds'])-{'initial_free'},'dedicated SSD and loopback required')
        scope = host.group()
        check((scope/'cpu.max').read_text().split()[0]=='max' and
              (scope/'memory.swap.max').read_text().strip()=='0' and
              (scope/'cgroup.procs').read_text().split()==[str(os.getpid())] and
              (scope/'memory.max').read_text().strip().isdigit(),'fresh accounted scope')
        controls(root)
    plan = dict(mode=mode,cpus=cpus,layout=layout,pool=pool,build=build(),controller=sha(HERE/'batch.py'),
                reader=sha(HERE/'verify.py'),memory_max=int((scope/'memory.max').read_text()) if scope else None,
                device=pin([root.stat().st_dev,root.stat().st_ino]))
    if not (target/'plan.json').exists():
        check(not list(target.iterdir()),'orphaned batch')
        sync(target/'plan.json',plan)
    check(c.read(target/'plan.json')==plan,'host, source or plan changed')
    prior,known,history = pin(plan),set(),[]
    for i,cell in enumerate(programme(mode,layout,pool)):
        if through and cell['p']['n']>through:
            return
        check(build()==plan['build'] and sha(HERE/'verify.py')==plan['reader'] and
              sha(HERE/'batch.py')==plan['controller'],'source drift during series')
        path = target/f'arm-{i:05d}'
        check(path.resolve()==path,'arm location')
        check(not (root/'STOP').exists() and not (target/'STOP').exists(),'operator stop')
        if path.exists():
            check((path/'start.json').is_file(),'unresolved dispatch')
            start = c.read(path/'start.json')
            check(start['prior']==prior and start['cell']==cell,'dispatch drift')
            check((path/'stopped.json').is_file(),'interrupted producer, no blind retry')
        else:
            check(not any(d.name>path.name for d in target.glob('arm-*')),'history gap')
            if scope:
                host.quiet(cpus)
            limits = capacity(root,cell,history,scope)
            if limits['hold']:
                sync(target/f'hold-{i}-{time.time_ns()}.json',dict(prior=prior,cell=cell,limits=limits))
                raise ValueError(limits)
            path.mkdir(mode=0o700)
            start = dict(prior=prior,cell=cell,limits=limits,started=time.time_ns())
            sync(path/'start.json',start)
            supervise(path,start,scope,root)
            sync(path/'stopped.json',dict(receipt=inventory(path/'public'),meter=sha(path/'meter.jsonl'),
                                          ended=time.time_ns()))
        stopped = c.read(path/'stopped.json')
        digest = stopped['receipt']
        check(inventory(path/'public')==digest and sha(path/'meter.jsonl')==stopped['meter'],'changed evidence')
        result = c.loads(subprocess.check_output(PY+[str(HERE/'verify.py'),str(path/'public'),'--receipt',digest]))
        check_result(result,cell,cpus,known)
        record = dict(start=pin(start),stopped=pin(stopped),result=result)
        if (path/'pass.json').exists():
            check(c.read(path/'pass.json')==record,'changed checkpoint')
        else:
            sync(path/'pass.json',record)
        history.append(result)
        prior = pin(record)
        print(i,result['active'],result['nodes'],result['kind'],digest,flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=('lab','ubuntu','worker'))
    parser.add_argument('root',type=Path)
    parser.add_argument('--layout',type=Path)
    parser.add_argument('--pool',type=int)
    parser.add_argument('--through',type=int)
    args = parser.parse_args()
    if args.mode=='worker':
        row = c.read(args.root/'start.json')
        limits = row['limits']
        execute(args.root,**row['cell'],ram_floor=limits['ram_floor'],disk_floor=limits['disk_floor'])
    else:
        check(args.mode=='lab' or not (args.layout or args.pool),'custom cells are diagnostic only')
        check(args.pool is None or args.pool>0,'invalid signer process count')
        controller(args.root,args.mode,c.read(args.layout) if args.layout else None,args.pool,args.through)

