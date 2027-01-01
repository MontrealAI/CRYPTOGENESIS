"""Synthetic contract tests. No test fixtures enter the admission register."""
from pathlib import Path
import copy,runpy,subprocess,sys,tempfile,json
here=Path(__file__).resolve().parent
g=runpy.run_path(str(here/'check.py'))
digest,verify,derive,read=(g[k] for k in ('digest','verify_release','derive','read'))
base=read(here/'release.json')
history=read(here.parent/'history.json')
active=[g['loads'](x) for x in (here/'admissions.ndjson').read_bytes().splitlines()]
live,approvals=(read(here.parent/'engine'/k) for k in ('live.json','approvals.json'))
pin=(here/'PIN.sha256').read_text().split()[0]
verify(pin,base,history,active,live,approvals)
negative=[]
def refuse(name,fn,*args):
    try:fn(*args)
    except (ValueError,TypeError,KeyError):negative.append(name);return
    raise RuntimeError('Unexpected acceptance '+name)
def scenario(control=1000,observed=900,lo=8900,hi=9100,value=9550):
    change=dict(id='fixture-only',effective='2027-03',until='2027-08',parameter='computeBps',
        value=value,evidence=['fixture'])
    study=dict(source='fixture',url='https://example.org/study',published='2026-11-05',observed='2026-12-28',
        evidenceDigest='1'*64,parameter='computeBps',unit='compute_per_accepted_service',
        baseline=control,candidate=observed,workload='fixed accepted job suite v1',comparator='matched peer A',
        alternative='candidate B',conditions='identical load, verifier and power',author='team-a',reproducer='team-b',
        reviewer='team-c',lowerBps=lo,upperBps=hi,coverageBps=5000,quality=dict(metric='exact acceptances',
        direction='higher',baseline=900,candidate=900),matched=True,completeCosts=True,independent=True,
        effective='2027-03',until='2027-08')
    return change,study
# Positive synthetic contracts branch from a fictitious evidence row. No actual evidence is upgraded.
fiction=dict(previous=history[-1]['digest'],observed='2026-12-31T12:00:00Z',streams={'test':['fixture']},decisions={'fixture':'test'})
fiction['digest']=digest(fiction)
testhistory=history+[fiction]
def append(change,study,prior=active):
    r=dict(seq=len(prior),previous=prior[-1]['digest'],historyHead=fiction['digest'],version='fixture-v2',reviewed='2026-12-31',
           action='admit',note='Synthetic only',change=change,study=study)
    r['digest']=digest(r)
    return prior+[r]
def trycase(c,s):
    rows=append(c,s)
    g['linked'](rows,rows[-1]['digest'])
    return derive(rows,testhistory,'2026-12-31')
positive=scenario()
adverse=scenario(observed=1100,lo=10900,hi=11100,value=10450)
if trycase(*positive)[0]['changes'][0]['value']!=9550 or trycase(*adverse)[0]['changes'][0]['value']!=10450:
    raise RuntimeError('Direction failure')
for k,value in [('comparator',''),('alternative','matched peer A'),('quality',{}),('workload',''),('matched',False),
 ('completeCosts',False),('author','team-b'),('independent',False),('reviewer','TEAM-A'),('unit','archive_read'),
 ('candidate',1010),('upperBps',10100),('coverageBps',10001),('published','2026-12-30'),('observed','2027-01-01'),
 ('url','ftp://example.org/data'),('evidenceDigest',''),('effective','2027-02'),('until','2027-09'),('parameter','costBps')]:
    c,s=scenario();s[k]=value;refuse('invalid '+k,trycase,c,s)
c,s=scenario();s['quality']['candidate']=800;refuse('quality loss',trycase,c,s)
c,s=scenario();c['value']=9100;refuse('wrong weighting',trycase,c,s)
c,s=scenario();c['evidence']=['unlisted'];refuse('missing source',trycase,c,s)
c,s=scenario();c['effective']=s['effective']='2026-01';refuse('retroactive',trycase,c,s)
c,s=scenario();c['until']=s['until']='2027-03';refuse('zero interval',trycase,c,s)
c,s=scenario();rows=append(c,s);refuse('duplicate admission',derive,append(c,s,rows),testhistory,'2026-12-31')
refuse('history truncation',verify,pin,base,history[:-1],active,live,approvals)
refuse('history reorder',verify,pin,base,list(reversed(history)),active,live,approvals)
refuse('change ledger under same pin',verify,pin,base,history,rows,live,approvals)
refuse('invented release',verify,'a'*64,base,history,active,live,approvals)
refuse('duplicate JSON key',g['loads'],'{"id":"a","id":"b"}')
with tempfile.TemporaryDirectory(dir=here) as d:
    for flag,data in [('--input',dict(live,changes=[positive[0]])),('--approvals',dict(approvals,approved=[{'authorized':True}]))]:
        path=Path(d)/'fixture.json';path.write_text(json.dumps(data))
        x=subprocess.run([sys.executable,'-IB',str(here/'check.py'),flag,str(path)],capture_output=True,text=True)
        if x.returncode==0 or 'edited or unauthorized input' not in x.stderr:raise RuntimeError(flag)
        negative.append(flag)
print(json.dumps(dict(releasedChanges=len(live['changes']),syntheticDirections=2,refusals=len(negative),refused=negative),ensure_ascii=False))
