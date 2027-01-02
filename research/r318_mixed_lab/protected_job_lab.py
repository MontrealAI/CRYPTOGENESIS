"""Opt-in protected objective Job settlement, isolated source-bound R3.18 TEST.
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
PREFIX='SOVEREIGN-R318-LOCAL-EARNED-JOB-TEST-'
PROOF=b'R318/earned-job/checkpoint-possession/1\0'
WINDOW=2 # disclosed finite test fixture, not policy for all markets.
TERMS=dict(schema='R318-protected-objective-test-job/1',scope='voluntary opt-in commission with fixed specification and independent objective fixture, funded bounded challenge, no automatic refund of approved earned work',founding=False,financial=False,common_admin=True,challenge_blocks=WINDOW)
def pin():return sha256(codec.canonical([predecessor_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()
def expected_evidence(name):
    return codec.digest('r318-test-objective-evidence',dict(job=name,result=sum(i*i for i in range(1,101)),scope='deterministic qualification fixture only'))
def spec_for(data):
    return codec.digest('r318-protected-job-terms',dict(profile=TERMS,terms={k:v for k,v in data.items() if k!='spec'},expected=expected_evidence(data['job'])))
class ProtectedJobLedger(GrowthLedger):
    def __init__(self,envelope,origin,edition,crypto=None):
        L._object(envelope,{'instrument','signatures','checkpoint_proofs'})
        x=deepcopy(envelope['instrument'])
        L._object(x,{'genesis','roles','edition','profile','build','terms','admission','opening','adapter','checkpoint_policies','membership_terms'})
        g=x['genesis']
        m.require(x['adapter']==pin() and x['membership_terms']==TERMS and x['edition']==edition==m.EDITION
            and origin==codec.digest('os-instrument',x) and x['profile']=='constitutional-test'
            and x['build']==m.build() and codec.canonical(x['terms'])==codec.canonical(m.TERMS)
            and x['admission']==m.opening_rule('zero') and m.opening.mode(x)=='zero','UNTRUSTED_MEMBERSHIP_LAB')
        m.require(re.fullmatch(PREFIX+r'[a-f0-9]{32}',g['name'])
            and g==genesis_for(g['accounts'],g['validators'],g['name'])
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

        pd['protected_jobs']={}

    def _apply(self,state,item,height):
        body=item.get('body',{})
        if body.get('kind')!='compute':return super()._apply(state,item,height)
        payload=body['payload'];action=payload.get('action');d=payload.get('input',{});ident=d.get('job');actor=body['actor'];pd=state['operating'];protected=pd['protected_jobs']
        if action=='job_commission' and isinstance(ident,str) and ident.startswith('earned-'):
            m.require(m.state_phase(pd,height)=='ordinary','PROTECTED_JOB_ORDINARY_SCOPE')
            m.require(d.get('spec')==spec_for(d),'EXPLICIT_PROTECTED_TERMS_REQUIRED')
            super()._apply(state,item,height)
            protected[ident]=dict(expected=expected_evidence(ident),spec=d['spec'],approved_height=None,expires=d['expires'])
            return
        if ident not in protected or action not in ('job_submit','job_review','job_dispute','job_accept','job_settle','job_refund','job_cancel'):
            return super()._apply(state,item,height)
        r=protected[ident];job=state['compute']['jobs'][ident];phase=job['status']
        if action=='job_review' and d.get('approve') is True:
            m.require(job['evidence']==r['expected'],'OBJECTIVE_EVIDENCE_MISMATCH')
            m.require(height<=job['expires']-WINDOW,'INSUFFICIENT_CHALLENGE_WINDOW')
        if action=='job_dispute' and phase=='approved':
            m.require(r['approved_height'] is not None and height<=r['approved_height']+WINDOW,'CHALLENGE_WINDOW_EXPIRED')
        if action=='job_refund':
            m.require(phase not in ('approved','disputed') and not (phase=='submitted' and job['evidence']==r['expected']),'PROTECTED_EARNED_OR_UNRESOLVED_CLAIM')
        if action=='job_settle' and phase=='approved':
            m.require(actor in (job['worker'],job['sponsor']) and job['evidence']==r['expected'] and r['spec']==job['spec'] and r['approved_height'] is not None and height>r['approved_height']+WINDOW,'EARNED_RELEASE_NOT_READY')
            # Pre-authorized by the exact sponsor-signed protected spec; worker's signed settle is still required.
            # Base native job settlement and fee, signature, supply and receipt validation execute unchanged.
            job['status']='accepted'
        super()._apply(state,item,height)
        if action=='job_review' and d.get('approve') is True:r['approved_height']=height
        if action=='job_review' and d.get('approve') is False:r['approved_height']=None
class ProtectedJobBound(ProtectedJobLedger):
    def __init__(self,genesis,crypto=None):
        L._object(genesis,{'envelope','edition','origin','validator_membership'})
        need(genesis['validator_membership']==genesis['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)
class ProtectedJobTrial(GrowthTrial):
    def __init__(self,root,edition):
        root.mkdir(mode=0o700)
        self.root,self.edition,self.profile,self.zero=root,edition,'constitutional-test',monotonic()
        self.crypto,self.keys,self.events,self.failures=crypto.OpenSSLCrypto(),{},[],[]
        accts={n:dict(balance=v,policy=self.new(n)) for n,v in m.OPENING.items()}
        validators={n:self.new(n) for n in m.VALIDATORS}
        x=dict(genesis=genesis_for(accts,validators,PREFIX+uuid4().hex),roles={n:self.new(n) for n in m.ROLES},
               edition=edition,profile=self.profile,build=m.build(),terms=m.TERMS,admission=m.opening_rule(),adapter=pin(),
               checkpoint_policies={n:self.new(n) for n in WITNESSES},membership_terms=TERMS)
        m.opening.prepare(self,x,'zero')
        self.origin=codec.digest('os-instrument',x)
        env=dict(instrument=x,signatures=self.approve(x,e.select(x['admission'],dict(seats={},absent=[]))),
            checkpoint_proofs={n:wallet.sign_message(self.crypto,self.keys[n],PROOF+codec.canonical([self.origin,n])) for n in WITNESSES})
        self.ledger=ProtectedJobLedger(env,self.origin,edition,self.crypto)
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
        l=ProtectedJobBound(self.bound)
        for h in range(1,self.ledger.height+1):
            r=e.read(self.root/str(h));receipt=l.commit(r['block'])
            need(receipt==r['receipt'] and l.state==r['state'],'REPLAY_DIVERGENCE')
        need(l.tip==self.ledger.tip and l.state==self.ledger.state,'REPLAY_TIP');return l

def main(root,source):
 t=ProtectedJobTrial(root,e.manifest(source));t.utc=utc(2027);(root/'bound.json').write_bytes(codec.canonical(t.bound))
 t.do('owner',dict(ref='protected-job-funding',recipient='provider',amount=1000000,fee=9))
 for n in ('job-sponsor','job-worker','job-reviewer','job-arbiter'):
  p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=100000,fee=14,policy=p)),n))
 for i in range(1,5):e.add(t,i,ready=(i==4))
 def item(name,action,data):return t.add_native(t.ledger.transaction('compute',name,dict(action=action,input=data)))
 outcomes=[]
 def phase(n):return t.ledger.state['compute']['jobs'][n]['status']
 def advance(h):
  while t.ledger.height<h:t.do('observe')
 def commission(n,amount):
  d=dict(job=n,worker='job-worker',reviewer='job-reviewer',arbiter='job-arbiter',amount=amount,expires=t.ledger.height+9)
  d['spec']=spec_for(d)
  bad=deepcopy(d);bad['spec']=codec.digest('invalid-spec',n)
  t.refuse('missing opt-in specification',lambda:t.ledger.prepare_block([item('job-sponsor','job_commission',bad)]))
  t.submit(item('job-sponsor','job_commission',d));return d
 def submit_review(d,ev,approve=True):
  n=d['job'];t.submit(item('job-worker','job_submit',dict(job=n,spec=d['spec'],evidence=ev)))
  rv=dict(job=n,spec=d['spec'],evidence=ev,verdict=codec.digest('review',n),approve=approve)
  return rv
 d=commission('earned-approved',1000);n=d['job'];rv=submit_review(d,expected_evidence(n))
 t.submit(item('job-reviewer','job_review',rv));ap=t.ledger.height
 t.refuse('premature protected settlement',lambda:t.ledger.prepare_block([item('job-worker','job_settle',dict(job=n))]))
 advance(d['expires'])
 t.refuse('approved work cannot be refunded after expiry',lambda:t.ledger.prepare_block([item('job-sponsor','job_refund',dict(job=n))]))
 before=t.ledger.state['accounts']['job-worker']['balance']
 t.submit(item('job-worker','job_settle',dict(job=n)));need(phase(n)=='settled' and t.ledger.state['accounts']['job-worker']['balance']==before+1000-3,'EARNED_SETTLEMENT')
 t.refuse('no duplicate earned settlement',lambda:t.ledger.prepare_block([item('job-worker','job_settle',dict(job=n))]))
 outcomes.append(dict(job=n,payment=1000,refund=0,approval_to_settlement_blocks=t.ledger.height-ap))
 d=commission('earned-invalid',700);n=d['job'];rv=submit_review(d,codec.digest('wrong-evidence',n))
 t.refuse('approved assertion cannot override objective mismatch',lambda:t.ledger.prepare_block([item('job-reviewer','job_review',rv)]))
 rv['approve']=False;t.submit(item('job-reviewer','job_review',rv));advance(d['expires'])
 before=t.ledger.state['accounts']['job-sponsor']['balance'];t.submit(item('job-sponsor','job_refund',dict(job=n)));need(phase(n)=='refunded' and t.ledger.state['accounts']['job-sponsor']['balance']==before+700-3,'UNQUALIFIED_REFUND')
 outcomes.append(dict(job=n,payment=0,refund=700))
 d=commission('earned-disputed',900);n=d['job'];rv=submit_review(d,expected_evidence(n))
 t.submit(item('job-reviewer','job_review',rv));t.submit(item('job-sponsor','job_dispute',dict(job=n,challenge=codec.digest('challenge',n))))
 t.refuse('disputed escrow cannot pay',lambda:t.ledger.prepare_block([item('job-worker','job_settle',dict(job=n))]))
 rv['verdict']=codec.digest('fresh-arbiter',n);t.submit(item('job-arbiter','job_review',rv))
 advance(d['expires'])
 before=t.ledger.state['accounts']['job-worker']['balance'];t.submit(item('job-worker','job_settle',dict(job=n)));need(phase(n)=='settled' and t.ledger.state['accounts']['job-worker']['balance']==before+900-3,'ARBITRATED_PAYMENT')
 outcomes.append(dict(job=n,payment=900,refund=0))
 d=commission('earned-reviewer-absent',400);n=d['job'];rv=submit_review(d,expected_evidence(n));advance(d['expires'])
 t.refuse('unverified protected claim cannot settle',lambda:t.ledger.prepare_block([item('job-worker','job_settle',dict(job=n))]))
 t.refuse('submitted objective evidence cannot be erased by expiry refund',lambda:t.ledger.prepare_block([item('job-sponsor','job_refund',dict(job=n))]))
 need(phase(n)=='submitted' and t.ledger.state['compute']['jobs'][n]['escrow']==400,'PRESERVE_DISPUTABLE_CLAIM')
 outcomes.append(dict(job=n,payment=0,refund=0,held=400,disposition='HOLD independent reviewer restoration/appeal'))
 state=t.ledger.state;need(sum(a['balance'] for a in state['accounts'].values())+native.locked_supply(state)==10**18,'CONSERVATION')
 t.replay()
 result=dict(scope='signed R3.18 opt-in objective fixture Job repair, not production authority or external useful service',origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,outcomes=outcomes,refusals=t.failures,conserved_supply_atoms=10**18)
 (root/'summary.json').write_bytes(codec.canonical(result));print('PROTECTED_JOB_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
