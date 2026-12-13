"""One operator, one private Ubuntu workspace. Separate comparison and collector diagnostics."""
import fcntl
import os
from pathlib import Path
import sys
import time
import tempfile
from zipfile import ZipFile
from shutil import copyfileobj

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import contract as c
import batch
import runner
import rotating
from contract import check,read,sha,encode,pin,NS
from host import volume

SHARED=HERE.parents[1]/'shared184'
CONTROL=HERE.parent/'u2/native.py'
CASES={'pair':25,'reads':64}
TOPOLOGY={'one':(1,1),'eth':(1,1),'five':(5,25),'native':(25,25),'loss':(5,25),'status':(64,64)}


def assets():
    return dict(original=c.sources(),control=sha(CONTROL),launch=sha(HERE/'measured'),
                shared={p.name:sha(p) for p in sorted(SHARED.glob('*.py'))})


def config(case,limits):
    cfg=c.config(64,limits)
    n=CASES[case]
    modes=('status',) if case=='reads' else ('one','eth','five','native','loss')
    specs={}
    for method in modes:
        nodes,workers=TOPOLOGY[method]
        specs[method]=dict(identities=n,stacks=nodes,signer_processes=workers,
            integrated=method in ('native','status'),operator_domains=1,sites=1,
            stack_map=[i%nodes for i in range(n)],signer_map=[i%workers for i in range(n)],implemented=True)
    cfg.update(admission='trailing-30s-stride-1s-v1',study=case,n=n,layouts=specs,comparison='paired diagnostic only',purpose='private C$0 TEST')
    if case=='pair':
        cfg['topology']=dict(adapter='full or split',committee=25,pool_count=1,operator_domains=1)
    return cfg


def cells(case):
    if case=='reads':
        for i,width in enumerate((1,8,8,1)):
            rows=c.offers('payment',0)
            yield dict(arm='sovereign',kind='payment',method='status',width=width,repeat=0,order=i,
                       interval_s=64,schedule=pin(rows),offered=len(rows),category='collector diagnostic')
        return
    for pair in (('one','eth'),('five','native')):
        for rep in range(4):
            for pos,kind in enumerate(c.WORK):
                rows=c.offers(kind,rep)
                for mode in pair[::-1 if (rep+pos)%2 else 1]:
                    yield dict(arm='ethereum' if mode=='eth' else 'sovereign',kind=kind,method=mode,
                               repeat=rep,interval_s=256 if rep else 64,schedule=pin(rows),offered=len(rows),
                               category='smoke' if rep==0 else 'control' if kind=='refund' else 'diagnostic')
    rows=[c.ladder.offer(f'flex-0-{k}',k,i,i*NS) for i,k in enumerate(c.WORK)]
    yield dict(arm='sovereign',kind='loss',method='loss',repeat=0,interval_s=8,
               schedule=pin(rows),offered=3,category='unscored funded outage')


def freeze(case,limits):
    return dict(config=config(case,limits),sources=assets(),cells=list(cells(case)),score_eligible=False)


def entry(frozen,index):
    cfg=frozen['config']
    check(encode(frozen)==encode(freeze(cfg['study'],cfg['limits'])) and
          type(index) is int and 0<=index<len(frozen['cells']),'unregistered schedule, code or arm')
    return frozen['cells'][index]


def adapter(cell):
    if cell['method']=='status':
        return rotating
    if cell['method']=='native':
        sys.path.insert(0,str(SHARED))
        import control
        check(control.UPSTREAM==CONTROL,'wrong integrated peer')
        return control
    check(cell['method'] in ('one','five','loss'),'unknown native adapter')
    sys.path.insert(0,str(SHARED))
    import split
    return split


def profile(case):
    cfg=config(case,dict(logical_cpus=1,proof=1))
    if case=='reads':
        heights=[len(list(rotating.schedule(cfg,cell))) for cell in cells(case)]
        check(heights==[184]*4,'changed physical schedule')
    else:
        from plan import native_actions
        heights=[sum(len(native_actions(r)) for r in c.offers(cell['kind'],cell['repeat']))
                 for cell in cells(case) if cell['kind']!='loss']
    return dict(n=CASES[case],heights=heights)


