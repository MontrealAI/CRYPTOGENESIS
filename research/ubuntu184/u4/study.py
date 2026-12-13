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
import admission
import outcomes
from contract import check,read,sha,encode,pin,NS
from host import volume

SHARED=HERE.parents[1]/'shared184'
CONTROL=HERE.parent/'u2/native.py'
CASES={'pair':25,'reads':64,'quorum':25}
TOPOLOGY={'one':(1,1),'eth':(1,1),'five':(5,25),'native':(25,25),'loss':(5,25),'fault':(5,25),'status':(64,64)}


def assets():
    return dict(original=c.sources(),control=sha(CONTROL),launch=sha(HERE/'measured'),
                shared={p.name:sha(p) for p in sorted(SHARED.glob('*.py'))})


def config(case,limits):
    cfg=c.config(64,limits)
    n=CASES[case]
    modes=('status',) if case=='reads' else ('one','eth','five','native','loss','fault')
    if case=='quorum':
        modes=('fault',)
    specs={}
    for method in modes:
        nodes,workers=TOPOLOGY[method]
        specs[method]=dict(identities=n,stacks=nodes,signer_processes=workers,
            integrated=method in ('native','status'),operator_domains=1,sites=1,
            stack_map=[i%nodes for i in range(n)],signer_map=[i%workers for i in range(n)],implemented=True)
    cfg.update(study=case,n=n,layouts=specs,comparison='paired diagnostic only',purpose='private C$0 TEST')
    if case in ('pair','quorum'):
        cfg['topology']=dict(adapter='full or split',committee=25,pool_count=1,operator_domains=1)
    return cfg


