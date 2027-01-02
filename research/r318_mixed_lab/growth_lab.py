"""Disposable R3.18 Class-C ordinary voluntary validator handoff only.
No authority outside this specifically source-bound laboratory. No founding B,
emergency removal, independent field qualification, or operational admission.
"""
import argparse, hashlib, json, multiprocessing as mp, os, secrets, re
from copy import deepcopy
from hashlib import sha256
from multiprocessing.connection import Listener, Client
from pathlib import Path
from time import monotonic
from uuid import uuid4
from cryptogenesis import codec, crypto, ledger as L, wallet
from cryptogenesis.node import Store
from research.operational_sovereignty.engine import model as m, exercise as e
from mixed_r318 import Trial, genesis_for
from transport_lab import need, SEATS, WITNESSES, NetworkTrial
import composed_lab as c
from composed_lab import claim, roster_pin, verify_checkpoint, CHECKPOINT, FRESHNESS, nonce_valid

from membership_lab import MembershipLab, MembershipTrial, pin as predecessor_pin
from century_lab import CenturyTrial, utc
from sovereign_compute import native

PREFIX='SOVEREIGN-R318-LOCAL-GROWTH-TEST-'
PROOF=b'R318/growth/checkpoint-possession/1\0'
TERMS=dict(schema='R318-ordinary-additive-membership-lab/1',class_='C',
    scope='ordinary-additive-native-membership-and-voluntary-replacement-no-payee-change',
    authority='founder+governor-threshold+disinterested-reviewer-threshold+affected-operator+entrant-consent-and-possession+predecessor-native-quorum',
    evidence='synthetic-fixture-common-administrator-not-field-qualified',
    founding=False,financial=False,native_asset='TEST-9-decimals',
    engineering_bound='existing native direct component research ceiling, not a population limit')
