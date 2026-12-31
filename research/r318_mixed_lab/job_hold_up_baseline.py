"""Reproduce sponsor hold-up using original source-bound R3.18 native Job rules."""
import argparse,json
from pathlib import Path
from cryptogenesis import codec
from sovereign_compute import native
from growth_lab import GrowthTrial,GrowthBound
from century_lab import utc,need
from research.operational_sovereignty.engine import exercise as e

def main(root,source):
 t=GrowthTrial(root,e.manifest(source));t.utc=utc(2027);(root/'bound.json').write_bytes(codec.canonical(t.bound))
 t.do('owner',dict(ref='job-funding',recipient='provider',amount=1000000,fee=9))
 for n in ('job-sponsor','job-worker','job-reviewer','job-arbiter'):
  p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=100000,fee=14,policy=p)),n))
 for i in range(1,5):e.add(t,i,ready=(i==4))
 def item(name,action,data):return t.add_native(t.ledger.transaction('compute',name,dict(action=action,input=data)))
 ident='approved-job';spec=codec.digest('job-specification',ident);ev=codec.digest('job-evidence','accepted objective work fixture');verdict=codec.digest('job-review',ev)
 expires=t.ledger.height+5
 amount=1000
 before={n:t.ledger.state['accounts'][n]['balance'] for n in ('job-sponsor','job-worker','job-reviewer')}
 t.submit(item('job-sponsor','job_commission',dict(job=ident,worker='job-worker',reviewer='job-reviewer',arbiter='job-arbiter',spec=spec,amount=amount,expires=expires)))
 t.submit(item('job-worker','job_submit',dict(job=ident,spec=spec,evidence=ev)))
 t.submit(item('job-reviewer','job_review',dict(job=ident,spec=spec,evidence=ev,verdict=verdict,approve=True)))
 mid=t.ledger.state['compute']['jobs'][ident];need(mid['status']=='approved' and mid['escrow']==amount,'APPROVAL')
 t.refuse('worker cannot settle approved job without sponsor assent',lambda:t.ledger.prepare_block([item('job-worker','job_settle',dict(job=ident))]))
 while t.ledger.height<=expires:t.do('observe')
 t.submit(item('job-sponsor','job_refund',dict(job=ident)))
 state=t.ledger.state;job=state['compute']['jobs'][ident];need(job['status']=='refunded' and job['reason']=='expired' and job['escrow']==0,'REFUND')
 t.refuse('worker cannot settle refunded approved work',lambda:t.ledger.prepare_block([item('job-worker','job_settle',dict(job=ident))]))
 after={n:state['accounts'][n]['balance'] for n in before};need(after['job-sponsor']==before['job-sponsor']-6 and after['job-worker']==before['job-worker']-3 and after['job-reviewer']==before['job-reviewer']-3,'NATIVE_FEE_BALANCES')
 need(sum(a['balance'] for a in state['accounts'].values())+native.locked_supply(state)==10**18,'CONSERVATION')
 t.replay()
 result=dict(scope='actual source-bound signed R3.18 native Job baseline; approval is reviewer assertion, not external measured work',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,commission_atoms=amount,worker_payment_atoms=0,refund_atoms=amount,reviewed_approved=True,before=before,after=after,refusals=t.failures,conservation_atoms=10**18)
 (root/'summary.json').write_bytes(codec.canonical(result));print('BASELINE_HOLDUP_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
