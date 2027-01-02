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

PREFIX='SOVEREIGN-R318-LOCAL-MEMBERSHIP-TEST-'
PROOF=b'R318/membership/checkpoint-possession/1\0'
TERMS=dict(schema='R318-ordinary-voluntary-membership-lab/1',class_='C',scope='ordinary-one-for-one-voluntary-no-payee-change',authority='founder+full-roster-governors+disinterested-reviewers+affected-operator+outgoing-consent+incoming-consent-and-possession',evidence='synthetic-fixture-common-administrator-not-field-qualified',founding=False,financial=False)
def pin():
    return sha256(codec.canonical([c.pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()

class MembershipLab(c.ComposedLab):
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

    def _check(self, state, body, signatures, facts, incoming=None):
        pd = state['operating']
        signers, required = set(L._object(signatures)), set(facts['roles'])
        permitted = required.copy()
        for name, number in facts['thresholds'].items():
            electorate = set(state["validators"] if name=="ratifiers" else m.bodies(pd)[name])
            m.require(len(signers & electorate) >= number, 'QUORUM_MISSING_'+name)
            permitted.update(electorate)
        m.require(required <= signers <= permitted, 'MISSING_OR_UNEXPECTED_CAPACITY')
        inactive = [] if body.get('action') == 'return' else pd['absent']
        unavailable=set(m.reviewers.unavailable(pd))
        # A returning member proves possession only for their own return.
        if body.get('action')=='reviewreturn':
            unavailable.discard(body['data']['seat'])
        if body.get('action')=='reviewrestart':
            unavailable.update(facts['excluded'])
        m.require(signers.isdisjoint(set(pd['frozen'] + inactive)|unavailable), 'INELIGIBLE_SIGNER')
        if body.get('action') in m.INSTITUTIONAL + ('settle','casehold'):
            m.require(signers.isdisjoint(m.TERMS['conflicts']), 'CONFLICT_OF_INTEREST')
        policies = {name: record['policy'] for name, record in state['accounts'].items()}
        policies.update(pd['roles'])
        policies.update(pd['seats'])
        policies.update(state['validators'])
        if body.get('action') == 'renew':
            policies.update({'next-'+k: v for k, v in body['data']['backups'].items()})
        if incoming:
            policies['incoming'] = incoming
        for signer in signers:
            self._authorize(policies[signer], signatures[signer], m.message(signer, body), [], all_keys=True)


    def membership_proposal(self,data,utc):
        L._object(data,{'outgoing','incoming','policy','facts'})
        pd=self._state['operating']; height=self.height+1
        L._integer(utc,pd['clock'])
        m.require(m.state_phase(pd,height)=='ordinary' and not pd['frozen'],'ORDINARY_AUTHORITY_REQUIRED')
        m.require(pd['first'] is not None and pd['retired'] is not None,'FOUNDING_NOT_RETIRED')
        out=L._identifier(data['outgoing']); inc=L._identifier(data['incoming'])
        m.require(inc != 'incoming' and not inc.startswith('next-') and inc not in pd['roles'] and inc not in pd['seats'] and inc not in pd['checkpoints'] and not re.fullmatch(r'gov[1-9][0-9]*',inc),'PROTECTED_ROLE_IDENTITY')
        # Reuse exact installed native policy checks for roster, suites,
        # threshold, retired identities, revoked keys and payee continuity.
        m.require('validator_payees' not in self._state,'PAYEE_TRANSITION_OUTSIDE_SCOPE')
        payload={name:data[name] for name in ('outgoing','incoming','policy')}
        L.Ledger._governance_policy(self,self._state,'replace_validator',payload)
        facts=L._object(data['facts'],{'grounds','outgoingConsent','incomingConsent','qualification','custody','funding','duty','term','exit','renewal','alternates','notice','rights','control','challenge','failure'})
        # Exact structured synthetic position. These values are not remotely
        # verified facts; signatures bind the fixture and never claim field status.
        m.require(facts==dict(grounds='voluntary-resignation',outgoingConsent=True,incomingConsent=True,
            qualification='local-replay-and-native-vote-fixture',custody='single-controller-local-fence-fixture',
            funding='existing-disposable-lab-funded-no-compensation',duty='native-certification',
            term='disposable-origin-until-lawful-retirement',exit='read-only-retired-store',renewal='new-ordinary-approval',
            alternates='remaining-native-quorum',notice='exact-proposal-disclosed-to-affected-holders',
            rights='unchanged-no-payee-or-property-transfer',control='common-lab-administration',
            challenge='no-unresolved-objection-in-fixture',failure='hold-without-predecessor-quorum'),'UNSUPPORTED_MEMBERSHIP_EVIDENCE')
        gov=sorted(pd['seats']); reviewers=sorted(m.bodies(pd)['review'])
        gt=2*len(gov)//3+1; rt=max(2*len(reviewers)//3+1,pd.get('reviewRepair',{}).get('threshold',0))
        excluded=sorted(set(m.TERMS['conflicts'])|set(pd['absent'])|set(m.reviewers.unavailable(pd)))
        m.require(len(set(gov)-set(excluded))>=gt and len(set(reviewers)-set(excluded))>=rt,'ELIGIBLE_QUORUM_UNAVAILABLE')
        return dict(kind='isolated-operating',origin=self.chain_id,network=self.profile,edition=self.edition,
            revision=pd['revision'],parent=self.tip,height=height,through=height,utc=utc,action='validatorhandoff',
            phase='ordinary',epoch=pd['epoch'],roster=pd['roster'],data=deepcopy(data),
            admission=dict(roles=['founder','operator',out,'incoming'],thresholds=dict(governors=gt,review=rt),
                           excluded=excluded,governorRoster=gov,reviewerRoster=reviewers,validatorRoster=sorted(self._state['validators']),
                           validatorEpoch=self._state['epoch'],scope=TERMS['schema']),evidence=m.policy_digest('validatorhandoff',data,pd['coverage'],pd['epoch']))
    def proposal(self,action,data,utc):
        if action=='validatorhandoff': return self.membership_proposal(data,utc)
        return super().proposal(action,data,utc)
    def _apply(self,state,item,height):
        b=item.get('body',{}); pd=state['operating']
        op=b.get('kind')
        if op=='sponsor_account':
            inc=b['payload']['account']
            m.require(inc not in state['validators'] and inc not in state['retired_validators'],'PROTECTED_VALIDATOR_IDENTITY')
        if b.get('action')!='validatorhandoff':
            return super()._apply(state,item,height)
        L._object(item,{'body','signatures'})
        data=b['data']; sigs=item['signatures']; out=data['outgoing']; inc=data['incoming']
        m.require(codec.canonical(b)==codec.canonical(self.membership_proposal(data,b['utc'])),'STALE_MEMBERSHIP_DECISION')
        facts=b['admission']; m.require(set(sigs).isdisjoint(facts['excluded']),'CONFLICT_OR_INELIGIBLE')
        # Incoming signs acceptance and complete PQ proof of possession on
        # the exact domain separated decision. Outgoing signs resignation.
        self._fresh(pd,data['policy'],1)
        self._check(state,b,sigs,facts,data['policy'])
        # Same native membership effects as replace_validator, but exclusively
        # through the separately admitted, source-bound Class-C authority.
        # Never invoke the legacy vote envelope as a substitute for authority.
        previous=deepcopy(state['accounts'])
        old=state['validators'].pop(out)
        state['retired_validators']=sorted([*state['retired_validators'],out])
        revoked={codec.digest('revoked-validator-key',key) for key in old['keys'].values()}
        state['revoked_validator_keys']=sorted(revoked.union(state['revoked_validator_keys']))
        state['validators'][inc]=deepcopy(data['policy'])
        state['governance_nonce']+=1;state['epoch']+=1;pd['epoch']+=1
        pd['clock']=b['utc'];m.check_case_clocks(pd,pd['clock']);m.reviewers.advance_clock(pd,pd['clock'])
        for ref,entry in pd['effects'].items():
            if entry['height']==height-1: pd['effectReceipts'][ref]=b['parent']
        for grant in pd['grants'].values():
            if not m.retained(pd,grant,height): grant['active']=False
        pd['membershipHistory'].append(dict(height=height,parent=b['parent'],decision=codec.digest('validator-handoff-decision',b),outgoing=out,incoming=inc,approved=sorted(sigs)))
        m.require(state['accounts']==previous,'MEMBERSHIP_MUTATED_PROPERTY')

class BoundLedger(MembershipLab):
    def __init__(self, genesis, crypto=None):
        L._object(genesis,{'envelope','edition','origin','validator_membership'})
        need(genesis['validator_membership']==genesis['envelope']['instrument']['genesis']['validator_membership'],'MEMBERSHIP_WRAPPER_MISMATCH')
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)

class BoundStore(Store):
    _ledger_type=BoundLedger




def worker(name,path,bound,keys,authkey,roster,ready):
    os.umask(0o077)
    store=None
    try:
        store=BoundStore(path,bound,validator=name if name not in WITNESSES else None,
                         keys=keys if name not in WITNESSES else None)
        origin=BoundLedger(bound)
        pin=roster_pin(origin)
        if name in WITNESSES:
            need(L.make_policy(keys.values())==origin.state['operating']['checkpoints'][name],'WITNESS_POLICY')
        with Listener(('127.0.0.1',0),authkey=authkey) as listener:
            ready.send(listener.address)
            ready.close()
            while True:
                with listener.accept() as conn:
                    stopping=False
                    try:
                        request=codec.loads(conn.recv_bytes(codec.MAX_BYTES))
                        op=request['op']
                        if op=='stop':
                            result=True; stopping=True
                        elif op=='status':
                            result=claim(store.ledger,pin)
                        elif op=='vote':
                            need(name not in WITNESSES,'NOT_VALIDATOR')
                            result=store.vote(request['body'])
                        elif op=='commit':
                            result=store.commit(request['block'])
                        elif op=='checkpoint':
                            need(name in WITNESSES and store.ledger.height>0,'NOT_WITNESS')
                            current=claim(store.ledger,pin)
                            need(request['claim']==current,'CHECKPOINT_DIFFERENT_HEAD')
                            f=path/f"checkpoint-{current['height']}.json"
                            if f.exists():
                                result=wallet.read_json(f)
                                need(result['claim']==current,'WITNESS_LOCK_CONFLICT')
                            else:
                                sig=wallet.sign_message(store.crypto,keys,CHECKPOINT+codec.canonical(current))
                                result=dict(claim=current,signature=sig)
                                wallet.write_json(f,result)
                        elif op=='fresh':
                            need(name in WITNESSES and store.ledger.height>0,'NOT_WITNESS')
                            current=claim(store.ledger,pin)
                            need(request['claim']==current,'FRESHNESS_DIFFERENT_HEAD')
                            nonce=request['nonce']; need(nonce_valid(nonce),'BAD_NONCE')
                            f=path/f'fresh-{nonce}.json'
                            need(not f.exists(),'FRESHNESS_REPLAY')
                            result=dict(claim=current,nonce=nonce,signature=wallet.sign_message(store.crypto,keys,FRESHNESS+codec.canonical([current,nonce])))
                            with f.open('xb') as out:
                                out.write(codec.canonical(result));out.flush();os.fsync(out.fileno())
                            fd=os.open(path,os.O_RDONLY)
                            try: os.fsync(fd)
                            finally: os.close(fd)
                        else:
                            raise ValueError('UNKNOWN_OPERATION')
                        response={'ok':True,'result':result}
                    except (ValueError,KeyError,TypeError,OSError) as exc:
                        response={'ok':False,'error':str(exc)}
                    conn.send_bytes(codec.canonical(response))
                if stopping: break
    finally:
        if store is not None: store.close()
        ready.close()



class MembershipTrial(NetworkTrial):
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
        self.ledger=MembershipLab(env,self.origin,edition,self.crypto)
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
    def start(self,name):
        need(name not in self.links,'DUPLICATE_PROCESS')
        receiver,sender=self.ctx.Pipe(duplex=False)
        token=secrets.token_bytes(32)
        p=self.ctx.Process(target=worker,args=(name,self.root/name,self.bound,self.keys[name],token,self.roster,sender))
        p.start(); sender.close()
        try:
            need(receiver.poll(45),'START_TIMEOUT')
            address=receiver.recv()
        except BaseException:
            p.terminate(); p.join(); raise
        finally: receiver.close()
        self.links[name]=(p,address,token)
    def catchup(self,name):
        h=self.request(name,'status')['height']
        for i in range(h+1,self.ledger.height+1): self.request(name,'commit',block=e.read(self.root/str(i))['block'])
        need(self.request(name,'status')==claim(self.ledger,self.roster_pin),'CATCHUP_DISAGREEMENT')

    def submit(self,item,voters=None,interrupt=False):
        h=self.ledger.height+1
        pre=self.ledger.prepare_block([item])
        active=set(self.ledger.state['validators'])
        voters=voters or sorted(active&set(self.links))[:self.ledger.quorum]
        need(set(voters)<=active and len(voters)==self.ledger.quorum,'BAD_CERTIFIER_SET')
        votes={}
        for seat in voters:
            v=self.request(seat,'vote',body=pre); self.ledger.validate_vote(pre,v); votes[seat]=v['signatures']
        if item['body'].get('action')=='validatorhandoff' or interrupt:
            self.network_refuse('two predecessor validator signatures refused',lambda:self.request(voters[0],'commit',block=dict(body=pre,certificate=dict(list(votes.items())[:2]))),'approvals are required')
        cert=dict(body=pre,certificate=votes)
        receipt=self.ledger.commit(cert)
        (self.root/str(h)).write_bytes(codec.canonical(dict(block=cert,receipt=receipt,state=self.ledger.state)))
        for name in list(self.links):
            self.request(name,'commit',block=cert)
            need(self.request(name,'status')==claim(self.ledger,self.roster_pin),'PROCESS_DISAGREEMENT')
        want=claim(self.ledger,self.roster_pin); proof={}
        for name in WITNESSES[:2]:
            rec=self.request(name,'checkpoint',claim=want);need(rec['claim']==want,'BAD_CHECKPOINT');proof[name]=rec['signature']
        record=dict(claim=want,proof=proof);verify_checkpoint(self.ledger,record,None,self.roster_pin)
        (self.root/f'witness-{h}').write_bytes(codec.canonical(record))
        print('CERTIFIED',h,item['body'].get('action',item['body']['kind']),flush=True)
        return receipt
    def do(self,action,d=None,**kw):
        return self.submit(self.item(action,d),**kw)
    def handoff(self,data,omit=(),extra=()):
        b=self.ledger.membership_proposal(data,self.utc)
        out=data['outgoing'];inc=data['incoming']
        names=['founder','operator',out,'incoming']+list(n for n in b['admission']['governorRoster'] if n not in b['admission']['excluded'])[:b['admission']['thresholds']['governors']]+list(n for n in b['admission']['reviewerRoster'] if n not in b['admission']['excluded'])[:b['admission']['thresholds']['review']]
        names=set(names).difference(omit).union(extra)
        sigs={n:wallet.sign_message(self.crypto,self.keys[inc if n=='incoming' else n],m.message(n,b)) for n in names}
        return dict(body=b,signatures=sigs)

def replay(root,source,origin,tip,height,pin):
    env=e.read(root/'origin');m.opening.compare_prior(env,e.read(root/'opening-prior'))
    l=MembershipLab(env,origin,e.manifest(source))
    need(roster_pin(l)==pin,'UNTRUSTED_CHECKPOINT_PIN')
    from sovereign_compute import native
    for h in range(1,height+1):
        row=e.read(root/str(h));rec=l.commit(row['block'])
        need(row['receipt']==rec and row['state']==l.state,'REPLAY_DIVERGED')
        verify_checkpoint(l,e.read(root/f'witness-{h}'),None,pin)
        need(sum(a['balance'] for a in l.state['accounts'].values())+native.locked_supply(l.state)==10**18,'SUPPLY')
    need(l.tip==tip,'WRONG_TIP')
    return l

def main(root,source):
    t=MembershipTrial(root,e.manifest(source))
    try:
        new=t.new('v5')
        data=dict(outgoing='v4',incoming='v5',policy=new,facts=dict(grounds='voluntary-resignation',outgoingConsent=True,incomingConsent=True,
            qualification='local-replay-and-native-vote-fixture',custody='single-controller-local-fence-fixture',
            funding='existing-disposable-lab-funded-no-compensation',duty='native-certification',
            term='disposable-origin-until-lawful-retirement',exit='read-only-retired-store',renewal='new-ordinary-approval',
            alternates='remaining-native-quorum',notice='exact-proposal-disclosed-to-affected-holders',
            rights='unchanged-no-payee-or-property-transfer',control='common-lab-administration',
            challenge='no-unresolved-objection-in-fixture',failure='hold-without-predecessor-quorum'))
        t.refuse('founding capacity not admitted',lambda:t.ledger.membership_proposal(data,t.utc),'ORDINARY_AUTHORITY_REQUIRED')
        t.do('owner',{'ref':'fund','recipient':'provider','amount':200000,'fee':9})
        for n in ('visitor1','agentvisitor'):
            pol=t.new(n)
            t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',{'account':n,'amount':50000,'fee':14,'policy':pol}),n))
        for i in range(1,5): e.add(t,i,ready=(i==4))
        need(t.pd['first']==t.pd['retired']==t.ledger.height,'HANDOFF')
        # All affected approvals bind the exact predecessor, identity, keys and terms.
        for label,omit,reason in [('Founder',('founder',),'MISSING_OR_UNEXPECTED_CAPACITY'),('Governor',('gov1',),'QUORUM_MISSING_governors'),('reviewer',('review1',),'QUORUM_MISSING_review'),('operator',('operator',),'MISSING_OR_UNEXPECTED_CAPACITY'),('outgoing consent',('v4',),'MISSING_OR_UNEXPECTED_CAPACITY'),('incoming consent and possession',('incoming',),'MISSING_OR_UNEXPECTED_CAPACITY')]:
            t.refuse('missing '+label,lambda:t.ledger.prepare_block([t.handoff(data,omit)]),reason)
        t.refuse('interested reviewer cannot supply decision',lambda:t.ledger.prepare_block([t.handoff(data,extra=('review4',))]),'CONFLICT_OR_INELIGIBLE')
        bad=deepcopy(data);bad['facts']['control']='independent-field-qualified'
        t.refuse('unsupported claim of independence',lambda:t.ledger.membership_proposal(bad,t.utc),'UNSUPPORTED_MEMBERSHIP_EVIDENCE')
        bad=deepcopy(data);bad['policy']=t.pd['roles']['founder']
        t.refuse('Founder key reuse',lambda:t.ledger.prepare_block([t.handoff(bad)]),'COMMON_OR_RETIRED_KEY')
        stale=t.handoff(data)
        t.submit(t.add_native(t.ledger.transaction('transfer','visitor1',{'to':'agentvisitor','amount':888,'fee':9})))
        t.refuse('old predecessor decision refused',lambda:t.ledger.prepare_block([stale]),'STALE_MEMBERSHIP_DECISION')
        oldkeys=t.keys['v4']; oldstate=t.ledger.state
        b=t.ledger.transaction('replace_validator','governance',{n:data[n] for n in ('outgoing','incoming','policy')})
        legacy=L.envelope(b,{},wallet.sign_message(t.crypto,t.keys['v5'],L.proof_message(b)),{})
        t.refuse('legacy native approval cannot bypass R3.18',lambda:t.ledger.prepare_block([legacy]),'NATIVE_KIND_NOT_ADMITTED')
        before=t.ledger.height; t.submit(t.handoff(data),voters=['v1','v2','v4'])
        handoff=t.ledger.height; need(handoff==before+1 and t.ledger.state['accounts']==oldstate['accounts'],'PROPERTY_OR_HEIGHT')
        need(set(t.ledger.state['validators'])=={'v1','v2','v3','v5'} and 'v4' in t.ledger.state['retired_validators'],'ROSTER')
        payment=t.add_native(t.ledger.transaction('transfer','agentvisitor',{'to':'visitor1','amount':77,'fee':9}))
        pre=t.ledger.prepare_block([payment])
        t.network_refuse('retired live signer rejected',lambda:t.request('v4','vote',body=pre),'no signing role')
        retired_vote=dict(validator='v4',block_id=L.block_id(pre),signatures=wallet.sign_message(t.crypto,oldkeys,t.ledger.finality_message(pre)))
        t.refuse('retired signed vote cannot certify',lambda:t.ledger.validate_vote(pre,retired_vote),'unknown validator')
        t.stop('v4');t.start('v4')
        t.network_refuse('retired restarted signer rejected',lambda:t.request('v4','vote',body=pre),'no signing role')
        t.stop('v4')
        # Native Store installs complete predecessor-certified archive and
        # checks expected terminal pin plus the exact incoming wallet.
        (root/'v5').mkdir(mode=0o700)
        blocks=[e.read(root/str(h))['block'] for h in range(1,handoff+1)]
        with_store=BoundStore(root/'v5',t.bound)
        try:
            try: with_store.install_member('v5',None,t.ledger.tip,oldkeys,blocks=blocks)
            except ValueError as ex: need('does not authorize' in str(ex),'UNEXPECTED_WRONG_WALLET_ERROR')
            else: raise ValueError('WRONG_WALLET_ACCEPTED')
            anchor=with_store.install_member('v5',None,t.ledger.tip,t.keys['v5'],blocks=blocks)
            need(anchor['height']==handoff and anchor['tip']==t.ledger.tip,'WRONG_INSTALLED_ANCHOR')
        finally: with_store.close()
        t.start('v5'); t.catchup('v5')
        try:
            dup=BoundStore(root/'v5',t.bound,validator='v5',keys=t.keys['v5'])
        except BlockingIOError: t.observations.append('duplicate local signer directory locked')
        else: dup.close();raise ValueError('DUPLICATE_LOCAL_SIGNER_ACCEPTED')
        v=t.request('v5','vote',body=pre);t.ledger.validate_vote(pre,v)
        t.stop('v5',crash=True);t.start('v5')
        need(t.request('v5','vote',body=pre)==v,'INCOMING_DURABLE_VOTE_CHANGED')
        alt=t.ledger.prepare_block([t.add_native(t.ledger.transaction('transfer','agentvisitor',{'to':'visitor1','amount':78,'fee':9}))])
        t.network_refuse('incoming competing vote refused after crash',lambda:t.request('v5','vote',body=alt),'durably locked')
        t.submit(payment,voters=['v1','v2','v5'])
        # Reuse former identity or keys is independently refused by native
        # revoked-key rules and the shared cross-role registry.
        attempt=deepcopy(data);attempt['outgoing']='v5';attempt['incoming']='v4'
        t.refuse('retired validator identity cannot return',lambda:t.ledger.membership_proposal(attempt,t.utc),'fresh identity')
        t.new('v6');attempt['incoming']='v6';attempt['policy']=L.make_policy(oldkeys.values())
        t.refuse('retired validator keys cannot return',lambda:t.ledger.membership_proposal(attempt,t.utc),'former validator credentials')
        pol=t.new('sponsor-v4')
        t.refuse('retired validator identity cannot become an account',lambda:t.ledger.prepare_block([t.add_native(t.ledger.transaction('sponsor_account','provider',{'account':'v4','amount':1,'fee':14,'policy':pol}),'sponsor-v4')]),'PROTECTED_VALIDATOR_IDENTITY')
        for name in list(t.links): t.stop(name);t.start(name);t.catchup(name)
        verified=replay(root,source,t.origin,t.ledger.tip,t.ledger.height,t.roster_pin)
        summary=dict(origin=t.origin,tip=verified.tip,height=verified.height,checkpoint_pin=t.roster_pin,adapter=pin(),membership_height=handoff,
          after_certificate=sorted(e.read(root/str(handoff+1))['block']['certificate']),members=sorted(verified.state['validators']),
          retired=verified.state['retired_validators'],supply_atoms=str(10**18),refusals=t.failures,observations=t.observations,
          scope='disposable source-bound ordinary Class C fixture; common administrator; remote exclusive custody and true independent authorization HOLD')
        (root/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
        print('MEMBERSHIP FINAL',verified.height,'checkpoints',verified.height,'handoff',handoff,flush=True)
    finally: t.close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('run','verify'));p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    p.add_argument('--origin');p.add_argument('--tip');p.add_argument('--height',type=int);p.add_argument('--checkpoint-pin')
    a=p.parse_args()
    if a.mode=='run': main(a.root,a.source)
    else:
        need(a.origin and a.tip and a.height and a.checkpoint_pin,'EXTERNAL_PINS_REQUIRED')
        l=replay(a.root,a.source,a.origin,a.tip,a.height,a.checkpoint_pin);print('DETACHED REPLAY',l.height,flush=True)
