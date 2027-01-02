"""Integrated registry, scoped grants and protected Job trial. Local TEST only, common administration."""
import argparse, hashlib, json, multiprocessing as mp, re, secrets, time
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import monotonic
from uuid import uuid4
from cryptogenesis import codec, crypto, ledger as L, wallet
from cryptogenesis import validator_registry as vr
from cryptogenesis import validator_registry_governance as vgov
from research.operational_sovereignty.engine import exercise as e,model as m
from mixed_r318 import genesis_for
from membership_lab import MembershipLab,pin as predecessor_pin
from growth_lab import GrowthLedger,GrowthTrial
from protected_job_lab import ProtectedJobLedger,expected_evidence,spec_for
from scoped_queue_lab import ScopedQueueLedger
from unused_capacity_lab import ReissueLedger
from transport_lab import need,SEATS,WITNESSES
from composed_lab import roster_pin
from century_lab import utc
from sovereign_compute import native

PREFIX='SOVEREIGN-R318-LOCAL-INTEGRATED-ECONOMIC-REGISTRY-TEST-'
PROOF=b'R318/integrated-economic-registry/checkpoint-possession/1\0'
TERMS=dict(schema='R318-integrated-economic-registry-lab/1',class_='C',scope='distinct eligible registry; relay openings; protected native opted-in Job; scoped queue and unused grant release',
authority='founder+governor-threshold+disinterested-review-threshold+operator; entrant possession; predecessor certificates; all enrolled entropy contributors sign commitments; verified openings freely relayable under ordinary authorized decision',
evidence='synthetic-fixture-common-administrator-not-field-qualified',founding=False,financial=False,native_asset='TEST-9-decimals',
engineering_bound='existing native component test limit; not population cap',rotation='no redraw or registry edit during pending election',wire_policy='predecessor roster all-signature envelope size reserved, native hard envelope unchanged',compensation='no-payee-or-property-change')
ACTIONS=('registry_admit','registry_commit','registry_reveal','registry_rotate')
def pin():
    return sha256(codec.canonical([predecessor_pin(),*[sha256((Path(__file__).parent/n).read_bytes()).hexdigest() for n in ('registry_committee_relay_lab.py','protected_job_lab.py','scoped_queue_lab.py','unused_capacity_lab.py')],sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()
def record_for(name,policy):
    # Only laboratory evidence commitments. No assertion these are independent real operators.
    evidence={f:codec.digest('r318-registry-fixture-'+f,name) for f in ('eligibility','custody','fault_domain','transport')}
    return vgov.member_record(name,policy,codec.digest('r318-registry-fixture-operator',name),evidence,'fees')
def commitment(chain,parent,epoch,who,reveal):
    return sha256(b'R318/committee-contribution/1\0'+codec.canonical([chain,parent,epoch,who,reveal])).hexdigest()
def seed_of(chain,parent,epoch,reveals):
    return sha256(b'R318/committee-seed/1\0'+codec.canonical([chain,parent,epoch,reveals])).hexdigest()

class RegistryLedger(ProtectedJobLedger,ScopedQueueLedger,ReissueLedger):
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

        reg=vr.ValidatorRegistry(); rows={}
        for name,policy in sorted(g['validators'].items()):
            record=record_for(name,policy);reg=reg.add(record);rows[name]=dict(policy=deepcopy(policy),member=record)
        pd['registry_control']=dict(summary=reg.summary,rows=rows,epoch=0,pending=None,latest=None)
        pd['protected_jobs']={}
        pd['queueBypasses']=[]
        pd['releasedUnused']=[]

    @property
    def block_body_budget(self):
        # A structural native bound, not an arbitrary new cap: preserve the
        # entire canonical full-roster certificate plus envelope. Signature
        # lengths and JSON serialization are exact, not estimated.
        # Native _wire(block), _preview and _quorum are unchanged.
        dummy={name:{alg:'A'*(4*((crypto.ALGORITHMS[alg].signature_bytes+2)//3))
                     for alg in policy['keys']} for name,policy in self._state['validators'].items()}
        overhead=len(codec.canonical({'body':{},'certificate':dummy}))-2
        return min(L.MAX_BLOCK_BODY_BYTES,codec.MAX_BYTES-overhead)

    def registry_proposal(self,action,data,utc):
        pd=self._state['operating']; reg=pd['registry_control']; rows=reg['rows']; h=self.height+1
        L._integer(utc,pd['clock'])
        m.require(m.state_phase(pd,h)=='ordinary' and not pd['frozen'] and pd['first'] is not None and pd['retired'] is not None,'ORDINARY_AUTHORITY_REQUIRED')
        gov=sorted(pd['seats']);reviews=sorted(m.bodies(pd)['review'])
        gt=2*len(gov)//3+1;rt=max(2*len(reviews)//3+1,pd.get('reviewRepair',{}).get('threshold',0))
        excluded=sorted(set(m.TERMS['conflicts'])|set(pd['absent'])|set(m.reviewers.unavailable(pd)))
        m.require(len(set(gov)-set(excluded))>=gt and len(set(reviews)-set(excluded))>=rt,'ELIGIBLE_QUORUM_UNAVAILABLE')
        required=['founder','operator']
        eligible=[];successor_q=0
        pending=reg['pending']; epoch=reg['epoch']+1
        if action=='registry_admit':
            L._object(data,{'role','policy','member','prior','proof'})
            name=L._identifier(data['role']);m.require(pending is None,'DRAW_PENDING')
            m.require(name not in set(rows)|set(self._state['accounts'])|set(pd['roles'])|set(pd['seats'])|set(pd['checkpoints'])|set(self._state['retired_validators']) and name not in ('incoming','governance') and not name.startswith('next-') and not re.fullmatch(r'gov[1-9][0-9]*',name),'PROTECTED_OR_DUPLICATE_ROLE')
            m.require(data['prior']==reg['summary'] and data['member']==record_for(name,data['policy']),'REGISTRY_EVIDENCE_MISMATCH')
            self._fresh(deepcopy(pd),data['policy'],1)
            try:vr.update_commitment(reg['summary'],data['proof'],role=name,previous=None,record=data['member'])
            except ValueError as exc:raise L.LedgerError(str(exc)) from None
            required.append(name)
        elif action=='registry_commit':
            L._object(data,{'epoch','size','registry','commitments','sizing_evidence'})
            m.require(pending is None and data['epoch']==epoch and data['registry']==reg['summary'],'DRAW_ALREADY_PENDING_OR_STALE')
            L._integer(data['size'],4,min(reg['summary']['count'],self.validator_roster_limit,vr.MAX_COMMITTEE_SIZE))
            L._object(data['commitments'],set(WITNESSES));m.require(all(re.fullmatch(r'[0-9a-f]{64}',v or '') for v in data['commitments'].values()),'BAD_CONTRIBUTION_COMMITMENT')
            m.require(vr.PIN.fullmatch(data['sizing_evidence']) is not None,'SIZING_EVIDENCE_REQUIRED')
            required+=list(WITNESSES)
        elif action=='registry_reveal':
            L._object(data,{'epoch','reveals'})
            m.require(pending is not None and pending['seed'] is None and data['epoch']==epoch,'NO_PENDING_REVEAL')
            L._object(data['reveals'],set(WITNESSES));m.require(all(re.fullmatch(r'[0-9a-f]{64}',v or '') for v in data['reveals'].values()),'BAD_REVEAL')
            for who,reveal in data['reveals'].items():
                m.require(commitment(self.chain_id,pending['parent'],epoch,who,reveal)==pending['commitments'][who],'REVEAL_MISMATCH')
            # Existing certified commitments authenticate openings. Requiring
            # their contributors to sign again adds a discretionary veto.
            # Ordinary institutional authority and predecessor finality remain.
        elif action=='registry_rotate':
            L._object(data,{'epoch','proofs'})
            m.require(pending is not None and pending['seed'] is not None and pending['registry']==reg['summary'] and data['epoch']==epoch,'NO_CERTIFIED_DRAW')
            try:chosen=vr.verify_committee(reg['summary'],data['proofs'],size=pending['size'],chain_id=self.chain_id,parent=pending['parent'],policy=pin_for_draw(),epoch=epoch,seed=pending['seed'],minimum_domains=4)
            except ValueError as exc:raise L.LedgerError(str(exc)) from None
            eligible=sorted(r['role'] for r in chosen)
            m.require(all(r==rows[r['role']]['member'] for r in chosen),'UNREGISTERED_OR_ALTERED_MEMBER')
            required+=sorted(set(eligible)-set(self._state['validators']))
            successor_q=2*len(eligible)//3+1
        else:raise L.LedgerError('REGISTRY_ACTION')
        return dict(kind='isolated-operating',origin=self.chain_id,network=self.profile,edition=self.edition,
            revision=pd['revision'],parent=self.tip,height=h,through=h,utc=utc,action=action,phase='ordinary',epoch=pd['epoch'],roster=pd['roster'],
            data=deepcopy(data),admission=dict(roles=sorted(set(required)),thresholds=dict(governors=gt,review=rt),excluded=excluded,
               governorRoster=gov,reviewerRoster=reviews,validatorRoster=sorted(self._state['validators']),
               successor=eligible,successor_quorum=successor_q,scope=TERMS['schema']),
            evidence=m.policy_digest(action,data,pd['coverage'],pd['epoch']))
    def proposal(self,action,data,utc):
        if action in ACTIONS:return self.registry_proposal(action,data,utc)
        if action in ('validatorjoin','validatorhandoff'):raise L.LedgerError('BYPASS_REGISTRY_PROHIBITED')
        if action=='appoint':
            m.require(data['seat'] not in self._state['operating']['registry_control']['rows'],'REGISTRY_IDENTITY_RESERVED')
        return super().proposal(action,data,utc)
    def signed_registry(self,state,b,sigs):
        pd=state['operating'];r=pd['registry_control'];facts=b['admission']
        signers=set(L._object(sigs));required=set(facts['roles']);gov=set(facts['governorRoster']);review=set(facts['reviewerRoster']);succ=set(facts['successor'])
        m.require(required<=signers<=required|gov|review|succ and signers.isdisjoint(facts['excluded']),'MISSING_OR_UNEXPECTED_CAPACITY')
        m.require(len(signers&gov)>=facts['thresholds']['governors'] and len(signers&review)>=facts['thresholds']['review'] and len(signers&succ)>=facts['successor_quorum'],'QUORUM_MISSING')
        policies={**pd['roles'],**pd['seats'],**pd['checkpoints'],**{n:x['policy'] for n,x in r['rows'].items()}}
        if b['action']=='registry_admit':policies[b['data']['role']]=b['data']['policy']
        for name,sg in sigs.items():self._authorize(policies[name],sg,m.message(name,b),[],all_keys=True)
    def _apply(self,state,item,height):
        b=item.get('body',{});action=b.get('action')
        if action in ('validatorjoin','validatorhandoff'):raise L.LedgerError('BYPASS_REGISTRY_PROHIBITED')
        pd=state['operating'];r=pd['registry_control']
        if b.get('kind')=='sponsor_account':
            m.require(b['payload']['account'] not in r['rows'],'REGISTRY_IDENTITY_RESERVED')
        if action=='appoint':
            m.require(b['data']['seat'] not in r['rows'],'REGISTRY_IDENTITY_RESERVED')
        if action not in ACTIONS:return super()._apply(state,item,height)
        L._object(item,{'body','signatures'});data=b['data']
        m.require(codec.canonical(b)==codec.canonical(self.registry_proposal(action,data,b['utc'])),'STALE_REGISTRY_DECISION')
        self.signed_registry(state,b,item['signatures'])
        previous=deepcopy(state['accounts'])
        if action=='registry_admit':
            self._fresh(pd,data['policy'],1);r['rows'][data['role']]=dict(policy=deepcopy(data['policy']),member=deepcopy(data['member']))
            r['summary']=vr.update_commitment(r['summary'],data['proof'],role=data['role'],previous=None,record=data['member'])
        elif action=='registry_commit':
            r['pending']=dict(parent=b['parent'],epoch=data['epoch'],registry=data['registry'],size=data['size'],commitments=data['commitments'],seed=None,sizing_evidence=data['sizing_evidence'])
        elif action=='registry_reveal':
            p=r['pending'];p['seed']=seed_of(self.chain_id,p['parent'],p['epoch'],data['reveals'])
        else:
            p=r['pending'];new=b['admission']['successor']
            state['validators']={n:deepcopy(r['rows'][n]['policy']) for n in new}
            state['epoch']+=1;state['governance_nonce']+=1;pd['epoch']+=1;r['epoch']+=1
            r['latest']=deepcopy(p);r['pending']=None
        pd['clock']=b['utc'];m.check_case_clocks(pd,pd['clock']);m.reviewers.advance_clock(pd,pd['clock'])
        for ref,entry in pd['effects'].items():
            if entry['height']==height-1:pd['effectReceipts'][ref]=b['parent']
        for grant in pd['grants'].values():
            if not m.retained(pd,grant,height):grant['active']=False
        m.require(state['accounts']==previous,'REGISTRY_MUTATED_PROPERTY')

def pin_for_draw():return codec.digest('r318-committee-policy',dict(terms=TERMS,adapter=pin()))
class RegistryBound(RegistryLedger):
    def __init__(self,bound,crypto=None):
        L._object(bound,{'envelope','edition','origin','validator_membership'})
        need(bound['validator_membership']==bound['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(bound['envelope'],bound['origin'],bound['edition'],crypto)
class RegistryTrial(GrowthTrial):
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
        self.ledger=RegistryLedger(env,self.origin,edition,self.crypto)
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

    def registry_item(self,action,data,omit=()):
        b=self.ledger.proposal(action,data,self.utc);a=b['admission']
        names=set(a['roles']);names.update(n for n in a['governorRoster'] if n not in a['excluded']);names.update(n for n in a['reviewerRoster'] if n not in a['excluded'])
        # choose just enough independent role approvals, except explicit required roles.
        names=set(a['roles'])|set([n for n in a['governorRoster'] if n not in a['excluded']][:a['thresholds']['governors']])|set([n for n in a['reviewerRoster'] if n not in a['excluded']][:a['thresholds']['review']])
        for n in a['successor']:
            if len(names&set(a['successor']))>=a['successor_quorum']:break
            names.add(n)
        return dict(body=b,signatures=self.approve(b,sorted(names-set(omit))))
    def replay(self):
        l=RegistryBound(self.bound)
        for h in range(1,self.ledger.height+1):
            row=e.read(self.root/str(h));receipt=l.commit(row['block'])
            need(receipt==row['receipt'] and l.state==row['state'],'REPLAY_DIVERGENCE')
        need(l.tip==self.ledger.tip and l.state==self.ledger.state,'REPLAY_TIP');return l

def main(root,source):
    t=RegistryTrial(root,e.manifest(source));t.utc=utc(2027)
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    t.do('owner',dict(ref='integrated-fund',recipient='provider',amount=10000000,fee=9))
    for n in ('job-sponsor','job-worker','job-reviewer','job-arbiter'):
        policy=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000000,fee=14,policy=policy)),n))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    need(t.pd['first']==t.pd['retired']==9,'FOUNDING_RETIRED')
    def jobitem(who,a,d):return t.add_native(t.ledger.transaction('compute',who,dict(action=a,input=d)))
    # Reserve job funds and approve valid work before changing the native roster.
    d=dict(job='earned-integrated',worker='job-worker',reviewer='job-reviewer',arbiter='job-arbiter',amount=1000,expires=t.ledger.height+9)
    d['spec']=spec_for(d);n=d['job']
    t.submit(jobitem('job-sponsor','job_commission',d))
    ev=expected_evidence(n)
    t.submit(jobitem('job-worker','job_submit',dict(job=n,spec=d['spec'],evidence=ev)))
    t.submit(jobitem('job-reviewer','job_review',dict(job=n,spec=d['spec'],evidence=ev,verdict=codec.digest('review',n),approve=True)))
    approved=t.ledger.height
    t.refuse('approved amount cannot settle before challenge closes',lambda:t.ledger.prepare_block([jobitem('job-worker','job_settle',dict(job=n))]))
    oldjob=deepcopy(t.ledger.state['compute']['jobs'][n])
    reg=vr.ValidatorRegistry()
    for name,row in sorted(t.pd['registry_control']['rows'].items()):reg=reg.add(row['member'])
    for i in range(5,8):
        role=f'v{i}';p=t.new(role);data=dict(role=role,policy=p,member=record_for(role,p),prior=reg.summary,proof=reg.prove_role(role))
        t.submit(t.registry_item('registry_admit',data));reg=reg.add(data['member'])
    epoch=1;parent=t.ledger.tip;reveals={who:secrets.token_hex(32) for who in WITNESSES}
    data=dict(epoch=epoch,size=7,registry=reg.summary,commitments={who:commitment(t.origin,parent,epoch,who,v) for who,v in reveals.items()},sizing_evidence=codec.digest('integrated-test-conditional-sizing',[7,epoch]))
    t.submit(t.registry_item('registry_commit',data))
    unavailable={who:t.keys.pop(who) for who in WITNESSES}
    try:
        relay=t.registry_item('registry_reveal',dict(epoch=epoch,reveals=reveals))
        need(not set(relay['signatures'])&set(WITNESSES),'UNNECESSARY_ENTROPY_RELAY_SIGNATURE')
        t.submit(relay)
    finally:t.keys.update(unavailable)
    seed=seed_of(t.origin,parent,epoch,reveals)
    ranks=vr.committee_ordinals(reg.summary,7,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
    data=dict(epoch=epoch,proofs=[reg.prove(k) for k in ranks])
    t.submit(t.registry_item('registry_rotate',data),interrupt=True)
    rotate=t.ledger.height
    need(t.ledger.validator_count==7 and t.ledger.quorum==5 and oldjob==t.ledger.state['compute']['jobs'][n],'COMMITTEE_CHANGED_EARNED_ESCROW')
    while t.ledger.height<d['expires']:t.do('observe')
    t.refuse('sponsor cannot erase approved earnings after expiry',lambda:t.ledger.prepare_block([jobitem('job-sponsor','job_refund',dict(job=n))]))
    before=t.ledger.state['accounts']['job-worker']['balance']
    t.submit(jobitem('job-worker','job_settle',dict(job=n)),interrupt=True)
    payh=t.ledger.height
    need(t.ledger.state['compute']['jobs'][n]['status']=='settled' and t.ledger.state['accounts']['job-worker']['balance']==before+997,'EXACT_WORKER_SETTLEMENT')
    need(len(e.read(root/str(payh))['block']['certificate'])==5,'SUCCESSOR_QUORUM_PAYMENT')
    t.refuse('duplicate earned payment',lambda:t.ledger.prepare_block([jobitem('job-worker','job_settle',dict(job=n))]))
    # Both independent payment queue and exact unused-capacity release
    # remain usable under the same new committee and original Genesis.
    def earned(tag,ind):
        g=e.terms('grant-'+tag,'security',until=t.ledger.height+45,independent=ind)
        t.do('mandate',e.mandate(g,until=t.ledger.height+55,ceiling=436))
        t.do('authorize',g);t.do('earn',e.order(g,tag));return g
    def due(tag):return m.next_effect(t.pd['claims'][tag])
    earlier=earned('earlier',False);later=earned('later',True)
    t.refuse('cannot bypass payable predecessor',lambda:t.ledger.prepare_block([t.item('settle',due('later'))]))
    t.do('revoke',dict(id=earlier['id']));frozen=deepcopy(t.pd['claims']['earlier'])
    t.do('loss',dict(seats=['gov1','gov2']))
    t.do('settle',due('later'))
    need(t.pd['claims']['earlier']==frozen and t.pd['queue']['security']==['earlier'],'EARLIER_LIABILITY_CHANGED')
    t.do('return',dict(seats=['gov1','gov2']));t.do('discharge',due('earlier'))
    need(t.pd['claims']['earlier']['status']==t.pd['claims']['later']['status']=='paid','QUEUE_SETTLEMENT')
    g=e.terms('integrated-first-grant','security',until=t.ledger.height+25,independent=True)
    t.do('mandate',e.mandate(g,until=t.ledger.height+75,ceiling=327));t.do('authorize',g);t.do('earn',e.order(g,'retained'))
    old=deepcopy(t.pd['claims']['retained'])
    nextg=dict(g,id='integrated-second-grant',previous=g['id'],until=g['until']+20)
    t.no('no unauthorized reissue growth','reissue',dict(nextg,cap=219))
    t.do('reissue',nextg)
    need(t.pd['claims']['retained']==old and t.pd['mandates'][g['mandate']]['committed']==327,'REISSUE_OVERCHARGE')
    t.no('predecessor cannot earn again','earn',e.order(g,'revived'))
    t.do('earn',e.order(nextg,'new-one'));t.do('earn',e.order(nextg,'new-two'))
    t.no('new cap cannot be exceeded','earn',e.order(nextg,'excess'))
    t.do('discharge',due('retained'));t.do('settle',due('new-one'));t.do('settle',due('new-two'))
    need(all(x['status']=='paid' for x in t.pd['claims'].values()),'RETAINED_OBLIGATIONS')
    state=t.ledger.state;need(sum(a['balance'] for a in state['accounts'].values())+native.locked_supply(state)==10**18,'CONSERVATION')
    result=dict(scope='distinct source-pinned integrated common-admin local TEST; direct native quorum, not field or market evidence',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,approved_height=approved,rotation_height=rotate,job_payment_height=payh,job_payment=1000,queue=t.pd['queueBypasses'],unused_release=t.pd['releasedUnused'],claims_paid=len(t.pd['claims']),supply_atoms=10**18,refusals=t.failures)
    (root/'summary.json').write_bytes(codec.canonical(result));t.replay()
    print('INTEGRATED_ECONOMICS_REPLAY_PASS',t.ledger.height,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
