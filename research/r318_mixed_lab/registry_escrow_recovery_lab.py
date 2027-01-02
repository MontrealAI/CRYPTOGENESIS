"""Recoverable committed entropy research: hash-bound 2-of-3 Shamir shares; local TEST only, common admin."""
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
from transport_lab import need,SEATS,WITNESSES
from composed_lab import roster_pin
from century_lab import utc
from sovereign_compute import native

PREFIX='SOVEREIGN-R318-LOCAL-REGISTRY-ESCROW-TEST-'
PROOF=b'R318/registry/checkpoint-possession/1\0'
TERMS=dict(schema='R318-counted-registry-escrow-lab/1',class_='C',scope='eligible-registry-distinct-from-active-quorum',
authority='founder+governor-threshold+disinterested-review-threshold+operator; entrant possession; predecessor certificates; all contributors/custodians authenticate commitment and per-holder share hashes; ordinary decision opens directly or from precommitted threshold shares',
evidence='synthetic-fixture-common-administrator-not-field-qualified',founding=False,financial=False,native_asset='TEST-9-decimals',
engineering_bound='existing native component test limit; not population cap',rotation='no redraw or registry edit during pending election; only original opening, no substitute seed',wire_policy='predecessor roster all-signature envelope size reserved, native hard envelope unchanged',compensation='no-payee-or-property-change',
    escrow_scope='honest provisioned contributor absence; malformed committed share set may block rotation; no encrypted independent transport or verifiable sharing attested')
