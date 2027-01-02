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
PREFIX='SOVEREIGN-R318-LOCAL-REISSUE-TEST-'
PROOF=b'R318/reissue/checkpoint-possession/1\0'
TERMS=dict(schema='R318-unused-grant-capacity-reissue/1',scope='ordinary lawful reissue releases provably unused predecessor grant capacity only; earned and paid amounts remain charged to the exact prior mandate; no funding or new authority created',financial=False,common_admin=True)
def pin():return sha256(codec.canonical([predecessor_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()
class ReissueLedger(MembershipLab):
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

        pd['releasedUnused']=[]
    def _apply(self,state,item,height):
        b=item.get('body',{});a=b.get('action')
        if a!='reissue':return super()._apply(state,item,height)
        pd=state['operating'];d=b['data'];old=pd['grants'][d['previous']];base=pd['mandates'][d['mandate']]
        m.require(b['phase']=='ordinary' and old['route']=='ordinary' and old['active'] and not old.get('renewed') and old['terms']['mandate']==d['mandate'] and m.live_grant(pd,old,height),'LIVE_ORDINARY_GRANT_REQUIRED')
        unused=old['terms']['cap']-old['used'];before=base['committed'];earned=old['used']
        m.require(0<=unused<=before and earned>=0,'UNUSED_CAPACITY')
        claims={k:deepcopy(c) for k,c in pd['claims'].items() if c['order']['id']==d['previous']}
        # The exact entire used amount (paid AND still owed) remains charged.
        m.require(sum(c['order']['amount']+c['order']['fee'] for c in claims.values())==earned,'EARNED_COMMITMENT_MISMATCH')
        base['committed']-=unused
        super()._apply(state,item,height)
        m.require(base['committed']==before-unused+d['cap'] and base['committed']<=base['terms']['ceiling'],'MANDATE_REISSUE_ACCOUNTING')
        m.require(all(pd['claims'][k]==v for k,v in claims.items()),'EARNED_CLAIM_CHANGED')
        m.require(not old['active'] and old['renewed']==d['id'],'PREDECESSOR_RETIRED')
        pd['releasedUnused'].append(dict(height=height,mandate=d['mandate'],previous=d['previous'],successor=d['id'],released=unused,earned_retained=earned,committed=base['committed']))
class ReissueBound(ReissueLedger):
    def __init__(self,genesis,crypto=None):
        L._object(genesis,{'envelope','edition','origin','validator_membership'})
        need(genesis['validator_membership']==genesis['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)
class ReissueTrial(GrowthTrial):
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
        self.ledger=ReissueLedger(env,self.origin,edition,self.crypto)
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
        l=ReissueBound(self.bound)
        for h in range(1,self.ledger.height+1):
            r=e.read(self.root/str(h));receipt=l.commit(r['block'])
            need(receipt==r['receipt'] and l.state==r['state'],'REPLAY_DIVERGENCE')
        need(l.tip==self.ledger.tip and l.state==self.ledger.state,'REPLAY_TIP');return l

def main(root,source,baseline):
 t=(CenturyTrial if baseline else ReissueTrial)(root,e.manifest(source));t.utc=utc(2027);(root/'bound.json').write_bytes(codec.canonical(t.bound))
 for i in range(1,5):e.add(t,i,ready=(i==4))
 g=e.terms('first-grant','security',until=t.ledger.height+25,independent=True)
 t.do('mandate',e.mandate(g,until=t.ledger.height+75,ceiling=327))
 t.do('authorize',g);t.do('earn',e.order(g,'earlier'))
 old=deepcopy(t.pd['claims']['earlier']);m0=t.pd['mandates'][g['mandate']]['committed'];need(m0==218 and t.pd['grants'][g['id']]['used']==109,'ORIGINAL_COMMITMENT')
 later=dict(g,id='second-grant',previous=g['id'],until=g['until']+20)
 if baseline:
  t.no('double reserving unused predecessor capacity rejects otherwise within mandate','reissue',later,reason='MANDATE_SCOPE')
  t.do('settle',m.next_effect(t.pd['claims']['earlier']))
 else:
  t.no('altered recipient refuses reissue','reissue',dict(later,recipient='other'))
  t.no('expanded cap refuses reissue','reissue',dict(later,cap=219))
  t.do('reissue',later)
  need(t.pd['claims']['earlier']==old and t.pd['mandates'][g['mandate']]['committed']==327,'EARNED_AND_UNUSED')
  t.no('predecessor cannot earn again','earn',e.order(g,'revived'))
  t.no('same grant cannot reissue twice','reissue',dict(later,id='third-grant',until=later['until']+1))
  t.do('earn',e.order(later,'later-one'));t.do('earn',e.order(later,'later-two'))
  t.no('new earned liability cannot exceed exact funded cap','earn',e.order(later,'excess'))
  t.do('discharge',m.next_effect(t.pd['claims']['earlier']))
  t.do('settle',m.next_effect(t.pd['claims']['later-one']))
  t.do('settle',m.next_effect(t.pd['claims']['later-two']))
  need(t.pd['mandates'][g['mandate']]['committed']==327 and all(c['status']=='paid' for c in t.pd['claims'].values()),'NO_LIABILITY_OVERSPEND')
 s=t.ledger.state;need(sum(a['balance'] for a in s['accounts'].values())+native.locked_supply(s)==10**18,'CONSERVATION')
 t.replay()
 result=dict(scope='R3.18 signed common-admin unused standing grant rollover '+('baseline' if baseline else 'candidate'),height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,baseline=baseline,claims=t.pd['claims'],releases=t.pd.get('releasedUnused',[]),refusals=t.failures,total_supply_atoms=10**18)
 (root/'summary.json').write_bytes(codec.canonical(result));print('REISSUE_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);p.add_argument('--baseline',action='store_true');a=p.parse_args();main(a.root,a.source,a.baseline)
