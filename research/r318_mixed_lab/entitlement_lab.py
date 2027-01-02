"""Prospectively named economic entitlement, native sponsor-bound Job settlement, isolated source-bound R3.18 TEST.
Explicit sponsor terms and deterministic fixture evidence; not a production change,
not external useful-work measurement, no mandatory escalation or uncontrolled payout.
"""
import argparse, json, multiprocessing as mp, re
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import monotonic
from uuid import uuid4
from cryptogenesis import codec, crypto, ledger as L, wallet
from research.operational_sovereignty.engine import exercise as e,model as m
from mixed_r318 import genesis_for
from membership_lab import MembershipLab,pin as predecessor_pin
from growth_lab import GrowthLedger,GrowthTrial
from transport_lab import need,SEATS,WITNESSES
from composed_lab import roster_pin
from century_lab import utc
from sovereign_compute import native
PREFIX='SOVEREIGN-R318-LOCAL-ENTITLEMENT-TEST-'
PROOF=b'R318/entitlement/checkpoint-possession/1\0'
from sovereign_compute import native_jobs
from research.genesis_test.constitutional_experiment.newnet import program
SPONSOR='job-sponsor'
TERMS=dict(schema='R318-scoped-entitlement-TEST/1',scope='prospectively fixed sponsor-specific economic grant; retain native Job escrow and voluntary signed commission; no universal evidence uniqueness',financial=False,common_admin=True)
EVENTS={
 'delivery':dict(event='signed-order-01/delivery',worker='job-worker',amount=1000,right='initial-delivery'),
 'licence':dict(event='signed-order-01/licence',worker='job-worker',amount=600,right='separately priced nonexclusive licence'),
 'maintenance':dict(event='signed-order-01/maintenance',worker='job-maintainer',amount=400,right='separately funded service')
}
def pin():return sha256(codec.canonical([predecessor_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()
def bound_genesis(accounts,validators,name):
    cfg=program.compute_config();cfg[native_jobs.BOUND_FIELD]=native_jobs.BOUND_PROFILE
    return L.make_genesis(accounts,validators,name,pq_only=True,governors={},native_rounds=True,sustained_rounds=True,validator_replacement=True,
        native_asset={'symbol':'TEST','decimals':9},native_fees={'collector':'fees','transfer':9,'registration':14},native_compute=cfg)
def slot(origin,event):
    return sha256(codec.canonical(['r318-fixed-entitlement/v1',origin,SPONSOR,event['event']])).hexdigest()
def grant_terms(origin,event):
    return dict(worker=event['worker'],reviewer='job-reviewer',arbiter='job-arbiter',amount=event['amount'],spec=codec.digest('r318-fixed-entitlement-terms',dict(origin=origin,sponsor=SPONSOR,event=event)))
def commission(origin,event,expires):
    s=slot(origin,event)
    return dict(job=native_jobs.bound_id(SPONSOR,s),capture_slot=s,expires=expires,**grant_terms(origin,event))
class EntitlementLedger(GrowthLedger):
    def __init__(self,envelope,origin,edition,crypto=None):
        L._object(envelope,{'instrument','signatures','checkpoint_proofs'})
        x=deepcopy(envelope['instrument'])
        L._object(x,{'genesis','roles','edition','profile','build','terms','admission','opening','adapter','checkpoint_policies','membership_terms'})
        g=x['genesis']
        m.require(x['adapter']==pin() and x['membership_terms']==dict(TERMS,events=EVENTS) and x['edition']==edition==m.EDITION
            and origin==codec.digest('os-instrument',x) and x['profile']=='constitutional-test'
            and x['build']==m.build() and codec.canonical(x['terms'])==codec.canonical(m.TERMS)
            and x['admission']==m.opening_rule('zero') and m.opening.mode(x)=='zero','UNTRUSTED_MEMBERSHIP_LAB')
        m.require(re.fullmatch(PREFIX+r'[a-f0-9]{32}',g['name'])
            and g==bound_genesis(g['accounts'],g['validators'],g['name'])
            and set(g['validators'])==set(m.VALIDATORS)
            and {k:a['balance'] for k,a in g['accounts'].items()}==m.OPENING,'BAD_MEMBERSHIP_ORIGIN')
        L.Ledger.__init__(self,g,crypto)
        self._tip=self._chain_id=origin
        self.edition,self.profile=edition,x['profile']
        cp=L._object(x['checkpoint_policies'],set(WITNESSES))
        pd=self._state['operating']=dict(
            roles=deepcopy(L._object(x['roles'],set(m.ROLES))),seats={},absent=[],used=[],first=None,retired=None,terminal=None,
            roster=0,epoch=0,distributionCases={},effectReceipts={},mandates={},grants={},claims={},effects={},services={},queue={p:[] for p in m.PURPOSE},
            recovery=None,frozen=[],coverage=1,history=[],revision=0,noticeDays=m.TERMS['baseNoticeDays'],
            clock=0,program=deepcopy(m.UNION),proposals={},veto=[],delegations={},payments={},direction='initial',foundingCharged=0,
            checkpoints=deepcopy(cp),membershipHistory=[])
        m.reviewers.install(x,pd)
        m.opening.install(self,x,pd,envelope['signatures'],m.message)
        for pol in [*pd['roles'].values(),*pd['seats'].values(),*g['validators'].values(),*(a['policy'] for a in g['accounts'].values()),*cp.values()]:
            self._fresh(pd,pol,1)
        self._check(self._state,x,envelope['signatures'],x['admission'])
        proofs=L._object(envelope['checkpoint_proofs'],set(WITNESSES))
        for name in WITNESSES:
            self._authorize(cp[name],proofs[name],PROOF+codec.canonical([origin,name]),[],all_keys=True)

        pd['entitlement_charter']=deepcopy(EVENTS)
        pd['entitlement_funded']={}
    def _apply(self,state,item,height):
        b=item.get('body',{})
        if b.get('kind')!='compute' or b.get('actor')!=SPONSOR:
            return super()._apply(state,item,height)
        p=b['payload'];action=p.get('action');d=p.get('input',{});pd=state['operating']
        if action==native_jobs.BUNDLE_ACTION:
            raise L.LedgerError('SCOPED_SPONSOR_REQUIRES_ADMITTED_ENTITLEMENT')
        if action!='job_commission':
            return super()._apply(state,item,height)
        m.require(m.state_phase(pd,height)=='ordinary','ENTITLEMENT_ORDINARY_SCOPE')
        matches=[(name,event) for name,event in pd['entitlement_charter'].items() if d.get('capture_slot')==slot(self.chain_id,event)]
        m.require(len(matches)==1,'UNKNOWN_ENTITLEMENT')
        name,event=matches[0]
        m.require(d==commission(self.chain_id,event,d.get('expires')),'EXACT_PROSPECTIVE_ENTITLEMENT_REQUIRED')
        m.require(name not in pd['entitlement_funded'],'ENTITLEMENT_ALREADY_FUNDED')
        super()._apply(state,item,height)
        pd['entitlement_funded'][name]=d['job']
class EntitlementBound(EntitlementLedger):
    def __init__(self,genesis,crypto=None):
        L._object(genesis,{'envelope','edition','origin','validator_membership'})
        need(genesis['validator_membership']==genesis['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)
class EntitlementTrial(GrowthTrial):
    def __init__(self,root,edition):
        root.mkdir(mode=0o700)
        self.root,self.edition,self.profile,self.zero=root,edition,'constitutional-test',monotonic()
        self.crypto,self.keys,self.events,self.failures=crypto.OpenSSLCrypto(),{},[],[]
        accts={n:dict(balance=v,policy=self.new(n)) for n,v in m.OPENING.items()}
        validators={n:self.new(n) for n in m.VALIDATORS}
        x=dict(genesis=bound_genesis(accts,validators,PREFIX+uuid4().hex),roles={n:self.new(n) for n in m.ROLES},
               edition=edition,profile=self.profile,build=m.build(),terms=m.TERMS,admission=m.opening_rule(),adapter=pin(),
               checkpoint_policies={n:self.new(n) for n in WITNESSES},membership_terms=dict(TERMS,events=EVENTS))
        m.opening.prepare(self,x,'zero')
        self.origin=codec.digest('os-instrument',x)
        env=dict(instrument=x,signatures=self.approve(x,e.select(x['admission'],dict(seats={},absent=[]))),
            checkpoint_proofs={n:wallet.sign_message(self.crypto,self.keys[n],PROOF+codec.canonical([self.origin,n])) for n in WITNESSES})
        self.ledger=EntitlementLedger(env,self.origin,edition,self.crypto)
        (root/'origin').write_bytes(codec.canonical(env))
        self.utc=1780000010
        self.bound=dict(envelope=env,edition=self.edition,origin=self.origin,validator_membership=x['genesis']['validator_membership'])
        self.roster=None
        self.roster_pin=roster_pin(self.ledger)
        self.ctx=mp.get_context('spawn')
        self.links={}
        self.observations=[]
        for name in (*SEATS,*WITNESSES):
            (root/name).mkdir(mode=0o700)
        try:
            for name in (*SEATS,*WITNESSES): self.start(name)
        except BaseException:
            self.close()
            raise

    def replay(self):
        l=EntitlementBound(self.bound)
        for h in range(1,self.ledger.height+1):
            r=e.read(self.root/str(h));receipt=l.commit(r['block'])
            need(receipt==r['receipt'] and l.state==r['state'],'REPLAY_DIVERGENCE')
        need(l.tip==self.ledger.tip and l.state==self.ledger.state,'REPLAY_TIP');return l

def main(root,source,baseline):
 t=(GrowthTrial if baseline else EntitlementTrial)(root,e.manifest(source));t.utc=utc(2027);(root/'bound.json').write_bytes(codec.canonical(t.bound))
 t.do('owner',dict(ref='entitlement-funding',recipient='provider',amount=1000000,fee=9))
 for n in (SPONSOR,'job-worker','job-maintainer','job-reviewer','job-arbiter','other-sponsor'):
  p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=100000,fee=14,policy=p)),n))
 for i in range(1,5):e.add(t,i,ready=(i==4))
 def item(name,action,data):return t.add_native(t.ledger.transaction('compute',name,dict(action=action,input=data)))
 def no(label,actor,action,data):
  before=t.ledger.state;tip=t.ledger.tip
  t.refuse(label,lambda:t.ledger.prepare_block([item(actor,action,data)]))
  need(before==t.ledger.state and t.ledger.tip==tip,'REFUSAL_MUTATED_STATE')
 evidence=codec.digest('fixture-evidence','same exact signed-delivery evidence bytes')
 payouts=[]
 def pay(sponsor,d):
  n=d['job'];worker=d['worker'];before=t.ledger.state['accounts'][worker]['balance']
  t.submit(item(sponsor,'job_commission',d))
  t.submit(item(worker,'job_submit',dict(job=n,spec=d['spec'],evidence=evidence)))
  rv=dict(job=n,spec=d['spec'],evidence=evidence,verdict=codec.digest('fixture-review',d['spec']))
  t.submit(item('job-reviewer','job_review',dict(rv,approve=True)))
  t.submit(item(sponsor,'job_accept',rv));t.submit(item(worker,'job_settle',dict(job=n)))
  need(t.ledger.state['accounts'][worker]['balance']==before+d['amount']-6,'EXACT_PAYMENT_NET_FEES')
  payouts.append(dict(sponsor=sponsor,job=n,worker=worker,amount=d['amount'],evidence=evidence))
 if baseline:
  orig=grant_terms(t.origin,EVENTS['delivery'])
  for alias in ('delivery-first','delivery-renamed'):
   pay(SPONSOR,dict(job=alias,expires=t.ledger.height+20,**orig))
  need(sum(x['amount'] for x in payouts)==2000,'BASELINE_DUPLICATE')
 else:
  d=commission(t.origin,EVENTS['delivery'],t.ledger.height+20)
  false=deepcopy(d);false['job']='renamed-delivery';false.pop('capture_slot')
  no('ordinary alias cannot draw on scoped grant',SPONSOR,'job_commission',false)
  false=deepcopy(d);false['capture_slot']=sha256(b'new label').hexdigest();false['job']=native_jobs.bound_id(SPONSOR,false['capture_slot'])
  no('new slot name not an independently granted event',SPONSOR,'job_commission',false)
  false=deepcopy(d);false['amount']+=1
  no('increased principal',SPONSOR,'job_commission',false)
  false=deepcopy(d);false['worker']='job-maintainer'
  no('substituted beneficiary',SPONSOR,'job_commission',false)
  false=deepcopy(d);false['spec']=codec.digest('relabelled-spec',d['spec'])
  no('altered grant terms',SPONSOR,'job_commission',false)
  no('cannot bypass scope through milestone bundle',SPONSOR,'job_milestones',dict(steps=[dict(job='alias-first',expires=t.ledger.height+20,**grant_terms(t.origin,EVENTS['delivery'])),dict(job='alias-second',expires=t.ledger.height+23,**grant_terms(t.origin,EVENTS['delivery']))]))
  pay(SPONSOR,d)
  false=commission(t.origin,EVENTS['delivery'],t.ledger.height+20)
  no('same entitlement cannot be funded again after settlement',SPONSOR,'job_commission',false)
  no('same settled entitlement cannot settle twice',SPONSOR,'job_settle',dict(job=d['job']))
  for name in ('licence','maintenance'):
   pay(SPONSOR,commission(t.origin,EVENTS[name],t.ledger.height+20))
  # The same evidence remains lawful for a distinct voluntary unrelated payer.
  pay('other-sponsor',dict(job='unrelated-licence',expires=t.ledger.height+20,**grant_terms(t.origin,EVENTS['licence'])))
  need(len(t.ledger.state['operating']['entitlement_funded'])==3,'EXACT_GRANTED_EVENTS')
  need(sum(x['amount'] for x in payouts if x['sponsor']==SPONSOR)==2000,'EXACT_SCOPED_PAYOUTS')
 state=t.ledger.state;need(sum(v['balance'] for v in state['accounts'].values())+native.locked_supply(state)==10**18,'CONSERVATION')
 need(all(j['status']=='settled' and j['escrow']==0 for j in state['compute']['jobs'].values()),'SETTLED')
 t.replay()
 result=dict(scope='source-bound native signed R3.18 synthetic '+('legacy duplicate-ID baseline' if baseline else 'prospective scoped grant, native sponsor-bound Job'),baseline=baseline,origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,payouts=payouts,refusals=t.failures,total_supply_atoms=10**18)
 (root/'summary.json').write_bytes(codec.canonical(result));print('ENTITLEMENT_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);p.add_argument('--baseline',action='store_true');a=p.parse_args();main(a.root,a.source,a.baseline)
