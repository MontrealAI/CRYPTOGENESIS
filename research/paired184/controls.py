"""Development-only smoke. Serial local comparison of the three funded-Job adapters."""
import argparse
import fcntl
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'ubuntu184'/'u4'))
import study
import contract as c
import runner

ORDER=('one','native','five')
GIB=1<<30


def arm(method):
    config=study.config('pair',dict(logical_cpus=9,proof=GIB,stop_free=2*GIB,min_available_outside_budget=2*GIB))
    cell,=[r for r in study.cells('pair') if r['method']==method and r['kind']=='job' and r['repeat']==0]
    c.check(cell['offered']==1 and cell['interval_s']==64,'different offer')
    return config,cell


def meter():
    workers=[resource.getrusage(i) for i in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)]
    return dict(ns=time.monotonic_ns(),cpu_us=round(sum(w.ru_utime+w.ru_stime for w in workers)*1e6),
                read_bytes=512*sum(w.ru_inblock for w in workers),write_bytes=512*sum(w.ru_oublock for w in workers))


def produce(base,method):
    cfg,cell=arm(method)
    adapter=study.adapter(cell)
    work=base/'work'
    public=base/'public'
    work.mkdir()
    public.mkdir()
    stamps={}
    def phase(name):
        stamps[name]=time.monotonic_ns()
    start=meter()
    adapter.run(work,public,cfg,cell,Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO']),phase)
    end=meter()
    c.check(list(stamps)==['idle','service','drain','readback'],'incomplete phase clock')
    if method=='native':
        (work/'original-outboxes.jsonl').rename(public/'original.jsonl')
    c.write(base/'cost.json',dict(method=method,phases=stamps,start=start,end=end))


def serial(root):
    c.check(len(os.sched_getaffinity(0))==9,'use registered development budget')
    root.mkdir(mode=0o700)
    lock=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    for method in ORDER:
        base=root/method
        base.mkdir()
        def safe():
            c.check(not (root/'STOP').exists(),'stop requested')
            c.check(runner.available()>2*GIB and runner.host.volume(root)>2*GIB,'host reserve')
        safe()
        print('start',method,flush=True)
        with (base/'private.log').open('xb') as log:
            cmd=[sys.executable,'-IB',str(HERE/'controls.py'),str(base),method]
            proc=subprocess.Popen(cmd,stdout=log,stderr=log,start_new_session=True)
            try:
                while proc.poll() is None:
                    safe()
                    time.sleep(.25)
                c.check(proc.returncode==0,'preserve failed '+method)
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid,signal.SIGTERM)
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid,signal.SIGKILL)
                        proc.wait()
        cfg,cell=arm(method)
        result=study.adapter(cell).replay(base/'public',cfg,cell)
        c.check(result['height']==5 and result['active']==25 and result['terminal_escrow']==0,'unsettled')
        print('replayed',method,c.pin(result),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('method',nargs='?',choices=ORDER)
    args=parser.parse_args()
    c.check(sys.flags.isolated and __debug__ and args.path.resolve()==args.path,'isolated pinned interpreter and absolute path')
    if args.method:
        produce(args.path,args.method)
    else:
        serial(args.path)