def pin():
    return sha256(codec.canonical([predecessor_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()

FACTS=dict(grounds='additive-admission',incomingConsent=True,qualification='local-native-replay-and-vote-fixture',
    custody='local-common-administrator-fixture',funding='existing-disposable-lab-no-compensation',duty='native-certification',
    term='disposable-origin-until-lawful-retirement',exit='ordinary-lawful-retirement',renewal='ordinary-approval',
    alternates='predecessor-native-quorum',notice='exact-proposal-disclosed-to-affected-holders',
    rights='unchanged-no-payee-or-property-transfer',control='common-lab-administration',
    challenge='no-unresolved-objection-in-fixture',failure='hold-without-predecessor-quorum')

class GrowthLedger(MembershipLab):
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

    @property
    def validator_roster_limit(self):
        # A distinct Genesis, independently source-bound instrument. The old
        # TEST-0 capacity switch remains unchanged. Reuse the existing native
        # direct component limit until a managed committee profile is admitted.
        return L.COMPONENT_TEST_LIMIT

    def growth_proposal(self,data,utc):
        L._object(data,{'incoming','policy','facts'})
        pd=self._state['operating'];height=self.height+1
        L._integer(utc,pd['clock'])
        m.require(m.state_phase(pd,height)=='ordinary' and not pd['frozen'],'ORDINARY_AUTHORITY_REQUIRED')
        m.require(pd['first'] is not None and pd['retired'] is not None,'FOUNDING_NOT_RETIRED')
        inc=L._identifier(data['incoming'])
        m.require(inc!='incoming' and not inc.startswith('next-') and inc not in pd['roles'] and inc not in pd['seats']
                  and inc not in pd['checkpoints'] and not re.fullmatch(r'gov[1-9][0-9]*',inc),'PROTECTED_ROLE_IDENTITY')
        m.require(data['facts']==FACTS,'UNSUPPORTED_MEMBERSHIP_EVIDENCE')
        m.require('validator_payees' not in self._state,'PAYEE_TRANSITION_OUTSIDE_SCOPE')
        L.Ledger._governance_policy(self,self._state,'add_validator',dict(incoming=inc,policy=data['policy'],parent=self.tip))
        gov=sorted(pd['seats']);reviewers=sorted(m.bodies(pd)['review'])
        gt=2*len(gov)//3+1;rt=max(2*len(reviewers)//3+1,pd.get('reviewRepair',{}).get('threshold',0))
        excluded=sorted(set(m.TERMS['conflicts'])|set(pd['absent'])|set(m.reviewers.unavailable(pd)))
        m.require(len(set(gov)-set(excluded))>=gt and len(set(reviewers)-set(excluded))>=rt,'ELIGIBLE_QUORUM_UNAVAILABLE')
        return dict(kind='isolated-operating',origin=self.chain_id,network=self.profile,edition=self.edition,
            revision=pd['revision'],parent=self.tip,height=height,through=height,utc=utc,action='validatorjoin',phase='ordinary',
            epoch=pd['epoch'],roster=pd['roster'],data=deepcopy(data),admission=dict(roles=['founder','operator','incoming'],
                thresholds=dict(governors=gt,review=rt),excluded=excluded,governorRoster=gov,reviewerRoster=reviewers,
                validatorRoster=sorted(self._state['validators']),validatorEpoch=self._state['epoch'],scope=TERMS['schema']),
            evidence=m.policy_digest('validatorjoin',data,pd['coverage'],pd['epoch']))

    def proposal(self,action,data,utc):
        if action=='validatorjoin':return self.growth_proposal(data,utc)
        return super().proposal(action,data,utc)

    def _apply(self,state,item,height):
        b=item.get('body',{})
        if b.get('action')!='validatorjoin':
            return super()._apply(state,item,height)
        L._object(item,{'body','signatures'})
        data=b['data'];sigs=item['signatures'];inc=data['incoming'];pd=state['operating']
        m.require(codec.canonical(b)==codec.canonical(self.growth_proposal(data,b['utc'])),'STALE_MEMBERSHIP_DECISION')
        facts=b['admission'];m.require(set(sigs).isdisjoint(facts['excluded']),'CONFLICT_OR_INELIGIBLE')
        self._fresh(pd,data['policy'],1)
        self._check(state,b,sigs,facts,data['policy'])
        previous=deepcopy(state['accounts'])
        state['validators'][inc]=deepcopy(data['policy'])
        state['governance_nonce']+=1;state['epoch']+=1;pd['epoch']+=1
        pd['clock']=b['utc'];m.check_case_clocks(pd,pd['clock']);m.reviewers.advance_clock(pd,pd['clock'])
        for ref,entry in pd['effects'].items():
            if entry['height']==height-1:pd['effectReceipts'][ref]=b['parent']
        for grant in pd['grants'].values():
            if not m.retained(pd,grant,height):grant['active']=False
        pd['membershipHistory'].append(dict(height=height,parent=b['parent'],decision=codec.digest('validator-growth-decision',b),incoming=inc,approved=sorted(sigs)))
        m.require(state['accounts']==previous,'MEMBERSHIP_MUTATED_PROPERTY')

class GrowthBound(GrowthLedger):
    def __init__(self,genesis,crypto=None):
        L._object(genesis,{'envelope','edition','origin','validator_membership'})
        need(genesis['validator_membership']==genesis['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)

class GrowthTrial(CenturyTrial):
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
        self.ledger=GrowthLedger(env,self.origin,edition,self.crypto)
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
    def join(self,data,omit=()):
        b=self.ledger.growth_proposal(data,self.utc)
        names=['founder','operator','incoming']+list(n for n in b['admission']['governorRoster'] if n not in b['admission']['excluded'])[:b['admission']['thresholds']['governors']]+list(n for n in b['admission']['reviewerRoster'] if n not in b['admission']['excluded'])[:b['admission']['thresholds']['review']]
        sigs={n:wallet.sign_message(self.crypto,self.keys[data['incoming'] if n=='incoming' else n],m.message(n,b)) for n in set(names).difference(omit)}
        return dict(body=b,signatures=sigs)

    def replay(self):
        l=GrowthBound(self.bound)
        for h in range(1,self.ledger.height+1):
            record=e.read(self.root/str(h));receipt=l.commit(record['block'])
            need(l.state==record['state'] and receipt==record['receipt'],'REPLAY_DIVERGENCE')
        need(l.state==self.ledger.state and l.tip==self.ledger.tip,'REPLAY_TIP')
        return l

def main(root,source):
    t=GrowthTrial(root,e.manifest(source));t.utc=utc(2027)
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    t.do('owner',dict(ref='growth-fund',recipient='provider',amount=10000000,fee=9))
    for name in ('growthvisitor','growthagent'):
        pol=t.new(name);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=1000000,fee=14,policy=pol)),name))
    early=dict(incoming='v5',policy=t.new('v5'),facts=FACTS)
    t.refuse('no founding additive shortcut',lambda:t.join(early))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    t.submit(t.add_native(t.ledger.transaction('transfer','growthvisitor',dict(to='growthagent',amount=888,fee=9))))
    original=t.ledger.tip
    for i in range(5,8):
        name='v'+str(i);data=early if i==5 else dict(incoming=name,policy=t.new(name),facts=FACTS)
        for signer in ('incoming','founder','operator'):
            t.refuse('missing '+signer,lambda:t.ledger.prepare_block([t.join(data,(signer,))]))
        prev=t.ledger.state['accounts'];prior=t.ledger.quorum
        t.submit(t.join(data),interrupt=True)
        need(prev==t.ledger.state['accounts'] and t.ledger.validator_count==i,'EXPANSION_OR_PROPERTY')
        new=t.ledger.quorum
        body=t.ledger.prepare_block([t.item('observe')])
        cert={n:wallet.sign_message(t.crypto,t.keys[n],t.ledger.finality_message(body)) for n in sorted(t.ledger.state['validators'])[:prior]}
        if prior<new:t.refuse('predecessor quorum cannot certify successor block',lambda:t.ledger.commit(dict(body=body,certificate=cert)))
        t.submit(t.add_native(t.ledger.transaction('transfer','growthagent',dict(to='growthvisitor',amount=i,fee=9))))
        print('GROWTH',i,'QUORUM',new,'HEIGHT',t.ledger.height,flush=True)
    t.replay()
    need(t.ledger.state['operating']['first']==t.ledger.state['operating']['retired']==7,'FOUNDING_RETIREMENT')
    result=dict(scope='direct native signed local R3.18 additive Class-C experimental authority; synthetic common administration; no field parity',
        origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,original_payment=original,validators=t.ledger.validator_count,
        quorum=t.ledger.quorum,refusals=t.failures,events=t.events,supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
    (root/'summary.json').write_bytes(codec.canonical(result))
    print('GROWTH_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
