"""Native signed TEST settlement of a bounded modeled service plan.
Actual local signature challenge/receipt evidence; not independent service
administration, market prices, external surplus, or real security funding.
"""
import argparse,base64,json
from pathlib import Path
from copy import deepcopy
from secrets import token_hex
from hashlib import sha256
from cryptogenesis import codec,ledger as L,wallet
from research.operational_sovereignty.engine import exercise as e
from century_lab import CenturyTrial,utc,need
from sovereign_compute import native
from qualification.tokenogenesis.model import Case
from security_compensation_optimizer import scenario
DOMAIN=b'R318/disposable-security-service-challenge/1\0'
def native_plan():
    source=Path(__file__).parent/'qualification/tokenogenesis/confirmation.json'
    rows=json.loads(source.read_bytes());case=Case.read(next(x for x in rows if x['name']=='joint-deviation-pressure'))
    x=scenario(case,20,60);p=x['selected']
    need(p is not None and p['status']=='PASS' and p['kind']=='robust-conventional' and all(o['retainer']==0 for o in p['offers']),'NO_PROOF_ONLY_PLAN')
    return dict(input_sha256=sha256(source.read_bytes()).hexdigest(),scope='hypothetical reused modeled scenario; no actual prices, no independent checker assurance',plan=p,budget=case.budget,operator_costs=list(case.costs),outside=list(case.outside),joint=case.joint_shirking_gain)
def message(request):return DOMAIN+codec.canonical(request)
def main(root,source):
 t=CenturyTrial(root,e.manifest(source));t.utc=utc(2027);(root/'bound.json').write_bytes(codec.canonical(t.bound))
 p=native_plan();(root/'plan.json').write_bytes(codec.canonical(p))
 t.do('owner',dict(ref='security-service-funding',recipient='provider',amount=1000000,fee=9))
 for n in ('security-sponsor','security-reviewer','security-arbiter',*[f'payee-{i}' for i in range(4)]):
  pol=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000,fee=14,policy=pol)),n))
 for i in range(1,5):e.add(t,i,ready=(i==4))
 def item(n,a,data):return t.add_native(t.ledger.transaction('compute',n,dict(action=a,input=data)))
 records={}
 roster=sorted(t.ledger.state['validators']);anchor=t.ledger.tip;anchor_height=t.ledger.height
 requests={}
 for i,o in enumerate(p['plan']['offers']):
  validator=roster[i];payee=f'payee-{i}';request=dict(origin=t.origin,anchor=anchor,height=anchor_height,validator=validator,payee=payee,nonce=token_hex(32),service='TEST local authenticated receipt-check challenge',plan=codec.digest('security-plan',p),bonus=o['bonus'])
  requests[payee]=request
  n='service-'+payee;spec=codec.digest('r318-signed-security-service',request)
  terms=dict(job=n,worker=payee,reviewer='security-reviewer',arbiter='security-arbiter',amount=o['bonus'],expires=t.ledger.height+20,spec=spec)
  t.submit(item('security-sponsor','job_commission',terms))
  pol=t.ledger.state['validators'][validator];proof=wallet.sign_message(t.crypto,t.keys[validator],message(request))
  t.ledger._authorize(pol,proof,message(request),[],all_keys=True)
  wrong=deepcopy(request);wrong['nonce']=token_hex(32)
  t.refuse('wrong service challenge cannot prove delivery',lambda:t.ledger._authorize(pol,proof,message(wrong),[],all_keys=True))
  corrupt=deepcopy(proof);k=sorted(corrupt)[0];b=bytearray(base64.b64decode(corrupt[k]));b[0]^=1;corrupt[k]=base64.b64encode(b).decode('ascii')
  t.refuse('modified service possession proof',lambda:t.ledger._authorize(pol,corrupt,message(request),[],all_keys=True))
  ev=codec.digest('r318-security-service-proof',dict(request=request,proof=proof))
  data=dict(job=n,spec=spec,evidence=ev)
  t.submit(item(payee,'job_submit',data))
  rv=dict(data,verdict=codec.digest('r318-security-verdict',dict(request=request,proof=proof)))
  t.submit(item('security-reviewer','job_review',dict(rv,approve=True)))
  t.submit(item('security-sponsor','job_accept',rv))
  before=t.ledger.state['accounts'][payee]['balance']
  t.submit(item(payee,'job_settle',dict(job=n)))
  need(t.ledger.state['accounts'][payee]['balance']==before+o['bonus']-3,'SERVICE_SETTLEMENT')
  t.refuse('same service Job cannot settle twice',lambda:t.ledger.prepare_block([item(payee,'job_settle',dict(job=n))]))
  records[n]=dict(request=request,proof=proof,evidence=ev,spec=spec,amount=o['bonus'],paid_height=t.ledger.height)
 # Separately funded absent-service control: no signed response, no earned Job settlement.
 n='service-absent';d=dict(job=n,worker='payee-0',reviewer='security-reviewer',arbiter='security-arbiter',amount=30,expires=t.ledger.height+4,spec=codec.digest('absent-service','no response'))
 t.submit(item('security-sponsor','job_commission',d))
 t.refuse('mere enrollment cannot settle unperformed service',lambda:t.ledger.prepare_block([item('payee-0','job_settle',dict(job=n))]))
 while t.ledger.height<=d['expires']:t.do('observe')
 t.submit(item('security-sponsor','job_refund',dict(job=n)))
 s=t.ledger.state;need(sum(v['balance'] for v in s['accounts'].values())+native.locked_supply(s)==10**18,'CONSERVATION')
 need(all(s['compute']['jobs'][n]['status']=='settled' for n in records) and s['compute']['jobs']['service-absent']['status']=='refunded','SERVICE_RESOLUTION')
 t.replay()
 (root/'service-proofs.json').write_bytes(codec.canonical(records))
 result=dict(scope='Native signed common-admin R3.18 service-challenge settlement; explicitly synthetic economic inputs and separate funded absence control',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,anchor=anchor,anchor_height=anchor_height,service_principal=sum(x['amount'] for x in records.values()),service_rail_fees=4*5*3,absent_refund=30,absence_rail_fees=6,refusals=t.failures,total_supply_atoms=10**18)
 (root/'summary.json').write_bytes(codec.canonical(result));print('SECURITY_SERVICE_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
