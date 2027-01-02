"""New disposable origin integrating checkpoint identity and ordinary recovery.

Preserves the earlier mixed adapter and its history unchanged. This candidate
is not a live mandate, production profile, or independent custody proof.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4
from cryptogenesis import codec, crypto, ledger as L, wallet
from research.operational_sovereignty.engine import model as m, exercise as e
from mixed_r318 import MixedLab, Trial, genesis_for
import mixed_r318

PREFIX='SOVEREIGN-R318-LOCAL-RECOVERY-TEST-'
WITNESSES=('checkpoint1','checkpoint2','checkpoint3')
PROOF=b'R318/mixed-recovery/checkpoint-possession/1\0'
CREDENTIAL_KINDS=('rotate','recover','set_recovery','clear_recovery')
def pin():
    return sha256(codec.canonical([mixed_r318.adapter_pin(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()

class RecoveryLab(MixedLab):
    def __init__(self,envelope,origin,edition,crypto=None):
        L._object(envelope,{'instrument','signatures','checkpoint_proofs'})
        x=deepcopy(envelope['instrument'])
        L._object(x,{'genesis','roles','edition','profile','build','terms','admission','opening','adapter','checkpoint_policies'})
        g=x['genesis']
        m.require(x['adapter']==pin() and x['edition']==edition==m.EDITION
            and origin==codec.digest('os-instrument',x) and x['profile']=='constitutional-test'
            and x['build']==m.build() and codec.canonical(x['terms'])==codec.canonical(m.TERMS)
            and x['admission']==m.opening_rule('zero') and m.opening.mode(x)=='zero','UNTRUSTED_RECOVERY_LAB')
        m.require(re.fullmatch(PREFIX+r'[a-f0-9]{32}',g['name'])
            and g==genesis_for(g['accounts'],g['validators'],g['name'])
            and set(g['validators'])==set(m.VALIDATORS)
            and {k:a['balance'] for k,a in g['accounts'].items()}==m.OPENING,'BAD_RECOVERY_ORIGIN')
        L.Ledger.__init__(self,g,crypto)
        self._tip=self._chain_id=origin
        self.edition,self.profile=edition,x['profile']
        cp=L._object(x['checkpoint_policies'],set(WITNESSES))
        pd=self._state['operating']=dict(
            roles=deepcopy(L._object(x['roles'],set(m.ROLES))),seats={},absent=[],used=[],first=None,retired=None,terminal=None,
            roster=0,epoch=0,distributionCases={},effectReceipts={},mandates={},grants={},claims={},effects={},services={},queue={p:[] for p in m.PURPOSE},
            recovery=None,frozen=[],coverage=1,history=[],revision=0,noticeDays=m.TERMS['baseNoticeDays'],
            clock=0,program=deepcopy(m.UNION),proposals={},veto=[],delegations={},payments={},direction='initial',foundingCharged=0,
            checkpoints=deepcopy(cp))
        m.reviewers.install(x,pd)
        m.opening.install(self,x,pd,envelope['signatures'],m.message)
        for pol in [*pd['roles'].values(),*pd['seats'].values(),*g['validators'].values(),*(a['policy'] for a in g['accounts'].values()),*cp.values()]:
            self._fresh(pd,pol,1)
        self._check(self._state,x,envelope['signatures'],x['admission'])
        proofs=L._object(envelope['checkpoint_proofs'],set(WITNESSES))
        for name in WITNESSES:
            self._authorize(cp[name],proofs[name],PROOF+codec.canonical([origin,name]),[],all_keys=True)
    def _incoming(self,pd,policy,expected,retained):
        # Do not impose a needless complete rekey on an authorized partial
        # rotation: allow only keys retained from this exact CURRENT role.
        self._policy(policy,[],expected_version=expected,admitted=L.PQ_ONLY_ALGORITHMS)
        allowed={sha256(key.encode('ascii')).hexdigest() for key in retained}
        for key in policy['keys'].values():
            h=sha256(key.encode('ascii')).hexdigest()
            m.require(h not in pd['used'] or h in allowed,'COMMON_OR_RETIRED_KEY')
            if h not in pd['used']: pd['used'].append(h)
        pd['used'].sort()
    def _apply(self,state,item,height):
        b=item.get('body',{})
        if b.get('kind')=='isolated-operating':
            return super()._apply(state,item,height)
        pd=state['operating']; actor=b.get('actor'); op=b.get('kind')
        m.require(actor not in pd['checkpoints'],'PROTECTED_CHECKPOINT_ACTOR')
        if op=='sponsor_account':
            m.require(b['payload']['account'] not in pd['checkpoints'],'PROTECTED_CHECKPOINT_IDENTITY')
        if op not in CREDENTIAL_KINDS:
            return super()._apply(state,item,height)
        m.require(actor not in set(m.PAYERS)|{'fees'}|set(pd['roles'])|set(pd['seats']),
                  'PROTECTED_CONSTITUTIONAL_ACTOR')
        if m.state_phase(pd,height)=='gap' and pd['retired'] is None:
            m.retire(pd,height,'expired')
        for ref,entry in pd['effects'].items():
            if entry['height']==height-1: pd['effectReceipts'][ref]=self.tip
        for grant in pd['grants'].values():
            if not m.retained(pd,grant,height): grant['active']=False
        record=state['accounts'][actor]
        if op!='clear_recovery':
            policy=b['payload']['policy']
            expected=record['policy']['version']+(op!='set_recovery')
            retained=(record.get('recovery',{}).get('keys',{}).values() if op=='set_recovery' else
                      record['policy']['keys'].values() if op=='rotate' else ())
            self._incoming(pd,policy,expected,retained)
        before={n:deepcopy(state['accounts'][n]) for n in (*m.PAYERS,'fees')}
        amount=record['balance']
        L.Ledger._apply(self,state,item,height)
        m.require(state['accounts'][actor]['balance']==amount,'CREDENTIAL_UPDATE_MOVED_FUNDS')
        m.require(all(state['accounts'][n]==old for n,old in before.items()),'PROTECTED_ACCOUNT_MUTATION')

class RecoveryTrial(Trial):
    def __init__(self,root,edition):
        root.mkdir(mode=0o700)
        self.root,self.edition,self.profile,self.zero=root,edition,'constitutional-test',monotonic()
        self.crypto,self.keys,self.events,self.failures=crypto.OpenSSLCrypto(),{},[],[]
        accts={n:dict(balance=v,policy=self.new(n)) for n,v in m.OPENING.items()}
        validators={n:self.new(n) for n in m.VALIDATORS}
        x=dict(genesis=genesis_for(accts,validators,PREFIX+uuid4().hex),roles={n:self.new(n) for n in m.ROLES},
               edition=edition,profile=self.profile,build=m.build(),terms=m.TERMS,admission=m.opening_rule(),adapter=pin(),
               checkpoint_policies={n:self.new(n) for n in WITNESSES})
        m.opening.prepare(self,x,'zero')
        self.origin=codec.digest('os-instrument',x)
        env=dict(instrument=x,signatures=self.approve(x,e.select(x['admission'],dict(seats={},absent=[]))),
            checkpoint_proofs={n:wallet.sign_message(self.crypto,self.keys[n],PROOF+codec.canonical([self.origin,n])) for n in WITNESSES})
        self.ledger=RecoveryLab(env,self.origin,edition,self.crypto)
        (root/'origin').write_bytes(codec.canonical(env))
        self.utc=1780000010
    def restart(self):
        old=self.ledger
        l=readback(self.root,self.edition,self.origin,old.height,old.tip)
        e.check(l.state==old.state,'REPLAY_STATE')
        self.ledger=l

def readback(root,edition,origin,height,tip):
    env=e.read(root/'origin')
    m.opening.compare_prior(env,e.read(root/'opening-prior'))
    l=RecoveryLab(env,origin,edition)
    for h in range(1,height+1):
        row=e.read(root/str(h));receipt=l.commit(row['block'])
        e.check(row['receipt']==receipt and row['state']==l.state,'REPLAY_DIVERGED')
    e.check(l.tip==tip,'TERMINAL_MISMATCH')
    return l

def main(root,source):
    import json
    t=RecoveryTrial(root,e.manifest(source))
    t.do('owner',{'ref':'fund','recipient':'provider','amount':100000,'fee':9})
    v=t.new('visitor')
    t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',{'account':'visitor','amount':50000,'fee':14,'policy':v}),'visitor'))
    t.submit(t.add_native(t.ledger.transaction('transfer','visitor',{'to':'provider','amount':888,'fee':9})))
    paid=t.ledger.tip;balance=t.ledger.state['accounts']['visitor']['balance']
    cp=t.ledger.state['operating']['checkpoints']['checkpoint1']
    bad=t.ledger.transaction('set_recovery','visitor',{'policy':cp})
    t.refuse('checkpoint key cannot become account recovery key',lambda:t.ledger.prepare_block([t.add_native(bad,'checkpoint1')]),'COMMON_OR_RETIRED_KEY')
    founder=t.ledger.state['operating']['roles']['founder']
    bad=t.ledger.transaction('set_recovery','visitor',{'policy':founder})
    t.refuse('founder key cannot become account recovery key',lambda:t.ledger.prepare_block([t.add_native(bad,'founder')]),'COMMON_OR_RETIRED_KEY')
    # Establish prepared two-family recovery and prove possession before loss.
    back=t.new('backup-visitor')
    setb=t.ledger.transaction('set_recovery','visitor',{'policy':back})
    t.refuse('missing replacement proof',lambda:t.ledger.prepare_block([t.add_native(setb)]),'proof of possession')
    t.submit(t.add_native(setb,'backup-visitor'))
    oldkeys=t.keys.pop('visitor')
    # No current spending credential is used for recovery. The backup
    # authorizes the exact next version, and the replacement proves possession.
    replacement=t.new('replacement-visitor',version=2)
    body=t.ledger.transaction('recover','visitor',{'policy':replacement})
    recovery=L.envelope(body,wallet.sign_message(t.crypto,t.keys['backup-visitor'],L.tx_message(body)),
                        wallet.sign_message(t.crypto,t.keys['replacement-visitor'],L.proof_message(body)))
    t.submit(recovery)
    need=t.ledger.state['accounts']['visitor']
    e.check(need['balance']==balance and need['policy']==replacement and 'recovery' not in need,'RECOVERY_STATE')
    t.restart()
    e.check(e.read(t.root/'3')['receipt']['block_hash']==paid,'ORIGINAL_RECEIPT_LOST')
    following=t.ledger.transaction('transfer','visitor',{'to':'provider','amount':77,'fee':9})
    stale=L.envelope(following,wallet.sign_message(t.crypto,oldkeys,L.tx_message(following)))
    t.refuse('retired spending keys cannot authorize',lambda:t.ledger.prepare_block([stale]),'signature')
    t.keys['visitor']=t.keys.pop('replacement-visitor')
    t.submit(t.add_native(following))
    # Retained public keys remain unavailable to any other role.
    bad=t.ledger.transaction('sponsor_account','provider',{'account':'retired-user','amount':1,'fee':14,'policy':v})
    invalid=L.envelope(bad,wallet.sign_message(t.crypto,t.keys['provider'],L.tx_message(bad)),wallet.sign_message(t.crypto,oldkeys,L.proof_message(bad)))
    t.refuse('retired credential cannot re-enroll',lambda:t.ledger.prepare_block([invalid]),'COMMON_OR_RETIRED_KEY')
    bad=t.ledger.transaction('sponsor_account','provider',{'account':'checkpoint1','amount':1,'fee':14,'policy':t.new('bad-checkpoint')})
    t.refuse('checkpoint identity cannot re-enroll',lambda:t.ledger.prepare_block([t.add_native(bad,'bad-checkpoint')]),'PROTECTED_CHECKPOINT_IDENTITY')
    # Rotation preserving an unaffected same-account active family is supported.
    fresh=wallet.new_keys(t.crypto,L.PQ_ONLY_ALGORITHMS)
    prior=t.keys['visitor']
    alg=sorted(prior)[0]
    rotkeys={**fresh,alg:prior[alg]}
    rot=L.make_policy(rotkeys.values(),version=3)
    rotbody=t.ledger.transaction('rotate','visitor',{'policy':rot})
    rotate=L.envelope(rotbody,wallet.sign_message(t.crypto,prior,L.tx_message(rotbody)),wallet.sign_message(t.crypto,rotkeys,L.proof_message(rotbody)))
    t.submit(rotate);t.keys['visitor']=rotkeys
    t.restart()
    e.check(t.ledger.state['accounts']['visitor']['policy']==rot,'ROTATION_FAILED')
    from sovereign_compute import native
    total=sum(a['balance'] for a in t.ledger.state['accounts'].values())+native.locked_supply(t.ledger.state)
    e.check(total==10**18,'SUPPLY')
    out=dict(origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,edition=t.edition,adapter=pin(),
        original_paid_block=paid,account_balance=t.ledger.state['accounts']['visitor']['balance'],
        supply_atoms=str(total),refusals=t.failures,scope='Disposable single-controller recovery, no independent custody or operational authority.')
    (root/'recovery-summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print('RECOVERY FINAL',t.ledger.height,'refusals',len(t.failures),'supply',total,flush=True)

if __name__=='__main__':
    import sys
    main(Path(sys.argv[1]),Path(sys.argv[2]))