def compare(row,prior,plan,index):
    cfg=plan['config']
    cell=entry(plan,index)
    check(row['cell']==cell and row['plan']==pin(plan) and row['active']==cfg['n'] and
          row['terminal_escrow']==0 and row['end']>row['start'] and row['score_eligible'] is False,
          'wrong measured receipt')
    if prior:
        check(row['host']==prior[0]['host'] and row['start']>prior[-1]['end'] and
              row['chain'] not in {p['chain'] for p in prior},'host, timing or fresh-chain mismatch')
    if cfg['study']=='reads':
        check(row['qualification']=='observation' and row['collector']['width']==cell['width']
              and row['collector']['events']==row['height'] and row['metrics']['gate'] in ('PASS','HOLD'),
              'collector observation mismatch')
    else:
        check(row['qualification']=='verified' and row['metrics']['late']==row['metrics']['backlog_drain']==0
              and row['metrics']['finalized']==cell['offered'],'unverified comparison')
        if index%2:
            first=prior[-1]['cell']
            check(all(first[k]==cell[k] for k in ('kind','repeat','schedule','offered','interval_s'))
                  and first['method']!=cell['method'],'unpaired comparison')


def replay(run,receipt,plan,i,prior):
    cell=entry(plan,i)
    file=run/'proof.zip'
    saved=read(run/'verified.json')
    check(sha(file)==receipt['zip']==saved['archive'] and sha(run/'verified.json')==receipt['result']
          and saved['prior']==receipt['prior']==prior,'substituted receipt')
    allowed=runner.allowed_files(cell['arm'],cell)|{'index.json'}
    with tempfile.TemporaryDirectory(dir=run.parent) as d:
        dest=Path(d)
        with ZipFile(file) as z:
            check(len(z.namelist())==len(allowed) and set(z.namelist())==allowed,'archive membership')
            for name in sorted(allowed):
                with z.open(name) as src,(dest/name).open('xb') as out:
                    copyfileobj(src,out)
        intent=read(dest/'intent.json')
        check(intent['prior']==prior and pin(intent['noise'])==receipt['admission'],'archive predecessor or pressure')
        result=runner.replay(dest,receipt['evidence'])
        check(all(encode(saved[k])==encode(v) for k,v in result.items()),'cold readback mismatch')
    return saved


def window(samples,cpus,limits,index):
    """A complete trailing window with both endpoints and all intermediate samples."""
    check(len(samples)==31,'incomplete admission window')
    start,end=samples[0],samples[-1]
    duration=end['ns']-start['ns']
    check(duration>=30*NS,'short admission window')
    keys={f'cpu{i}' for i in cpus}
    check(keys and len(keys)==len(cpus) and all(set(x['cpu'])==keys for x in samples),
          'incomplete assigned CPU coverage')
    for a,b in zip(samples,samples[1:]):
        check(NS<=b['ns']-a['ns']<=2*NS and b['io']>=a['io']>=0,'monitor gap or I/O reset')
        check(all(len(a['cpu'][k])==len(b['cpu'][k])==8 and
                  all(y>=x>=0 for x,y in zip(a['cpu'][k],b['cpu'][k])) for k in keys),
              'CPU counter reset')
    minimum=min(x['ram'] for x in samples)
    check(minimum>=limits['memory']+limits['min_available_outside_budget'],'incumbent RAM reserve')
    return dict(index=index,finished_ns=end['ns'],duration_ns=duration,
                busy_pct=runner.host.busy(start['cpu'],end['cpu']),min_available=minimum,
                io_pct=(end['io']-start['io'])*100000/duration)