def cells(case):
    check(case in CASES,'unregistered study')
    if case=='quorum':
        # Same registered adverse arm, no replay of the physical pair series.
        fault,=(arm for arm in cells('pair') if arm['method']=='fault')
        yield fault
        return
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
        if pair[0]=='one':
            rows=[c.ladder.offer(f'flex-0-{k}',k,i,i*NS) for i,k in enumerate(c.WORK)]
            for method in ('loss','fault'):
                yield dict(arm='sovereign',kind=method,method=method,repeat=0,interval_s=8,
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
    check(cell['method'] in ('one','five','loss','fault'),'unknown native adapter')
    sys.path.insert(0,str(SHARED))
    import split
    return split


def profile(case):
    cfg=config(case,dict(logical_cpus=1,proof=1))
    if case=='reads':
        heights=[len(list(rotating.schedule(cfg,cell))) for cell in cells(case)]
        check(heights==[184]*4,'changed physical schedule')
    elif case=='quorum':
        heights=[8]
    else:
        from plan import native_actions
        heights=[sum(len(native_actions(r)) for r in c.offers(cell['kind'],cell['repeat']))
                 for cell in cells(case) if cell['kind'] not in ('loss','fault')]
    return dict(n=CASES[case],heights=heights)


def capacity(case,ram,free,cpus):
    # Public h8 halt control, Measured184-Drills-TEST.zip (01a777fd...01d4e).
    # Charge the five uncompressed files plus 20% for envelope metadata.
    # A lower bound only. batch.size still makes all safe scratch available.
    previous=[]
    if case=='quorum':
        previous=[dict(n=25,max_height=8,archive_bytes=(17176032*6+4)//5,
                       peak=339537920,growth=46186496+1314816)]
    return batch.size(profile(case),ram,free,cpus,previous)


def compare(row,prior,plan,index):
    cfg=plan['config']
    cell=entry(plan,index)
    check(row['cell']==cell and row['plan']==pin(plan) and row['active']==cfg['n'] and
          row['terminal_escrow']==0 and row['end']>row['start'] and row['score_eligible'] is False,
          'wrong measured receipt')
    if prior:
        check(row['host']==prior[0]['host'] and row['start']>prior[-1]['end'] and
              row['chain'] not in {p['chain'] for p in prior},'host, timing or fresh-chain mismatch')
    if cfg['study']=='quorum':
        check(row['height']==8 and row['outage'] and row['settlements']=={'settled':1,'refunded':1},
              'incomplete quorum-loss recovery')
    if cfg['study']=='reads':
        check(row['qualification']=='observation' and row['collector']['width']==cell['width']
              and row['collector']['events']==row['height'] and row['metrics']['gate'] in ('PASS','HOLD'),
              'collector observation mismatch')
    else:
        check(row['qualification']=='verified' and row['metrics']['late']==row['metrics']['backlog_drain']==0
              and row['metrics']['finalized']==cell['offered'],'unverified comparison')
        if index%2 and cell['method'] not in ('loss','fault'):
            first=prior[-1]['cell']
            check(all(first[k]==cell[k] for k in ('kind','repeat','schedule','offered','interval_s'))
                  and first['method']!=cell['method'],'unpaired comparison')


def replay(run,receipt,plan,i,prior):
    cell=entry(plan,i)
    file=run/'proof.zip'
    saved=read(run/'verified.json')
    check(file.stat().st_size==saved['archive_bytes'] and sha(file)==receipt['zip']==saved['archive'] and sha(run/'verified.json')==receipt['result']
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
        check(intent['prior']==prior and pin(intent['plan'])==pin(plan) and intent['index']==i,
              'archive predecessor or study mismatch')
        result=runner.replay(dest,receipt['evidence'])
        check(all(encode(saved[k])==encode(v) for k,v in result.items()),'cold readback mismatch')
    return saved


def quiet(root,cpus,limits,index,folder):
    while True:
        check(not (root/'STOP').exists(),'operator stop')
        check(volume(root)>=limits['min_free'],'insufficient workspace plus reserve')
        noise=runner.screen(cpus,limits)
        noise.update(finished_ns=time.monotonic_ns(),index=index)
        runner.append(folder/'pressure.jsonl',noise)
        if noise['busy_pct']<=5 and noise['io_pct']<=2:
            return noise


def summary(records,case,prior):
    views=[]
    for r in records:
        cell=r['cell']
        nodes,workers=TOPOLOGY[cell['method']]
        views.append(dict(method=cell['method'],work=cell['kind'],repeat=cell['repeat'],
            node_stacks=nodes,signer_processes=workers,duty_performers=r['active'],
            independent_operators=1,sites=1,terminal=r['height'],escrow=r['terminal_escrow'],
            metrics=r['metrics'],duty_evidence=r['duties'],evidence=r['evidence'],archive=r['archive'],
            archive_bytes=r['archive_bytes'],outcomes=r['outcomes'],recovery_phases=r['recovery_phases'],
            admission=r['admission'],host=r['host'],tip=r['tip'],settlements=r.get('settlements'),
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
                comparisons=outcomes.comparison(records) if case=='pair' else [],
                collector_choice=outcomes.decision(records) if case=='reads' else None,
                complete=len(records)==len(list(cells(case))),case=case)


def avoid_duplicate(root,case):
    # Called under the common workspace lock. Never mix receipt chains.
    if case=='quorum':
        other=root/'measured-pair'
        if other.exists() or other.is_symlink():
            check(other.resolve()==other and other.is_dir(),'redirected pair')
            prior=read(other/'plan.json')['plan']['cells']
            check(not any(x['method']=='fault' for x in prior),'pair already schedules quorum loss')
    if case=='pair':
        other=root/'measured-quorum'
        check(not other.exists() and not other.is_symlink(),'supplement already reserved quorum loss')


def controller(root,case,terminal=None):
    check(case in CASES and root.resolve()==root and root.is_absolute(),'registered workspace and study')
    wheel,bins=batch.inputs(root)
    runner.assets(wheel,None if terminal else bins)
    folder=root/('measured-'+case)
    if not terminal:
        avoid_duplicate(root,case)
        batch.device(root)
        batch.predecessors(root)
        folder.mkdir(mode=0o700,exist_ok=True)
    check(folder.resolve()==folder and folder.stat().st_mode&0o077==0,'private study directory')
    planpath=folder/'plan.json'
    if not planpath.exists():
        check(not terminal and not any(folder.iterdir()),'lost study plan')
        ram,free,cpus=runner.available(),volume(root),batch.cores()
        limits=capacity(case,ram,free,len(cpus))
        batch.persist(planpath,dict(plan=freeze(case,limits),ram=ram,free=free,cpus=cpus,
                                    device=batch.device(root),u2=batch.U2))
    stored=read(planpath)
    plan=stored['plan']
    limits=plan['config']['limits']
    cpus=stored['cpus']
    check(stored['u2']==batch.U2 and limits==capacity(case,stored['ram'],stored['free'],len(cpus))
          and plan==freeze(case,limits),'plan or budget drift')
    if not terminal:
        check(stored['device']==batch.device(root) and cpus==batch.cores(),'host change')
    prior=sha(planpath)
    records=[]
    for i,cell in enumerate(plan['cells']):
        run=root/f'measured-{case}-{i:03d}'
        receipt=folder/f'receipt-{i:03d}.json'
        claim=folder/f'claim-{i:03d}.json'
        check(run.resolve()==run and not run.is_symlink(),'redirected attempt')
        if not receipt.exists():
            check(not terminal,'missing receipt')
            admission.attempt(root,plan,i,prior,cpus)
            row=read(run/'verified.json')
            compare(row,records,plan,i)
            check(row['host']['cpus']==cpus,'CPU drift')
            batch.persist(receipt,dict(result=sha(run/'verified.json'),prior=prior,zip=sha(run/'proof.zip'),
                                       evidence=row['evidence'],claim=sha(claim)))
        admission.validate(read(claim),plan,i,prior)
        check(sha(claim)==read(receipt)['claim'],'dispatch mismatch')
        row=replay(run,read(receipt),plan,i,prior)
        check(row['admission']['claim']==pin(read(claim)),'wrong worker')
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