ACTIONS=('registry_admit','registry_commit','registry_reveal','registry_rotate')
def pin():
    return sha256(codec.canonical([predecessor_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()
def record_for(name,policy):
    # Only laboratory evidence commitments. No assertion these are independent real operators.
    evidence={f:codec.digest('r318-registry-fixture-'+f,name) for f in ('eligibility','custody','fault_domain','transport')}
    return vgov.member_record(name,policy,codec.digest('r318-registry-fixture-operator',name),evidence,'fees')
def commitment(chain,parent,epoch,who,reveal):
    return sha256(b'R318/committee-contribution/1\0'+codec.canonical([chain,parent,epoch,who,reveal])).hexdigest()
# Shamir degree one over a prime field. A single share hides an honest
# secret if the coefficient is uniform; no quantum-vulnerable VSS assumption.
# This fixture demonstrates opening recovery, not recipient confidentiality,
# dealer consistency proof or availability under two faults.
FIELD=(1<<521)-1
SHARE_INDEX={who:i+1 for i,who in enumerate(WITNESSES)}
def share_set(value):
    need(re.fullmatch(r'[0-9a-f]{64}',value) is not None,'INVALID_SECRET')
    x=int(value,16);a=secrets.randbelow(FIELD)
    return {who:format((x+a*i)%FIELD,'0132x') for who,i in SHARE_INDEX.items()}
def share_pin(chain,parent,epoch,contributor,holder,value):
    return sha256(b'R318/committee-share/1\0'+codec.canonical([chain,parent,epoch,contributor,holder,value])).hexdigest()
def recover_value(shares):
    m.require(type(shares) is dict and len(shares)==2 and set(shares)<=set(WITNESSES),'TWO_DISTINCT_ESCROW_SHARES_REQUIRED')
    m.require(all(isinstance(v,str) and re.fullmatch(r'[0-9a-f]{132}',v) and int(v,16)<FIELD for v in shares.values()),'BAD_SHARE_ENCODING')
    (a,y),(b,z)=[(SHARE_INDEX[k],int(v,16)) for k,v in sorted(shares.items())]
    secret=(y*b-z*a)*pow(b-a,-1,FIELD)%FIELD
    m.require(secret<1<<256,'INVALID_ESCROW_RECONSTRUCTION')
    return format(secret,'064x')
def resolve_openings(chain,pending,epoch,data):
    direct=data['direct'];recovered=data['recovered']
    m.require(type(direct) is dict and type(recovered) is dict and not set(direct)&set(recovered) and set(direct)|set(recovered)==set(WITNESSES),'REQUIRE_EXACT_CONTRIBUTOR_OPENINGS')
    m.require(all(isinstance(v,str) and re.fullmatch(r'[0-9a-f]{64}',v) for v in direct.values()),'BAD_DIRECT_OPENING')
    values=deepcopy(direct)
    for contributor,shares in recovered.items():
        value=recover_value(shares)
        for holder,share in shares.items():
            m.require(share_pin(chain,pending['parent'],epoch,contributor,holder,share)==pending['share_commitments'][contributor][holder],'ESCROW_SHARE_HASH_MISMATCH')
        values[contributor]=value
    for who,value in values.items():
        m.require(commitment(chain,pending['parent'],epoch,who,value)==pending['commitments'][who],'ORIGINAL_CONTRIBUTION_MISMATCH')
    return values

def seed_of(chain,parent,epoch,reveals):
    return sha256(b'R318/committee-seed/1\0'+codec.canonical([chain,parent,epoch,reveals])).hexdigest()

class RegistryLedger(GrowthLedger):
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
            L._object(data,{'epoch','size','registry','commitments','share_commitments','sizing_evidence'})
            m.require(pending is None and data['epoch']==epoch and data['registry']==reg['summary'],'DRAW_ALREADY_PENDING_OR_STALE')
            L._integer(data['size'],4,min(reg['summary']['count'],self.validator_roster_limit,vr.MAX_COMMITTEE_SIZE))
            L._object(data['commitments'],set(WITNESSES));m.require(all(re.fullmatch(r'[0-9a-f]{64}',v or '') for v in data['commitments'].values()),'BAD_CONTRIBUTION_COMMITMENT')
            L._object(data['share_commitments'],set(WITNESSES))
            for who,holders in data['share_commitments'].items():
                L._object(holders,set(WITNESSES));m.require(all(isinstance(h,str) and re.fullmatch(r'[0-9a-f]{64}',h) for h in holders.values()),'BAD_ESCROW_SHARE_COMMITMENT')
            m.require(vr.PIN.fullmatch(data['sizing_evidence']) is not None,'SIZING_EVIDENCE_REQUIRED')
            required+=list(WITNESSES)
        elif action=='registry_reveal':
            L._object(data,{'epoch','direct','recovered'})
            m.require(pending is not None and pending['seed'] is None and data['epoch']==epoch,'NO_PENDING_REVEAL')
            resolve_openings(self.chain_id,pending,epoch,data)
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
            r['pending']=dict(parent=b['parent'],epoch=data['epoch'],registry=data['registry'],size=data['size'],commitments=data['commitments'],share_commitments=data['share_commitments'],seed=None,sizing_evidence=data['sizing_evidence'])
        elif action=='registry_reveal':
            p=r['pending'];p['seed']=seed_of(self.chain_id,p['parent'],p['epoch'],resolve_openings(self.chain_id,p,p['epoch'],data))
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
    t.do('owner',dict(ref='escrow-initial-fund',recipient='provider',amount=10000000,fee=9))
    for n in ('visitor','agent'):
        p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000000,fee=14,policy=p)),n))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    reg=vr.ValidatorRegistry()
    for who,row in sorted(t.pd['registry_control']['rows'].items()):reg=reg.add(row['member'])
    for i in range(5,8):
        who=f'v{i}';p=t.new(who);d=dict(role=who,policy=p,member=record_for(who,p),prior=reg.summary,proof=reg.prove_role(who))
        t.submit(t.registry_item('registry_admit',d));reg=reg.add(d['member'])
    recovered_count=0;rotations=[]
    for size,missing in ((7,WITNESSES[0]),(4,WITNESSES[1]),(7,WITNESSES[2])):
        epoch=t.pd['registry_control']['epoch']+1;parent=t.ledger.tip
        original={n:secrets.token_hex(32) for n in WITNESSES}
        shares={n:share_set(value) for n,value in original.items()}
        commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in original.items()}
        checks={n:{holder:share_pin(t.origin,parent,epoch,n,holder,share) for holder,share in row.items()}for n,row in shares.items()}
        data=dict(epoch=epoch,size=size,registry=reg.summary,commitments=commitments,share_commitments=checks,sizing_evidence=codec.digest('escrow-conditional-size',[epoch,size]))
        t.refuse('missing escrow commitment consent',lambda:t.ledger.prepare_block([t.registry_item('registry_commit',data,(missing,))]))
        t.submit(t.registry_item('registry_commit',data))
        direct={k:v for k,v in original.items() if k!=missing}
        holders=[h for h in WITNESSES if h!=missing]
        recovered={missing:{h:shares[missing][h] for h in holders}}
        # Direct opening and live custody signature capability of one role disappear.
        # Remaining authenticated preimages are the only data recovery input.
        value=original.pop(missing);missing_keys=t.keys.pop(missing)
        try:
            t.refuse('one share cannot reconstruct',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered={missing:{holders[0]:shares[missing][holders[0]]}})))
            bad=deepcopy(recovered);a=holders[0];s=bad[missing][a];bad[missing][a]=('1' if s[0]=='0' else '0')+s[1:]
            t.refuse('altered escrow share',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=bad)))
            swap=deepcopy(recovered);swap[missing][holders[0]],swap[missing][holders[1]]=swap[missing][holders[1]],swap[missing][holders[0]]
            t.refuse('share-holder substitution',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=swap)))
            t.refuse('no replacement seed or draw',lambda:t.registry_item('registry_commit',data))
            pending=deepcopy(t.pd['registry_control']['pending'])
            t.submit(t.add_native(t.ledger.transaction('transfer','visitor',dict(to='agent',amount=epoch,fee=9))))
            need(t.pd['registry_control']['pending']==pending,'PAYMENT_CHANGED_COMMITTED_DRAW')
            item=t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=recovered))
            need(missing not in item['signatures'],'UNAVAILABLE_CONTRIBUTOR_SIGNED')
            t.submit(item);recovered_count+=1
            seed=t.pd['registry_control']['pending']['seed']
            need(seed==seed_of(t.origin,parent,epoch,{**direct,missing:value}),'RECONSTRUCTED_ORIGINAL_SEED')
        finally:t.keys[missing]=missing_keys
        rank=vr.committee_ordinals(reg.summary,size,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
        t.submit(t.registry_item('registry_rotate',dict(epoch=epoch,proofs=[reg.prove(x) for x in rank])),interrupt=True)
        h=t.ledger.height
        t.submit(t.add_native(t.ledger.transaction('transfer','agent',dict(to='visitor',amount=epoch,fee=9))),interrupt=True)
        rotations.append(dict(epoch=epoch,missing=missing,height=h,active=size,quorum=t.ledger.quorum,payment_height=t.ledger.height))
    # A malicious dealer can commit individually consistent hashes to mutually
    # inconsistent shares. These are not publicly verifiable sharing proofs.
    # Recovery MUST HOLD; neither altered original nor alternate seed can finalize.
    epoch=4;parent=t.ledger.tip;original={n:secrets.token_hex(32) for n in WITNESSES};shares={n:share_set(v) for n,v in original.items()}
    dealer=WITNESSES[0];holders=WITNESSES[1:];holder=holders[0];share=shares[dealer][holder]
    shares[dealer][holder]=format((int(share,16)+1)%FIELD,'0132x')
    data=dict(epoch=epoch,size=4,registry=reg.summary,commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in original.items()},share_commitments={n:{holder:share_pin(t.origin,parent,epoch,n,holder,v)for holder,v in row.items()}for n,row in shares.items()},sizing_evidence=codec.digest('malicious-escrow-test',[epoch,4]))
    t.submit(t.registry_item('registry_commit',data))
    direct={k:v for k,v in original.items() if k!=dealer};recovered={dealer:{h:shares[dealer][h]for h in holders}}
    t.refuse('individually committed but inconsistent shares refuse opening',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,direct=direct,recovered=recovered)))
    t.refuse('inconsistent dealer cannot trigger a replacement draw',lambda:t.registry_item('registry_commit',data))
    pending=deepcopy(t.pd['registry_control']['pending'])
    t.submit(t.add_native(t.ledger.transaction('transfer','visitor',dict(to='agent',amount=4,fee=9))))
    need(t.pd['registry_control']['pending']==pending and pending['seed'] is None,'FAILED_RECOVERY_ALTERED_SEED')
    t.replay()
    result=dict(scope='local signed TEST threshold opening recovery with honest provisioned share holder absence; no encrypted transfer, public consistency proof, independent physical custody or actual entropy qualification',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,recovered_openings=recovered_count,rotations=rotations,inconsistent_dealer_rotation_hold=True,ordinary_payment_continues=True,refusals=t.failures,supply_atoms=10**18)
    (root/'summary.json').write_bytes(codec.canonical(result));print('ESCROW_REPLAY_PASS',t.ledger.height,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
