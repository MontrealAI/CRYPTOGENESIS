"""A measured arm has one durable no-retry boundary before worker launch."""
import os
from pathlib import Path
import tempfile
import time

import contract as c
from host import volume
from contract import check,read,NS,pin


def locations(root,case,i):
    folder=root/('measured-'+case)
    return folder,root/f'measured-{case}-{i:03d}',folder/f'claim-{i:03d}.json'


def disposition(run,claim):
    if (run/'keyless'/'worker.json').exists():
        return 'worker entered'
    if any(p.exists() or p.is_symlink() for p in (run,claim,claim.with_suffix('.pending'))):
        return 'ambiguous, no retry'
    return 'pre-worker only'


def attempt(root,plan,i,prior,cpus):
    import batch
    folder,run,claim=locations(root,plan['config']['study'],i)
    check(disposition(run,claim)=='pre-worker only','unresolved dispatch, preserve original')
    # The advisory lock on root is held by the controller and inherited by the
    # admission child. Never reuse a preparation log, even after a crash.
    stage=Path(tempfile.mkdtemp(prefix=f'preflight-{i:03d}-',dir=folder))
    try:
        batch.dispatch(root,stage,plan,i,prior,cpus)
    finally:
        batch.persist(stage/'disposition.json',dict(index=i,state=disposition(run,claim)))


def binding(plan,i,prior):
    return dict(plan=pin(plan),index=i,prior=prior,cell=plan['cells'][i])


def commit(root,stage,plan,i,prior,machine,*,clock=time.monotonic_ns):
    import study,batch,runner
    folder,run,claim=locations(root,plan['config']['study'],i)
    check(stage.parent==folder and stage.resolve()==stage and stage.is_dir(),'wrong preflight workspace')
    limits=plan['config']['limits']
    key=binding(plan,i,prior)
    while True:
        check(disposition(run,claim)=='pre-worker only','unresolved dispatch')
        noise=study.quiet(root,machine['cpus'],limits,i,stage)
        check(noise['index']==i and noise['busy_pct']<=5 and noise['io_pct']<=2,'inadmissible sample')
        check(volume(root)>=limits['min_free'],'disk drift before claim')
        check(min(runner.available(),noise['min_available'])>=limits['memory']+
              limits['min_available_outside_budget'],'RAM drift before claim')
        check(not (root/'STOP').exists(),'operator stop')
        now=clock()
        age=now-noise['finished_ns']
        check(age>=0,'clock drift')
        if age<=30*NS:
            break
        runner.append(stage/'expired.jsonl',dict(sample=pin(noise),age_ns=age))
    record=dict(**key,noise=noise,host=machine,admitted_ns=now,age_ns=age)
    # No worker can be started by this build without first durably writing
    # this claim. Any ambiguity at or after this point stops automatic resume.
    batch.persist(claim,record)
    run.mkdir(mode=0o700)
    check(not (root/'STOP').exists(),'operator stop after claim')
    return run,record


def validate(record,plan,i,prior):
    value=binding(plan,i,prior)
    check({k:record[k] for k in value}==value and record['noise']['index']==i,'misbound admission')
    age=record['age_ns']
    check(type(age) is int and 0<=age==record['admitted_ns']-record['noise']['finished_ns']<=30*NS,
          'invalid final sample age')


def entered(root,run,intent):
    import batch
    plan,i=intent['plan'],intent['index']
    _,target,claim=locations(root,plan['config']['study'],i)
    record=read(claim)
    validate(record,plan,i,intent['prior'])
    check(run==target and record==intent['admission'] and record['noise']==intent['noise']
          and record['host']==intent['host'],'worker claim mismatch')
    check(not (root/'STOP').exists(),'operator stop before worker')
    batch.persist(run/'keyless'/'worker.json',dict(claim=pin(record),pid=os.getpid(),entered_ns=time.monotonic_ns()))


def readback(out,intent,start,end):
    record=intent['admission']
    validate(record,intent['plan'],intent['index'],intent['prior'])
    marker=read(out/'worker.json')
    check(record['host']==intent['host'] and record['noise']==intent['noise'] and
          marker['claim']==pin(record) and type(marker['pid']) is int and marker['pid']>0
          and record['admitted_ns']<=start<=marker['entered_ns']<=end,'missing worker start binding')
    return dict(claim=pin(record),age_ns=record['age_ns'],entered_ns=marker['entered_ns'])
