"""Disposable Linux lab instrumentation. Only aggregate metrics leave the lab."""
import argparse, json, sys, time, subprocess, os, signal, shutil
from pathlib import Path
import psutil

def counters():
    wanted={'oom_kill','pgmajfault'}
    return {k:int(v) for k,v in (x.split() for x in Path('/proc/vmstat').read_text().splitlines()) if k in wanted}

def sample(proc):
    rss=pss=cpu=peak=count=threads=0
    try:
        root=psutil.Process(proc.pid)
        children=[root]+root.children(recursive=True)
    except psutil.Error:
        return {}
    for p in children:
        try:
            info=p.memory_info()
            rss+=info.rss
            peak=max(peak,info.rss)
            threads+=p.num_threads()
            t=p.cpu_times()
            cpu+=t.user+t.system
            pss+=getattr(p.memory_full_info(),'pss',0)
            count+=1
        except (psutil.Error,OSError):
            continue
    return dict(processes=count,threads=threads,rss=rss,pss=pss or None,max_rss=peak,cpu_seconds=round(cpu,2))

def terminate(proc):
    if proc.poll() is not None:return
    try:os.killpg(proc.pid,signal.SIGTERM)
    except ProcessLookupError:return
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL)
        proc.wait()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('directory',type=Path)
    ap.add_argument('--overlap',action='store_true')
    ap.add_argument('--terminate-wallet',action='store_true')
    ap.add_argument('--direct',action='store_true')
    a=ap.parse_args()
    out=a.directory
    out.mkdir()
    started=time.monotonic()
    start=counters()
    active={}
    events=[]
    before=psutil.virtual_memory()
    floor=max(1800*1048576,int(before.total*.20))
    def launch(name,args):
        with (out/(name+'.log')).open('wb') as log:
            active[name]=subprocess.Popen([sys.executable,'-B','-u','field_test.py',str(out/name),*args],
                start_new_session=True,stdout=log,stderr=subprocess.STDOUT,
                env={**os.environ,'JOIN_DIAGNOSTIC':'overlap' if a.overlap else 'single'})
    def event(kind):
        events.append([round(time.monotonic()-started,2),kind])
        print(events[-1],flush=True)
    launch('one',['--webkit'] if a.overlap else (['--direct'] if a.direct else [])+(['--terminate-wallet'] if a.terminate_wallet else []))
    event('start')
    try:
        with (out/'metrics.jsonl').open('w') as logs:
            while any(p.poll() is None for p in active.values()):
                begin=time.monotonic()
                now=counters()
                available=psutil.virtual_memory().available
                data={k:sample(p) for k,p in active.items() if p.poll() is None}
                print(json.dumps(dict(elapsed=round(begin-started,3),available=available,shm_free=shutil.disk_usage('/dev/shm').free,
                    **{k:now[k]-v for k,v in start.items()},jobs=data)),file=logs,flush=True)
                if available<floor or now.get('oom_kill',0)>start.get('oom_kill',0):
                    event('stop at memory reserve' if available<floor else 'stop after kernel OOM event')
                    break
                if begin-started>300:
                    event('diagnostic timeout')
                    break
                if a.overlap and 'two' not in active and (out/'one/get.png').exists():
                    launch('two',['--direct'])
                    event('overlap')
                time.sleep(max(.05,.5-time.monotonic()+begin))
    finally:
        for p in reversed(list(active.values())):terminate(p)
        stats=[json.loads(line) for line in (out/'metrics.jsonl').read_text().splitlines()]
        for k in active:
            raw=(out/(k+'.log')).read_text(errors='replace')
            if 'Target crashed' in raw:event(k+' target crash')
        report=dict(app=json.loads(Path('app.json').read_bytes())['root'],events=events,
            total=before.total,reserve=floor,initial=before.available,minimum=min(r['available'] for r in stats),
            samples=len(stats),max_sample_gap=round(max([b['elapsed']-a['elapsed'] for a,b in zip(stats,stats[1:])] or [0]),3),
            shm_min=min(r['shm_free'] for r in stats),kernel_oom_delta=counters().get('oom_kill',0)-start.get('oom_kill',0),
            peak_total_pss=max(sum(x.get('pss') or 0 for x in r['jobs'].values()) for r in stats),
            peak_process_count=max(sum(x.get('processes',0) for x in r['jobs'].values()) for r in stats),
            codes={k:p.returncode for k,p in active.items()})
        print(report,flush=True)
        (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
        if events[-1][1].startswith('stop') or any(report['codes'].values()):sys.exit(1)

if __name__=='__main__':
    if '--overlap' in sys.argv:
        from lab_lock import lab_slot
        with lab_slot():
            main()
    else:
        main()
