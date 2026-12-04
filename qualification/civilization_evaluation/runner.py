"""Offline solver runner with per-method root, network, CPU, memory and elapsed-time isolation."""
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from .common import HERE, canonical, decode_json, file_hash, require


MAX_PLAN_BYTES = 2**23


def limits():
    resource.setrlimit(resource.RLIMIT_AS,(2**30,2**30))
    resource.setrlimit(resource.RLIMIT_CPU,(29,30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_PLAN_BYTES,MAX_PLAN_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})


def isolated_command(td, solver, extra=()):
    root=td/'root';root.mkdir();inputdir=td/'input';inputdir.mkdir();output=td/'output';output.mkdir()
    shutil.copyfile(solver,inputdir/'solution.py')
    for file in extra:
        relative=file.resolve().relative_to(Path(solver).resolve().parent)
        require(file.is_file() and relative.as_posix() not in ('case.json','solution.py') and all(part not in ('','.','..') for part in relative.parts),'unexpected runtime companion')
        target=inputdir/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,target)
    cmd=['unshare','--user','--map-root-user','--mount','--net','--fork','--kill-child','--','/bin/sh',str(HERE/'isolated.sh'),str(root),str(inputdir),str(output),sys.base_prefix,sys.prefix]
    env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C.UTF-8','HOME':'/tmp','TMPDIR':'/tmp','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','VECLIB_MAXIMUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1','HIGHS_THREADS':'1'}
    return cmd,env,inputdir,output


def read_plan(output):
    directory = os.open(output, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        descriptor = os.open('plan.json', flags, dir_fd=directory)
    finally:
        os.close(directory)
    try:
        info = os.fstat(descriptor)
        require(stat.S_ISREG(info.st_mode), 'solver output must be a regular file')
        require(info.st_size <= MAX_PLAN_BYTES, 'solver output exceeds the byte limit')
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(info.st_size + 1)
        require(len(raw) == info.st_size, 'solver output size changed while reading')
    finally:
        os.close(descriptor)
    plan = decode_json(raw)
    require(isinstance(plan, dict), 'solver output must be a JSON object')
    canonical(plan)  # Later reports require finite JSON values and encodable text.
    return plan


def run(solver, case, extra=()):
    t0=time.perf_counter_ns()
    with TemporaryDirectory(prefix='r01-solver-') as d:
        td=Path(d); cmd,env,inputdir,out=isolated_command(td,solver,extra)
        (inputdir/'case.json').write_bytes(canonical(case)); t1=time.perf_counter_ns()
        with (td/'log').open('w+b') as log:
            p=subprocess.Popen(cmd+['--case','/input/case.json','--output','/output/plan.json'],stdout=log,stderr=log,env=env,preexec_fn=limits,start_new_session=True)
            while True:
                pid,status,usage=os.wait4(p.pid,os.WNOHANG)
                if pid:
                    p.returncode=os.waitstatus_to_exitcode(status);break
                if (time.perf_counter_ns()-t1)>30_000_000_000:
                    os.killpg(p.pid,signal.SIGKILL);_,status,usage=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status);break
                time.sleep(.001)
            t2=time.perf_counter_ns();log.seek(0);snippet=log.read(8192).decode('utf-8',errors='replace')
        stats={'setup_ns':t1-t0,'process_ns':t2-t1,'cpu_ns':round((usage.ru_utime+usage.ru_stime)*1e9),'peak_rss_bytes':usage.ru_maxrss*1024,'exit_code':p.returncode,'network_namespace':'offline','mount_scope':'only solver, case, optional enrolled runtime companions, system runtime and writable output','logical_cpu':1,'address_space_bytes':2**30,'solver_sha256':file_hash(solver)}
        if p.returncode!=0:
            return None,{**stats,'error':snippet[-2700:]}
        try:
            plan = read_plan(out)
        except (OSError, ValueError, RecursionError) as error:
            stats['total_observed_ns'] = time.perf_counter_ns() - t0
            stats['error'] = f'invalid solver output: {error}'
            stats['solver_log_tail'] = snippet[-2700:]
            return None, stats
        stats['total_observed_ns']=time.perf_counter_ns()-t0
        return plan,stats