def quiet(root,cpus,cfg,index,folder):
    from collections import deque
    limits,policy=cfg['limits'],cfg['policy']
    samples=deque(maxlen=31)
    while True:
        check(not (root/'STOP').exists(),'operator stop')
        check(volume(root)>=limits['min_free'],'insufficient workspace plus reserve')
        ram=runner.available()
        check(ram>=limits['memory']+limits['min_available_outside_budget'],'incumbent RAM reserve')
        tick=dict(ns=time.monotonic_ns(),cpu=runner.host.cpu_sample(cpus),io=runner.host.pressure(),ram=ram)
        samples.append(tick)
        if len(samples)==31:
            noise=window(list(samples),cpus,limits,index)
            runner.append(folder/'pressure.jsonl',noise)
            if (noise['busy_pct']<=policy['max_background_busy_pct'] and
                    noise['io_pct']<=policy['max_io_pressure_pct']):
                return dict(noise,samples=list(samples))
        time.sleep(1)


def verify_sample(noise,cpus,cfg,index):
    row=window(noise['samples'],cpus,cfg['limits'],index)
    check(encode(noise)==encode(dict(row,samples=noise['samples'])),'admission transcript mismatch')
    check(row['busy_pct']<=cfg['policy']['max_background_busy_pct'] and
          row['io_pct']<=cfg['policy']['max_io_pressure_pct'],'admission threshold exceeded')


def reserve(root,run,plan,index,prior,machine):
    """The supervisor already holds the workspace lock and is in the final cgroup."""
    cfg=plan['config']
    case=cfg['study']
    folder=root/('measured-'+case)
    claim=folder/f'claim-{index:03d}.json'
    predecessor=folder/(f'receipt-{index-1:03d}.json' if index else 'plan.json')
    check(run==root/f'measured-{case}-{index:03d}' and folder.resolve()==folder,'unexpected dispatch')
    while True:
        noise=quiet(root,machine['cpus'],cfg,index,folder)
        verify_sample(noise,machine['cpus'],cfg,index)
        cell=entry(plan,index)
        stored=read(folder/'plan.json')
        check(stored['cpus']==machine['cpus'] and stored['device']==batch.device(root)
              and encode(stored['plan'])==encode(plan) and sha(predecessor)==prior,'predecessor or host drift')
        check(not claim.exists() and not claim.is_symlink() and not run.exists() and not run.is_symlink()
              and not (folder/f'receipt-{index:03d}.json').exists(),'occupied attempt')
        limits=cfg['limits']
        check(volume(root)>=limits['min_free'] and
              runner.available()>=limits['memory']+limits['min_available_outside_budget'],'capacity drift')
        check(not (root/'STOP').exists(),'operator stop')
        age=time.monotonic_ns()-noise['finished_ns']
        check(age>=0,'clock regression')
        if age>30*NS:
            continue
        binding=dict(plan=pin(plan),index=index,prior=prior,cell=cell,admission=pin(noise))
        batch.persist(claim,binding)
        run.mkdir(mode=0o700)
        batch.persist(run/'admitted.json',noise)
        return noise


def summary(records,case,prior):
    views=[]
    for r in records:
        cell=r['cell']
        nodes,workers=TOPOLOGY[cell['method']]
        views.append(dict(method=cell['method'],work=cell['kind'],repeat=cell['repeat'],
            node_stacks=nodes,signer_processes=workers,duty_performers=r['active'],
            independent_operators=1,sites=1,terminal=r['height'],escrow=r['terminal_escrow'],
            metrics=r['metrics'],duty_evidence=r['duties'],evidence=r['evidence'],
            collector=r.get('collector'),recovery=r['restore_and_keyless_replay'],outage=r.get('outage'),
            peak_including_recovery=r['peak_including_recovery'],phases=r['phases']))
    pairs=[]
    if case=='reads':
        for sequential,parallel in ((0,1),(3,2)):
            if len(records)<=max(sequential,parallel):
                continue
            a,b=records[sequential],records[parallel]
            def clock(x):
                return x['collector']['latency']['scheduled_to_submit']['p99_ns']
            pairs.append(dict(sequential=sequential,parallel=parallel,
                 full_pair=all(x['metrics']['gate']=='PASS' for x in (a,b)),
                 submit_p99_change_ns=clock(b)-clock(a),
                 in_window_change=b['metrics']['timely_in_window']-a['metrics']['timely_in_window'],
                 drain_change_ns=b['phases']['drain']['ns']-a['phases']['drain']['ns']))
    return dict(observations=views,collector_pairs=pairs,terminal_receipt=prior,score=False,scale_authorized=False,
                complete=len(records)==len(list(cells(case))),case=case)


