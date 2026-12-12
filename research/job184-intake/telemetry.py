"""Read-only CPU 7/8 telemetry for the registered #184 placement trial. No launcher."""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic_ns, sleep, time_ns

PRIOR=Path(__file__).resolve().parents[1]/'job184-followup'
sys.path.insert(0,str(PRIOR))
import observer
CPUS=(7,8)


def cpulist(s):
    ids=[]
    for part in s.strip().split(','):
        first,_,last=part.partition('-')
        ids.extend(range(int(first),int(last or first)+1))
    return sorted(set(ids))


def topology():
    data={}
    for line in Path('/proc/cpuinfo').read_text().split('\n\n'):
        fields={k.strip():v.strip() for k,v in (s.split(':',1) for s in line.splitlines() if ':' in s)}
        if fields.get('processor','').isdigit():
            data[int(fields['processor'])]=fields
    result={}
    for c in CPUS:
        info=data.get(c,{})
        t=Path('/sys/devices/system/cpu')/f'cpu{c}'/'topology'
        state=dict(advertised={k:info.get(k) for k in ('model name','physical id','core id','siblings','cpu cores')})
        for name in ('physical_package_id','core_id','thread_siblings_list'):
            try:
                v=(t/name).read_text()
                state[name]=cpulist(v) if name.endswith('_list') else int(v)
            except (OSError,ValueError):
                state[name]=None
        result[str(c)]=state
    return result


def pressure(path):
    try:
        for row in path.read_text().splitlines():
            if row.startswith('some '):
                return int(dict(x.split('=',1) for x in row.split()[1:])['total'])
    except (OSError,KeyError,ValueError):
        pass
    return None


def sample():
    cpu={}
    for row in Path('/proc/stat').read_text().splitlines():
        k,*v=row.split()
        if k in ('cpu7','cpu8'):
            cpu[k]=[int(n) for n in v[:8]]
    try:
        groups=observer.hierarchy()
        levels=observer.capture(groups)['levels']
        psi=pressure(groups[0]/'cpu.pressure')
    except (ValueError,OSError):
        levels=[]
        psi=None
    try:
        scheduled=list(map(int,Path('/proc/thread-self/schedstat').read_text().split()))
    except (OSError,ValueError):
        scheduled=None
    usage=[resource.getrusage(who) for who in (resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN)]
    return dict(at_ns=monotonic_ns(),affinity=sorted(os.sched_getaffinity(0)),
        cpu=cpu,levels=levels,group_psi_some_us=psi,host_psi_some_us=pressure(Path('/proc/pressure/cpu')),
        cpu_self_children_us=round(sum(x.ru_utime+x.ru_stime for x in usage)*1e6),
        controller_schedstat=scheduled,loadavg=Path('/proc/loadavg').read_text().split()[:3])


def interval(start,end,top,end_top):
    reasons=[]
    if start['affinity']!=list(CPUS) or end['affinity']!=list(CPUS):
        reasons.append('wrong affinity')
    if top!=end_top:
        reasons.append('topology changed')
    places=[]
    for core,t in top.items():
        x=(t['physical_package_id'],t['core_id'])
        if any(k is None or k<0 for k in x) or int(core) not in (t['thread_siblings_list'] or []):
            reasons.append('incomplete physical and sibling topology for CPU '+core)
        else:
            places.append(x)
            if set(t['thread_siblings_list']).intersection(CPUS)-{int(core)}:
                reasons.append('matched CPUs share a hardware thread group')
    if len(places)==2 and places[0]==places[1]:
        reasons.append('same advertised physical core')
    try:
        throttles=observer.diff(start,end)
        if any(q['nr_throttled'] or q['throttled_usec'] for q in throttles):
            reasons.append('observed throttling')
    except (ValueError,KeyError):
        reasons.append('missing or changed quota counters')
        throttles=None
    psi={}
    for key in ('group_psi_some_us','host_psi_some_us'):
        a,b=start[key],end[key]
        if a is None or b is None or b<a:
            reasons.append('missing or reset '+key)
            psi[key]=None
        else:
            psi[key]=b-a
    ticks={}
    hz=os.sysconf('SC_CLK_TCK')
    for key in ('cpu7','cpu8'):
        a,b=start['cpu'].get(key,[]),end['cpu'].get(key,[])
        vals=[j-i for i,j in zip(a,b)]
        if len(vals)!=8 or min(vals)<0 or sum(vals)<=0:
            reasons.append('incomplete host accounting '+key)
            continue
        busy=sum(vals[:3])+sum(vals[5:7])
        ticks[key]=dict(busy_ticks=busy,steal_ticks=vals[7],total=sum(vals),busy_fraction=busy/sum(vals))
    if any(not x['controller_schedstat'] or len(x['controller_schedstat'])!=3 for x in (start,end)):
        reasons.append('missing scheduler counters')
    if end['at_ns']<=start['at_ns']:
        reasons.append('missing interval')
    own=end['cpu_self_children_us']-start['cpu_self_children_us']
    residual=None
    if len(ticks)==2 and start['affinity']==end['affinity']==list(CPUS):
        residual=sum(x['busy_ticks'] for x in ticks.values())/hz-own/1e6
    return dict(telemetry_issues=reasons,selected_cpu=ticks,clock_ticks_per_second=hz,
        pressure_delta=psi,levels_delta=throttles,process_cpu_us=own,
        selected_busy_minus_self_and_finished_children_s=residual,
        note='Residual is approximate. Includes interrupts and other tasks. Never subtract from a Job clock.',
        duration_ns=end['at_ns']-start['at_ns'],dispatch=False,scored=False)


def observe_idle(seconds=4):
    top=topology()
    begin=time_ns()
    first=sample()
    sleep(seconds)
    final=sample()
    after=topology()
    return dict(plan_sha256=observer.PLAN,start_utc_ns=begin,topology=top,end_topology=after,
        start=first,end=final,measurement=interval(first,final,top,after),
        reservation=None,authority=None,qualification='HOLD',scheduled_arms_started=0)


@contextmanager
def watch(clocks,ordinal,argv,placement_path,host_path):
    """Replace the previous observe context in a separately authorized private driver.

    Use one process per arm. No coverage or authority can be inferred from this adapter.
    The host sample wraps service, receipts, setup and cold readback. Stage events and
    wave-local throttling stay in the original timing log and placement file.
    """
    observer.check(sha256((PRIOR/'observer.py').read_bytes()).hexdigest()==
        '4b1128fc8304172e3504dcf824ca1f2ef7dbdcede226884e425392085fed1b4b','adapter changed')
    spec=observer.selection(ordinal)
    with Path(host_path).open('x') as log:
        pre=observe_idle()
        def record(value):
            log.write(json.dumps(value,sort_keys=True)+'\n')
            log.flush()
            os.fsync(log.fileno())
        record(dict(event='before',spec=spec,presample=pre))
        observer.check(not pre['measurement']['telemetry_issues'],'incomplete placement host')
        first=sample()
        complete=False
        try:
            with observer.observe(clocks,ordinal,argv,placement_path):
                yield
            complete=True
        finally:
            final=sample()
            now=topology()
            measured=interval(first,final,pre['topology'],now)
            record(dict(event='after',spec=spec,begin=first,end=final,end_topology=now,measurement=measured,
                        completed=complete,scored=False))
        observer.check(not measured['telemetry_issues'],'retain contaminated arm without scoring')


if __name__=='__main__':
    print(json.dumps(observe_idle(),indent=2,sort_keys=True))
