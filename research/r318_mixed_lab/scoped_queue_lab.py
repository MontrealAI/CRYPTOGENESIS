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
from century_lab import utc,CenturyTrial
from sovereign_compute import native
PREFIX='SOVEREIGN-R318-LOCAL-SCOPED-QUEUE-TEST-'
PROOF=b'R318/scoped-queue/checkpoint-possession/1\0'
TERMS=dict(schema='R318-scoped-independent-claim-queue/1',scope='only a still-valid independently authorized earned claim may bypass a specifically unavailable or held earlier settlement, while fully reserving the earlier obligation and retaining its queue order',financial=False,common_admin=True)
def pin():return sha256(codec.canonical([predecessor_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()
class ScopedQueueLedger(MembershipLab):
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

        pd['queueBypasses']=[]
    def _apply(self,state,item,height):
        b=item.get('body',{});a=b.get('action')
        if a!='settle':return super()._apply(state,item,height)
        d=b['data'];pd=state['operating'];c=pd['claims'][d['claim']];payer=c['payer'];queue=pd['queue'][payer]
        if not queue or queue[0]==d['claim']:return super()._apply(state,item,height)
        g=pd['grants'][c['order']['id']];ref=d['claim']
        m.require(ref in queue and c['status']=='due' and g['terms']['independence'] and m.live_grant(pd,g,height),'INDEPENDENT_LIVE_CLAIM_REQUIRED')
        # Only certified unpayable predecessors may be passed; no discretionary selection of a later eligible claim.
        original=list(queue);skipped=original[:original.index(ref)]
        originals={n:deepcopy(pd['claims'][n]) for n in skipped}
        m.require(m.coverage(pd,payer)<=state['accounts'][payer]['balance'],'RESERVED_LIABILITIES')
        for n in skipped:
            prior=pd['claims'][n];pg=pd['grants'][prior['order']['id']]
            m.require(prior['status']=='due' and (not m.live_grant(pd,pg,height) or m.effect_held(pd,m.next_effect(prior)['effect'])),'PRIOR_CLAIM_STILL_SETTLEABLE')
        # Reuse every predecessor admission, objection, exact effect, custody, signature and actual balance check.
        # Only adjust the staged queue ordering for that one exact effect; restore priority afterwards.
        pd['queue'][payer]=[ref]+[n for n in original if n!=ref]
        super()._apply(state,item,height)
        after=pd['queue'][payer];pd['queue'][payer]=[n for n in original if n in after]
        m.require(all(pd['claims'][n]==originals[n] for n in skipped),'EARLIER_LIABILITY_CHANGED')
        m.require(pd['queue'][payer]==[n for n in original if pd['claims'][n]['status']=='due'],'ORDER_CHANGED')
        m.require(m.coverage(pd,payer)<=state['accounts'][payer]['balance'],'RESERVED_LIABILITIES')
        pd['queueBypasses'].append(dict(height=height,ref=ref,skipped=skipped,payer=payer,reservations=[pd['claims'][n]['reservation'] for n in skipped]))
class ScopedQueueBound(ScopedQueueLedger):
    def __init__(self,genesis,crypto=None):
        L._object(genesis,{'envelope','edition','origin','validator_membership'})
        need(genesis['validator_membership']==genesis['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)
class ScopedQueueTrial(GrowthTrial):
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
        self.ledger=ScopedQueueLedger(env,self.origin,edition,self.crypto)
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
        l=ScopedQueueBound(self.bound)
        for h in range(1,self.ledger.height+1):
            r=e.read(self.root/str(h));receipt=l.commit(r['block'])
            need(receipt==r['receipt'] and l.state==r['state'],'REPLAY_DIVERGENCE')
        need(l.tip==self.ledger.tip and l.state==self.ledger.state,'REPLAY_TIP');return l

def main(root,source,baseline):
 t=(CenturyTrial if baseline else ScopedQueueTrial)(root,e.manifest(source));t.utc=utc(2027)
 (root/'bound.json').write_bytes(codec.canonical(t.bound))
 for i in range(1,5):e.add(t,i,ready=(i==4))
 def earned(tag,ind):
  g=e.terms('grant-'+tag,'security',until=t.ledger.height+40,independent=ind)
  t.do('mandate',e.mandate(g,until=t.ledger.height+45,ceiling=436));t.do('authorize',g)
  t.do('earn',e.order(g,tag));return g
 def due(n):return m.next_effect(t.pd['claims'][n])
 def refuse(label,n):
  before=t.ledger.state;t.refuse(label,lambda:t.ledger.prepare_block([t.item('settle',due(n))]));need(t.ledger.state==before,'FAILED_SETTLEMENT_CHANGED_STATE')
 a=earned('earlier',False);b=earned('later',True)
 refuse('earlier still settleable; cannot bypass', 'later')
 t.do('revoke',dict(id=a['id']))
 prev=deepcopy(t.pd['claims']['earlier'])
 before=t.ledger.state['accounts']['security']['balance']
 if baseline:
  refuse('revoked earlier claim prevents separate later settlement','later')
  t.do('discharge',due('earlier'));t.do('settle',due('later'))
 else:
  # Earlier already earned but its discretionary mandate is revoked; later exact standing authority survives.
  t.do('loss',dict(seats=['gov1','gov2']))
  t.do('settle',due('later'))
  need(t.pd['claims']['earlier']==prev and t.pd['queue']['security']==['earlier'],'EARLIER_CLAIM_PRESERVED')
  need(t.ledger.state['accounts']['security']['balance']==before-109,'EXACT_LATER_DEBIT')
  t.refuse('no repeat later effect',lambda:t.ledger.prepare_block([t.item('settle',dict(claim='later',**{k:v for k,v in t.pd['effects'][t.pd['claims']['later']['settled'][0]]['terms'].items() if k!='claim'}))]))
  t.do('return',dict(seats=['gov1','gov2']))
  t.do('discharge',due('earlier'))
 need(t.pd['claims']['earlier']['status']==t.pd['claims']['later']['status']=='paid','FINAL_PAYMENT')
 need(not t.pd['queue']['security'] and t.ledger.state['accounts']['security']['balance']==before-218,'TWO_PAYMENTS')
 need(sum(a['balance'] for a in t.ledger.state['accounts'].values())+native.locked_supply(t.ledger.state)==10**18,'CONSERVATION')
 t.replay()
 result=dict(scope='R3.18 signed common-admin scoped same-reserve claim queue '+('baseline' if baseline else 'candidate'),height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,baseline=baseline,claims={k:t.pd['claims'][k] for k in ('earlier','later')},queueBypasses=t.pd.get('queueBypasses',[]),refusals=t.failures,total_supply_atoms=10**18)
 (root/'summary.json').write_bytes(codec.canonical(result));print('SCOPED_QUEUE_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);p.add_argument('--baseline',action='store_true');a=p.parse_args();main(a.root,a.source,a.baseline)
