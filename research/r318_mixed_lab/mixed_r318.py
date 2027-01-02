"""Non-operational, single-controller R3.18/native integration experiment.
No production release, live service, financial genesis or authority is admitted.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4
from cryptogenesis import codec, crypto, ledger as L, wallet
from research.operational_sovereignty.engine import model as m, exercise as e
from research.genesis_test.constitutional_experiment.newnet import program

PREFIX = 'SOVEREIGN-R318-LOCAL-MIXED-TEST-'
FEES = {'collector':'fees','transfer':9,'registration':14}
def adapter_pin():
    return sha256(Path(__file__).read_bytes()).hexdigest()

def genesis_for(accounts, validators, name):
    return L.make_genesis(accounts, validators, name, pq_only=True, governors={},
        native_rounds=True,sustained_rounds=True,validator_replacement=True,
        native_asset={'symbol':'TEST','decimals':9},native_fees=FEES,
        native_compute=program.compute_config())

class MixedLab(m.OperatingLedger):
    # The normal ledger keeps its original admission rule. Only a separately
    # checked R3.18 lab instrument invokes this experimental subclass.
    def _governor_sizes(self, g):
        return (0,)
    def __init__(self, envelope, origin, edition, crypto=None):
        L._object(envelope, {'instrument','signatures'})
        x = deepcopy(envelope['instrument'])
        L._object(x, {'genesis','roles','edition','profile','build','terms','admission','opening','adapter'})
        g=x['genesis']
        m.require(x['adapter']==adapter_pin() and x['edition']==edition==m.EDITION
            and origin==codec.digest('os-instrument',x) and x['profile']=='constitutional-test'
            and x['build']==m.build() and codec.canonical(x['terms'])==codec.canonical(m.TERMS)
            and x['admission']==m.opening_rule('zero') and m.opening.mode(x)=='zero',
            'UNTRUSTED_MIXED_LAB_INSTRUMENT')
        m.require(re.fullmatch(PREFIX+r'[a-f0-9]{32}',g['name'])
            and g==genesis_for(g['accounts'],g['validators'],g['name'])
            and set(g['validators'])==set(m.VALIDATORS)
            and {k:a['balance'] for k,a in g['accounts'].items()}==m.OPENING,'BAD_MIXED_LAB_ORIGIN')
        L.Ledger.__init__(self,g,crypto)
        self._tip=self._chain_id=origin
        self.edition,self.profile=edition,x['profile']
        pd=self._state['operating']=dict(
            roles=deepcopy(L._object(x['roles'],set(m.ROLES))),seats={},absent=[],used=[],first=None,retired=None,terminal=None,
            roster=0,epoch=0,distributionCases={},effectReceipts={},mandates={},grants={},claims={},effects={},services={},queue={p:[] for p in m.PURPOSE},
            recovery=None,frozen=[],coverage=1,history=[],revision=0,noticeDays=m.TERMS['baseNoticeDays'],
            clock=0,program=deepcopy(m.UNION),proposals={},veto=[],delegations={},payments={},direction='initial',foundingCharged=0)
        m.reviewers.install(x,pd)
        m.opening.install(self,x,pd,envelope['signatures'],m.message)
        for pol in [*pd['roles'].values(),*pd['seats'].values(),*g['validators'].values(),*(a['policy'] for a in g['accounts'].values())]:
            self._fresh(pd,pol,1)
        self._check(self._state,x,envelope['signatures'],x['admission'])
    def fork(self,**kwargs):
        result=super().fork(**kwargs)
        result.edition,result.profile=self.edition,self.profile
        return result
    def _execute(self,txs,height,**kwargs):
        ops=[t for t in txs if t.get('body',{}).get('kind')=='isolated-operating']
        m.require(not ops or len(txs)==1,'GOVERNANCE_DECISION_REQUIRES_SEPARATE_CERTIFICATE')
        # Disable shared native account-row optimization: the mixed adapter
        # independently checks post-execution ownership and key invariants.
        kwargs['share_payment_rows']=False
        return L.Ledger._execute(self,txs,height,**kwargs)
    def _apply(self,state,item,height):
        b=item.get('body',{})
        if b.get('kind')=='isolated-operating':
            if b.get('action')=='appoint':
                m.require(b['data']['seat'] not in state['accounts'], 'GOVERNOR_ACCOUNT_IDENTITY_COLLISION')
            return m.OperatingLedger._apply(self,state,item,height)
        pd=state['operating']
        # Native advancement cannot resurrect an expired mandate or lose an
        # already certified effect receipt. This lab has no real-time service.
        if m.state_phase(pd,height)=='gap' and pd['retired'] is None:
            m.retire(pd,height,'expired')
        for ref,entry in pd['effects'].items():
            if entry['height']==height-1: pd['effectReceipts'][ref]=self.tip
        for grant in pd['grants'].values():
            if not m.retained(pd,grant,height): grant['active']=False
        # Native account operations here are deliberately scoped experimental
        # coverage, not admission of unrestricted operational governance.
        actor=b.get('actor')
        m.require(b.get('kind') in ('transfer','sponsor_account','compute'),
                  'NATIVE_KIND_NOT_ADMITTED_BY_MIXED_LAB')
        m.require(actor not in set(m.PAYERS)|{'fees'}|set(pd['roles'])|set(pd['seats']),
                  'PROTECTED_CONSTITUTIONAL_ACTOR')
        if b.get('kind')=='sponsor_account':
            payload=b['payload']
            m.require(payload['account'] not in set(pd['roles'])|set(pd['seats'])
                      and not re.fullmatch(r'gov[1-9][0-9]*',payload['account']),
                      'PROTECTED_CONSTITUTIONAL_IDENTITY')
            self._fresh(pd,payload['policy'],1)
        original={n:deepcopy(state['accounts'][n]) for n in (*m.PAYERS,'fees')}
        L.Ledger._apply(self,state,item,height)
        for n,old in original.items():
            new=state['accounts'][n]
            m.require(new['balance']>=old['balance'] and new['policy']==old['policy'] and new['nonce']==old['nonce'],
                      'PROTECTED_CONSTITUTIONAL_DEBIT_OR_MUTATION')

class Trial(e.Trial):
    def __init__(self,root,edition):
        root.mkdir(mode=0o700)
        self.root,self.edition,self.profile,self.zero=root,edition,'constitutional-test',monotonic()
        self.crypto,self.keys,self.events,self.failures=crypto.OpenSSLCrypto(),{},[],[]
        accts={n:dict(balance=v,policy=self.new(n)) for n,v in m.OPENING.items()}
        validators={n:self.new(n) for n in m.VALIDATORS}
        x=dict(genesis=genesis_for(accts,validators,PREFIX+uuid4().hex),roles={n:self.new(n) for n in m.ROLES},
               edition=edition,profile=self.profile,build=m.build(),terms=m.TERMS,admission=m.opening_rule(),adapter=adapter_pin())
        m.opening.prepare(self,x,'zero')
        self.origin=codec.digest('os-instrument',x)
        signers=e.select(x['admission'],dict(seats={},absent=[]))
        env=dict(instrument=x,signatures=self.approve(x,signers))
        self.ledger=MixedLab(env,self.origin,edition,self.crypto)
        (root/'origin').write_bytes(codec.canonical(env))
        self.utc=1780000010
    def add_native(self,body,proof=None):
        who=body['actor']
        return L.envelope(body,wallet.sign_message(self.crypto,self.keys[who],L.tx_message(body)),
                          wallet.sign_message(self.crypto,self.keys[proof],L.proof_message(body)) if proof else None)
    def submit(self,item):
        pre=self.ledger.prepare_block([item])
        cert={'body':pre,'certificate':{n:wallet.sign_message(self.crypto,self.keys[n],self.ledger.finality_message(pre)) for n in m.VALIDATORS[:3]}}
        receipt=self.ledger.commit(cert)
        (self.root/str(self.ledger.height)).write_bytes(codec.canonical({'block':cert,'receipt':receipt,'state':self.ledger.state}))
        print('CERTIFIED',self.ledger.height,item['body']['kind'],flush=True)
        return receipt
    def restart(self):
        old=self.ledger
        env=e.read(self.root/'origin')
        m.opening.compare_prior(env,e.read(self.root/'opening-prior'))
        l=MixedLab(env,self.origin,self.edition)
        for h in range(1,old.height+1):
            row=e.read(self.root/str(h))
            receipt=l.commit(row['block'])
            e.check(row['state']==l.state and row['receipt']==receipt,'REPLAY_DIVERGENCE')
        e.check(l.tip==old.tip and l.state==old.state,'REPLAY_TIP')
        self.ledger=l

def main(root,source):
    t=Trial(root,e.manifest(source))
    print('LAB ORIGIN',t.origin,flush=True)
    # Founder personal owner transaction funds the ordinary independent provider.
    t.do('owner',{'ref':'lab-funding','recipient':'provider','amount':2000000,'fee':9})
    def reg(name,amount):
        policy=t.new(name)
        return t.ledger.transaction('sponsor_account','provider',{'account':name,'amount':amount,'fee':14,'policy':policy})
    v=reg('visitor1',900000)
    t.refuse('missing participant proof',lambda:t.ledger.prepare_block([t.add_native(v)]))
    t.submit(t.add_native(v,'visitor1'))
    a=reg('agentvisitor',900000)
    t.submit(t.add_native(a,'agentvisitor'))
    body=t.ledger.transaction('transfer','visitor1',{'to':'agentvisitor','amount':888,'fee':9})
    signed=t.add_native(body)
    t.submit(signed)
    paid=t.ledger.tip
    t.restart()
    e.check(t.ledger.tip==paid,'LOST_RECEIPT')
    t.refuse('replayed payment',lambda:t.ledger.prepare_block([signed]))
    bad=t.ledger.transaction('transfer','treasury',{'to':'visitor1','amount':1,'fee':9})
    t.refuse('direct treasury debit',lambda:t.ledger.prepare_block([t.add_native(bad)]),'PROTECTED_CONSTITUTIONAL_ACTOR')
    bad=t.ledger.transaction('sponsor_account','provider',{'account':'founder','amount':1,'fee':14,'policy':t.new('wrong-founder')})
    t.refuse('reserved role enrollment',lambda:t.ledger.prepare_block([t.add_native(bad,'wrong-founder')]),'PROTECTED_CONSTITUTIONAL_IDENTITY')
    bad=t.ledger.transaction('sponsor_account','provider',{'account':'badkey','amount':1,'fee':14,'policy':t.ledger.state['operating']['roles']['founder']})
    t.refuse('key collision',lambda:t.ledger.prepare_block([t.add_native(bad,'founder')]),'COMMON_OR_RETIRED_KEY')
    result=program.journey(t.ledger,'visitor1','agentvisitor',lambda b:t.submit(t.add_native(b)))
    t.do('observe')
    collision=t.ledger.transaction('sponsor_account','provider',{'account':'gov1','amount':1,'fee':14,'policy':t.new('prospective-collision')})
    t.refuse('future Governor identity conflict',lambda:t.ledger.prepare_block([t.add_native(collision,'prospective-collision')]),'PROTECTED_CONSTITUTIONAL_IDENTITY')
    for i in range(1,5):
        e.add(t,i,ready=(i==4))
    e.check(t.pd['first']==t.pd['retired']==t.ledger.height,'FIRST_GOVERNOR_HANDOFF')
    t.no('expired mandate cannot revive','terminate',reason='ALREADY_RETIRED')
    following=t.ledger.transaction('transfer','agentvisitor',{'to':'visitor1','amount':77,'fee':9})
    t.submit(t.add_native(following))
    t.restart()
    e.check(t.pd['first']==16,'HANDOFF_HEIGHT')
    e.check(t.ledger.height==17,'FINAL_HEIGHT')
    # A different origin with the same genesis policy is not sufficient:
    # admission signatures cover the exact signed instrument digest.
    env=e.read(root/'origin')
    tampered=deepcopy(env)
    tampered['instrument']['genesis']['name']=PREFIX+uuid4().hex
    t.refuse('tampered origin',lambda:MixedLab(tampered,t.origin,t.edition))
    t.refuse('ordinary stock ledger rejects zero roster',lambda:L.Ledger(env['instrument']['genesis']))
    # All newly enrolled actors are ordinary accounts only.
    reject=t.ledger.transaction('sponsor_account','provider',{'account':'gov1','amount':1,'fee':14,'policy':t.new('collision')})
    t.refuse('Governor identity conflict',lambda:t.ledger.prepare_block([t.add_native(reject,'collision')]),'PROTECTED_CONSTITUTIONAL_IDENTITY')
    e.check(t.ledger.state['accounts']['treasury']['balance']==m.OPENING['treasury'],'RESERVE_CHANGED')
    from sovereign_compute import native
    total=sum(a['balance'] for a in t.ledger.state['accounts'].values())+native.locked_supply(t.ledger.state)
    e.check(total==10**18,'SUPPLY_MISMATCH')
    import json
    summary={'origin':t.origin,'tip':t.ledger.tip,'height':t.ledger.height,'edition':t.edition,'adapter':adapter_pin(),
             'governor_handoff':t.pd['first'],'supply_atoms':str(total),'refusals':t.failures,'compute':result,
             'scope':'Single controller, disposable signatures, offline synthetic authority, no operational or financial admission.'}
    (root/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('FINAL',t.ledger.height,t.ledger.tip,'REFUSALS',len(t.failures),'SUPPLY_ATOMS',total,flush=True)
if __name__=='__main__':
    import sys
    main(Path(sys.argv[1]),Path(sys.argv[2]))
