"""Docket 184. Exercise the unarmed TEST budget path through argument parsing only.

Synthetic scale inputs exercise capacity plumbing and refusals. No workflow,
worker, signing operation, physical allocation or dispatchable stage request is created.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from subprocess import run
import sys
from sysconfig import get_path
from tempfile import TemporaryDirectory
from time import time
from unittest.mock import patch
from zipfile import ZipFile

SOURCE='c30e888621191fe312f16ca5946ae9bcb33712b5'
TREE='de01958857908c6a2985278fdb22ebeba4eb12d0'
WHEEL='db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc'
INVENTORY='1e650daef6e9227c3a8984dd3fbf4a4502fc935879ac813a2b0097ff7cbfbd67'
SCRIPT='adc50d05b96d547fd150803199edbc88848dd43ce5bf1fc0d9c3a3f3b28496d2'
S=Path('scripts/scale_test').resolve()


def demand(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def verify(wheel):
    demand(sys.flags.isolated and sys.dont_write_bytecode and __debug__, 'use -IB')
    demand(digest(wheel.read_bytes())==WHEEL,'wrong wheel')
    rows=[]
    with ZipFile(wheel) as z:
        for name in sorted(z.namelist()):
            if '.dist-info/' in name:
                continue
            raw=z.read(name)
            demand(raw==Path(name).read_bytes()==(Path(get_path('purelib'))/name).read_bytes(),
                   'application differs')
            rows.append((name,digest(raw)))
    demand(digest(json.dumps(rows,separators=(',',':')).encode())==INVENTORY and len(rows)==922,
           'changed installed file set')
    demand(digest((S/'installed.sh').read_bytes())==SCRIPT, 'shell changed')
    demand(not (S/'exact-request.json').exists(), 'use only the unarmed template')
    return len(rows)


def synthetic(n,large):
    prev=250 if n==256 else n//2
    # Never substitute this synthetic data for a previous stage.
    prior=dict(exact.FIRST,n=prev,inventory_pin='a'*64,verified_pin='b'*64)
    req=dict(previous=prior,policy=exact.POLICY,target=n)
    projection=sc.project(prev,dict(shared_pool_bytes=600000000,peak_workspace_growth_bytes=12<<30,
        peak_pss_kib=8000000,cpu_seconds=9000),3000,800000000,650000000)
    projection['prior']=prior
    then=int(time())
    host=dict(run=2,attempt=1,sampled_at=then,stop_at=then+20000,effective_cores=8 if large else 4,
              available_kib=(40 if large else 24)<<20,free_bytes=(240 if large else 160)<<30,
              busy_fraction=0,free_inodes=500000000,fd_soft=65536,spare_tasks=50000)
    plan=exact.budget(req,projection,host,SOURCE,TREE)
    exact.validate(plan,n,SOURCE,TREE)
    return plan


def parse(tmp,p):
    """Read the pinned shell preflight and emit its actual command as NUL separated argv.

    Neither profile_memory.py nor the campaign is run. The pinned source and
    command boundaries are checked before any shell text is used.
    """
    n=p['stage']['operators']
    epochs=p['stage']['epochs']
    workspace=tmp/'fixture'
    scripts=workspace/'scripts/scale_test'
    scripts.mkdir(parents=True)
    for name in ('read_budget.py','host_ladder.py','exact_ladder.py','ladder_index.py',
                 'federation_capacity.py','successor_capacity.py','stage-plan.json','exact-policy.json'):
        shutil.copyfile(S/name,scripts/name)
    (scripts/'exact-request.json').write_text(json.dumps(p['request']))
    engine=tmp/'scale-env/bin'
    engine.mkdir(parents=True)
    (engine/'python').symlink_to(sys.executable)
    public=workspace/'scale-public'
    public.mkdir()
    raw=json.dumps(p,sort_keys=True).encode()
    (public/'host.json').write_bytes(raw)
    env=dict(os.environ,GITHUB_RUN_ID='2',GITHUB_SHA=SOURCE,GITHUB_WORKSPACE=str(workspace),
             RUNNER_TEMP=str(tmp),EXACT_N=str(n),PLAN_SHA256=digest(raw),SCALE_STOP_AT=str(p['host']['stop_at']))
    shell=(S/'installed.sh').read_text()
    prefix,command=shell.split('status=0\n',1)
    demand(command.startswith('"$engine" "$scripts/profile_memory.py" '),'unexpected shell command')
    args=command.split(' || status=$?',1)[0]
    demand('profile_memory.py' not in prefix and 'qualification.committee_rotation_campaign' in args
           and '|| status=$?' in command, 'ambiguous boundary')
    # The only executing Python fragment of the prefix is the original read_budget.py.
    capture=prefix+'printf "%s\\0" "$SCALE_PSS" "$SCALE_OS_KIB" "$SOV_TEST_DISK_FREE_FLOOR_BYTES" '+args+' > "$RUNNER_TEMP/parsed"\n'
    trial=[f'stage-{n}',str(n),str(epochs),'--coverage-first']
    done=run(['bash','-c',capture,'offline',*trial],env=env,capture_output=True)
    if done.returncode:
        raise ValueError(done.stderr.decode()[-500:])
    mem,keep,floor,engine1,profiler,trial_dir,engine2,module,*argv=(tmp/'parsed').read_text().split('\0')[:-1]
    demand(Path(trial_dir)/'native'==Path(argv[0]) and engine1==engine2 and profiler.endswith('/profile_memory.py')
           and module=='qualification.committee_rotation_campaign','wrong entry')
    demand([int(mem),int(keep),int(floor)]==[p['limits']['peak_pss_kib'],p['os_reserve_kib'],
            p['limits']['minimum_workspace_free_bytes']],'resource transfer failed')
    with (patch.dict(os.environ,env),patch.object(sys,'argv',['subset_evidence.py',*argv]),
          patch.object(campaign,'run',autospec=True) as sink):
        # The installed parser delegates to run(). Capture its arguments and stop there.
        subsets.launch()
        sink.assert_called_once()
        values=sink.call_args.kwargs
        demand(values['public_proof_reservation']==p['runtime']['public_proof_reservation_bytes']
            and values['operators']==values['paged_contacts']==n and values['duty_epochs']==epochs
            and all(values[q] for q in ('disjoint','coverage_first','share_runtime_code',
                'shared_public_proofs','bounded_follower_sync','incremental_payees'))
            and not any(values[q] for q in ('paid_seven','batch_pages','parked_fault','offline_export_fixture'))
            and (values['founding_size'],values['committee_size'],values['duty_committee_size'])==(4,5,5),
            'parsed options changed')
    return dict(peak_pss_kib=int(mem),os_reserve_kib=int(keep),disk_floor=int(floor),
                runtime_proof_bytes=values['public_proof_reservation'],cpu=p['limits']['max_average_cpu_cores'],
                staging=p['storage']['staging_replay'],working=p['storage']['working'])


def inspect(n):
    measurements=[]
    for large in (False,True):
        plan=synthetic(n,large)
        with TemporaryDirectory() as tmp:
            measurements.append(parse(Path(tmp),plan))
    small,big=measurements
    demand(big['runtime_proof_bytes']-small['runtime_proof_bytes']==big['working']-small['working']>0
           and small['runtime_proof_bytes']>320<<20 and big['peak_pss_kib']>small['peak_pss_kib']
           and big['cpu']>small['cpu'], 'inherited bound')
    refuses=[]
    for key,bad,reason in [('free_bytes',1,'additional_workspace_bytes'),
            ('available_kib',1,'additional_pss_kib'),('effective_cores',0.01,'additional_campaign_seconds'),
            ('free_inodes',1,'additional_inodes'),('fd_soft',1,'additional_descriptors'),
            ('spare_tasks',1,'additional_tasks'),('busy_fraction',1,'competing CPU load')]:
        host=dict(plan['host'],**{key:bad})
        adverse=exact.budget(plan['request'],plan['projection'],host,SOURCE,TREE)
        demand(reason in adverse['hold'], 'wrong cause')
        try:
            exact.validate(adverse,n,SOURCE,TREE)
        except ValueError:
            refuses.append(reason)
        else:
            raise ValueError('unexplained admission')
    g=plan['stage']
    return dict(geometry={k:g[k] for k in ('operators','first','last','terminal','epochs','duties','quorum_by_size')},
                synthetic_budget_reads=measurements,refused_shortfalls=refuses)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('wheel',type=Path)
    args=cli.parse_args()
    installed=verify(args.wheel)
    sys.path.insert(0,str(S))
    from qualification import committee_rotation_campaign as campaign
    import exact_ladder as exact
    import successor_capacity as sc
    import subset_evidence as subsets
    demand(campaign.source_identity()==(SOURCE,TREE),'expected clean unarmed checkout')
    out=dict(source=SOURCE,tree=TREE,wheel=WHEEL,inventory=INVENTORY,installed=installed,
        installed_sh=SCRIPT,kind='synthetic shell-to-installed-parser controls only',
        policy=digest((S/'exact-policy.json').read_bytes()),real_stage_credit=0,dispatch=False,
        controls=[inspect(n) for n in (256,512,1024,2048,4096)])
    print(json.dumps(out,sort_keys=True,indent=2))
