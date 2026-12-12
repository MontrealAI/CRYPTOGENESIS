"""Read-only resource cross-check for research #184. No stage selection or dispatch."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
from time import monotonic_ns, sleep
from zipfile import ZipFile

S = Path(__file__).resolve().parents[2]/'scripts/scale_test'
sys.path.insert(0,str(S))
from host_snapshot import hierarchy, sample

ZIP='505acc19e7ac4d828bba9db80856ea5d6b23f5a867e1957b3646187466772211'
HOST='d31023b3d912c9c6d7387bd35639866a5063c5e797702fb0236524486bce7008'


def demand(t,reason):
    if not t:
        raise ValueError(reason)


def controller(path):
    demand(sha256(path.read_bytes()).hexdigest()==ZIP,'wrong admission archive')
    with ZipFile(path) as z:
        demand(z.namelist()==['host.json'],'host receipt only')
        raw=z.read('host.json')
    demand(sha256(raw).hexdigest()==HOST,'wrong host')
    p=json.loads(raw)
    h,st,limits,stage=p['host'],p['storage'],p['limits'],p['stage']
    demand(h['run']==49015875901 and h['attempt']==1 and not p['hold'] and
           stage['operators']==250 and stage['terminal']==819 and stage['duties']==1578,'run')
    proof=p['runtime']['public_proof_reservation_bytes']
    demand(st['working']+st['staging_replay']+st['os_floor']==h['free_bytes']
           and limits['minimum_workspace_free_bytes']==st['staging_replay']+st['os_floor']
           and proof+st['observed_100_scaled']-st['lower_bound']==st['working']
           and p['os_reserve_kib']+limits['peak_pss_kib']==h['available_kib'],'allocation mismatch')
    return dict(archive=ZIP,host=HOST,admission=p,stage_evidence=False,dispatch=False,
                runtime_nonproof_bytes=st['working']-proof,
                note='Shared proof reservation is part of working storage. Occupancy and replay are unmeasured.')


def snapshot(directory):
    places=sorted(os.sched_getaffinity(0))
    raw=Path('/proc/stat').read_text().splitlines()
    cpu={s[0]:list(map(int,s[1:9])) for s in (r.split() for r in raw)
         if s and s[0] in {f'cpu{c}' for c in places}}
    groups=hierarchy()
    levels=[]
    for group in groups:
        data={}
        for name in ('cpu.max','memory.max','memory.current','pids.max','pids.current'):
            if (group/name).is_file():
                data[name]=(group/name).read_text().strip()
        if (group/'cpu.stat').is_file():
            data.update({k:int(v) for k,v in (row.split() for row in (group/'cpu.stat').read_text().splitlines())
                         if k in ('nr_throttled','throttled_usec','usage_usec')})
        levels.append(dict(id=group.stat().st_ino,**data))
    disk=os.statvfs(directory)
    return dict(**sample(directory),affinity=places,ticks=cpu,levels=levels,ns=monotonic_ns(),
                fd_soft=resource.getrlimit(resource.RLIMIT_NOFILE)[0],free_inodes=disk.f_favail)


def headroom(a,b):
    demand(a['ns']<b['ns'] and a['affinity']==b['affinity'] and a['affinity'],'affinity/time changed')
    counts=[]
    delta={}
    problems=[]
    for n in a['affinity']:
        k=f'cpu{n}'
        x,y=a['ticks'].get(k,()),b['ticks'].get(k,())
        demand(len(x)==len(y)==8, 'incomplete selected CPU data')
        v=[j-i for i,j in zip(x,y)]
        demand(min(v)>=0 and sum(v)>0,'reversed or missing counters')
        delta[k]=v
    throttling=[]
    for i,(u,v) in enumerate(zip(a['levels'],b['levels'],strict=True)):
        demand(all(u.get(key)==v.get(key) for key in ('id','pids.max','cpu.max','memory.max')),
               'cgroup changed')
        if v.get('pids.max','max')!='max':
            counts.extend(max(0,int(g['pids.max'])-int(g['pids.current'])) for g in (u,v))
        if 'throttled_usec' in u and 'throttled_usec' in v:
            d=v['throttled_usec']-u['throttled_usec']
            demand(d>=0,'throttling counter reset')
            throttling.append([i,d])
    if not a['levels'] or not throttling or throttling[0][0]!=0:
        problems.append('No visible leaf throttling counter')
    if any(d for i,d in throttling):
        problems.append('Observed cgroup throttling during sample')
    if not all(x['cgroup_v2_visible'] for x in (a,b)):
        problems.append('Effective limits need host-side confirmation')
    total=sum(map(sum,delta.values()))
    return dict(dispatch=False,credit=0,observed_ns=b['ns']-a['ns'],warnings=problems,
        before=a,after=b,selected_cpu_ticks=delta,
        nonidle_fraction=1-sum(v[3] for v in delta.values())/total,
        spare_tasks=min(counts,default=None),throttled_usec_by_level=throttling,
        low_readings={k:min(a[k],b[k]) for k in ('free_inodes','workspace_bytes','pss_kib','cpu_millicores','fd_soft')})


# One row per disjoint class of physical bytes, split rows for replicas.
# Capture the actual overlap interval [first,last) on each physical device.
CLASSES={'private_stores','shared_proofs','proof_subsets','indexes','terminal','samples',
         'temp','staging','retained_archive','download','replay'}


def storage(devices,items):
    demand(set(i['kind'] for i in items)==CLASSES,'unaccounted storage class')
    seen=set()
    targets={}
    for name,row in devices.items():
        demand(set(row)=={'free','reserve'} and all(type(v) is int and v>=0 for v in row.values()),
               'invalid device reading')
        targets[name]=dict(events={},available=row['free']-row['reserve'])
    for part in items:
        key=part['allocation']
        demand(isinstance(key,str) and key and key not in seen,'duplicate allocation')
        seen.add(key)
        size,start,end=(part[k] for k in ('bytes','first','last'))
        demand(all(type(v) is int and v>=0 for v in (size,start,end)) and start<end,
               'invalid size or lifetime')
        demand(size>0 or part.get('zero_reason'),'zero bytes need explicit evidence')
        demand(part['device'] in targets,'unmeasured device')
        events=targets[part['device']]['events']
        for when,value in ((start,size),(end,-size)):
            events[when]=events.get(when,0)+value
    out={}
    for dev,d in targets.items():
        peak=now=0
        for t,size in sorted(d['events'].items()):
            now+=size
            peak=max(peak,now)
        out[dev]=dict(peak_bytes=peak,remaining=d['available']-peak)
    return dict(devices=out,shortfall=any(d['remaining']<0 for d in out.values()),dispatch=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    choice=cli.add_mutually_exclusive_group(required=True)
    choice.add_argument('--controller',type=Path)
    choice.add_argument('--sample',type=Path)
    choice.add_argument('--storage',type=Path)
    opt=cli.parse_args()
    if opt.controller:
        answer=controller(opt.controller)
    elif opt.storage:
        answer=storage(**json.loads(opt.storage.read_bytes()))
    else:
        first=snapshot(opt.sample)
        sleep(4)
        answer=headroom(first,snapshot(opt.sample))
    print(json.dumps(answer,indent=2,sort_keys=True))
