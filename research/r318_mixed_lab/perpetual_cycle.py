"""Execute existing R3.18 regression and isolated qualification commands, preserving every log.

Use a new directory for each full cycle. Re-run only materially affected checks
on an incremental cycle. All results are scoped engineering evidence; no legal
or operational authority is inferred. No AWS/real SOV/live history operations.
"""
import argparse,json,subprocess,sys,os
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
def main(a):
    repo=a.repo.resolve();out=a.output.resolve()
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    py=str(a.python.resolve());manifest=str(a.manifest.resolve())
    M='research.operational_sovereignty';E=M+'.engine';lab=repo/'research/operational_sovereignty'
    env={**os.environ,'PYTHONPATH':str(repo)}
    cmds={
      'public-js':['node','--test',*map(str,sorted((lab/'engine').glob('*.test.cjs')))],
      'public-python':[py,'-B','-m','unittest','discover','-s','tests','-p','test_operating_*.py'],
      'public-operational':[py,'-B','-m','unittest','discover','-s','tests','-p','test_operational_sovereignty.py'],
      'installation-public':[py,'-IB',str(lab/'installation/test_install_test.py')],
      'control-build':[py,'-IB',str(lab/'control/build.py'),str(out/'control-public.html')],
      'control-test':['node',str(lab/'control/test-control.cjs'),str(out/'control-public.html')],
      'exact-constitution-primary':[py,'-BP','-m',E+'.exercise','run',str(out/'primary'),manifest,'--profile','constitutional-test'],
      'exact-constitution-comparison':[py,'-BP','-m',E+'.exercise','run',str(out/'comparison'),manifest,'--profile','inert-comparison-test'],
      'five-allocations':[py,'-BP','-m',M+'.allocation_checks',str(out/'policies'),manifest,'--generate'],
      'termination':[py,'-BP','-m',M+'.termination',str(out/'termination'),manifest,'--generate'],
      'matched-methods':[py,'-BP','-m',M+'.compare_methods',str(out/'matched'),manifest,'--generate'],
      'founder-continuity':[py,'-BP','-m',E+'.continuity',str(out/'expiry'),manifest],
      'structural-restoration':[py,'-BP','-m',E+'.shortfall_trial',str(out/'shortfall'),manifest,'--profile','constitutional-test','--generate'],
      'opening-boundaries':[py,'-BP','-m',E+'.opening_test',str(out/'openings'),manifest,'--profile','constitutional-test','--generate'],
      'complete-founder-loss':[py,'-BP','-m',M+'.founder_recovery',str(out/'founder-loss'),manifest,'--profile','constitutional-test','--generate'],
      'reviewer-restoration':[py,'-BP','-m',E+'.reviewer_trial',str(out/'reviewer'),manifest,'--profile','constitutional-test','--generate'],
      'protective-hold':[py,'-BP','-m',E+'.holds',str(out/'holds'),manifest,'--profile','constitutional-test'],
      'contested-distributions':[py,'-BP','-m',E+'.holds',str(out/'disputes'),manifest,'--profile','constitutional-test','--disputes'],
      'native-round-regressions':[py,'-B','-m','unittest','discover','-s','tests','-p','test_distributed_round.py'],
      'finite-evolution-probe':[py,'-B',str(Path(__file__).with_name('forever_probe.py')),str(out/'forever-probe'),manifest],
    }
    selected=a.only or list(cmds)
    if any(n not in cmds for n in selected):raise ValueError('unknown test group')
    if 'control-test' in selected and 'control-build' not in selected:raise ValueError('control-test requires control-build in same cycle')
    for label in selected:
        f=out/(label+'.log')
        print(label,'started',flush=True)
        t0=datetime.now(timezone.utc).isoformat()
        with f.open('wb') as fh:
            run_env=dict(env)
            if label=='complete-founder-loss' and a.founder_recovery_pythonpath:
                run_env['PYTHONPATH']=str(a.founder_recovery_pythonpath.resolve())
                cmds[label][2:4]=[str(lab/'founder_recovery.py')]
            result=subprocess.run(cmds[label],cwd=repo,env=run_env,stdout=fh,stderr=subprocess.STDOUT)
        code=result.returncode
        (out/(label+'.result')).write_text(f'{label}\t{code}\n')
        (out/(label+'.json')).write_text(json.dumps({'command':cmds[label],'exit':code,'start':t0,'end':datetime.now(timezone.utc).isoformat(),'log_sha256':sha256(f.read_bytes()).hexdigest()},indent=2)+'\n')
        print(label,'exit',code,flush=True)
    # Failure remains in evidence rather than stopping unrelated later tests.
    # Caller must qualify the scope and record known environment blockers separately.
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('repo','python','manifest','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--only',nargs='+')
    p.add_argument('--founder-recovery-pythonpath',type=Path,help='Exact prior R3.18 isolated installed wheel extraction (omega318), required for complete-founder-loss.')
    main(p.parse_args())