def controller(root,case,terminal=None):
    check(case in CASES and root.resolve()==root and root.is_absolute(),'registered workspace and study')
    wheel,bins=batch.inputs(root)
    runner.assets(wheel,None if terminal else bins)
    folder=root/('measured-'+case)
    if not terminal:
        batch.device(root)
        batch.predecessors(root)
        folder.mkdir(mode=0o700,exist_ok=True)
    check(folder.resolve()==folder and folder.stat().st_mode&0o077==0,'private study directory')
    planpath=folder/'plan.json'
    if not planpath.exists():
        check(not terminal and not any(folder.iterdir()),'lost study plan')
        ram,free,cpus=runner.available(),volume(root),batch.cores()
        limits=batch.size(profile(case),ram,free,len(cpus),[])
        batch.persist(planpath,dict(plan=freeze(case,limits),ram=ram,free=free,cpus=cpus,
                                    device=batch.device(root),u2=batch.U2))
    stored=read(planpath)
    plan=stored['plan']
    limits=plan['config']['limits']
    cpus=stored['cpus']
    check(stored['u2']==batch.U2 and limits==batch.size(profile(case),stored['ram'],stored['free'],len(cpus),[])
          and plan==freeze(case,limits),'plan or budget drift')
    if not terminal:
        check(stored['device']==batch.device(root) and cpus==batch.cores(),'host change')
    prior=sha(planpath)
    records=[]
    for i,cell in enumerate(plan['cells']):
        run=root/f'measured-{case}-{i:03d}'
        receipt=folder/f'receipt-{i:03d}.json'
        claim=folder/f'claim-{i:03d}.json'
        binding=dict(plan=pin(plan),index=i,prior=prior,cell=cell)
        check(run.resolve()==run and not run.is_symlink(),'redirected attempt')
        if not receipt.exists():
            check(not terminal and not claim.exists() and not run.exists(),'unresolved dispatch, preserve original')
            batch.dispatch(root,run,plan,i,prior,cpus)
            row=read(run/'verified.json')
            compare(row,records,plan,i)
            check(row['host']['cpus']==cpus,'CPU drift')
            batch.persist(receipt,dict(result=sha(run/'verified.json'),prior=prior,zip=sha(run/'proof.zip'),
                                       evidence=row['evidence'],claim=sha(claim),admission=pin(read(run/'admitted.json'))))
        binding['admission']=read(receipt)['admission']
        check(read(claim)==binding and sha(claim)==read(receipt)['claim'],'dispatch mismatch')
        replay_begin=time.monotonic_ns()
        row=replay(run,read(receipt),plan,i,prior)
        if not terminal:
            runner.append(folder/'readback.jsonl',dict(index=i,receipt=sha(receipt),
                          elapsed_ns=time.monotonic_ns()-replay_begin))
        compare(row,records,plan,i)
        check(row['host']['cpus']==cpus,'CPU drift')
        records.append(row)
        prior=sha(receipt)
        print('Verified observation',case,i,cell['method'],prior,flush=True)
        if terminal==prior:
            return summary(records,case,prior)
    check(not terminal,'unrecognized terminal pin')
    result=summary(records,case,prior)
    batch.checkpoint(folder,'observations.json',result)
    return result


if __name__=='__main__':
    os.umask(0o077)
    check(sys.flags.isolated and __debug__ and os.getuid()!=0,'isolated owner only')
    root=Path(os.environ['APPROVED_SSD_WORKSPACE'])
    check(len(sys.argv) in (3,4) and sys.argv[1]==('verify' if len(sys.argv)==4 else 'service'),'invalid operation')
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[2:]==['all']:
            for name in ('pair','reads'):
                print(encode(controller(root,name)).decode(),flush=True)
        else:
            print(encode(controller(root,*sys.argv[2:])).decode())
    finally:
        os.close(fd)
