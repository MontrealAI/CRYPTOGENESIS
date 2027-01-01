from pathlib import Path
from qualification.distributed_round import run_scenario,verify_bundle
from cryptogenesis.wallet import read_json
from cryptogenesis.ledger import LedgerError
import resource,sys,time,json,hashlib,copy
def cpu():return sum(sum(resource.getrusage(i)[:2]) for i in [resource.RUSAGE_SELF,resource.RUSAGE_CHILDREN])
def verify(root):
 d=read_json(root/'rounds.json')
 assert verify_bundle(d)['balances']=={'alice':977,'bob':23}
 d['timeout_proofs'][0].pop()
 try:verify_bundle(d)
 except LedgerError:pass
 else:raise AssertionError
 return hashlib.sha256((root/'rounds.json').read_bytes()).hexdigest()
if __name__=='__main__':
 assert __debug__
 audit=[]
 for n in (4,7):
    for scenario in ('proposer-loss','split-lock'):
        root=Path(sys.argv[1])/f'{n}-{scenario}'
        t=cpu()
        if len(sys.argv)==2:
            r=run_scenario(n,scenario,root)
            c=round(cpu()-t,3)
            if scenario=='split-lock':assert r['restored_exact_lock_after_sigkill'] and r['rolled_back_interrupted_write_and_retained_retry']
            else:assert r['observed_subquorum_halt'] and r['late_proposer_installed_certified_tip']
            obj=dict(n=n,scenario=scenario,ms=r['elapsed_milliseconds'],cpu=c,round=r['finality_round'],peers=r['committed_processes'],sha=verify(root),bytes=(root/'rounds.json').stat().st_size)
            audit.append(obj);print(obj,file=sys.stderr,flush=True)
        else:assert verify(root)==json.load(open(sys.argv[2]))[(n==7)*2+(scenario=='split-lock')]['sha']
 print(json.dumps(audit,indent=1))
