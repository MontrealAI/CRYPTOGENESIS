"""Private additive TEST profile. No peer discovery, public service or live asset."""
from copy import deepcopy
from pathlib import Path
from cryptogenesis import ledger as L, node, wallet, wallet_sdk
from cryptogenesis.codec import digest, canonical, loads
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.submission import transaction_id
from . import monetary as m
from .role import ROLE

PROFILE='necessity-quorum-valueless-4seat'
V=['V1','V2','V3','V4','V5','V6','V7']
G=['G1','G2','G3','G4']
BASE=['seat-owner','seat-custody','rights-holder','personal','fee-recipient',*m.RECOGNIZED,'operator','F.first-holder','F.authorized-successor',
      'verified-ground','competent-resolution','independent-record-1','independent-record-2',
      'recover-determination','succeed-determination',*m.VOTES['R']]
def check(ok,why):
    if not ok: raise ValueError(why)
def rules():
    return dict(profile=PROFILE,precision=9,ceiling=10**18,caps=m.C,rc9='785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa',
                agreement='PQ-pair-5of7-v3',journal=m.sha(Path(__file__).with_name('journal.py').read_bytes()),adapter=m.sha(Path(__file__).read_bytes()),law=m.sha(Path(m.__file__).read_bytes()),reference=m.PIN)
def make(policies,validators,catalog,stage='post-G'):
    acc={a:dict(balance=52200000000000000 if a=='personal' else 0,policy=policies[a]) for a in BASE}
    return dict(rules=rules(),stage=stage,catalog=catalog,base=L.make_genesis(acc,validators,PROFILE,pq_only=True,validator_replacement=True,
                governors={g:policies[g] for g in G} if stage=='post-G' else None))
def account(role):
    if role.startswith(('beneficiary/','sponsor/')):return role.split('/')[1]
    return role.replace('/','.')
def sign_bytes(role,body):
    return canonical([PROFILE,'approval',role,body])
class Ledger(L.Ledger):
    def __init__(self,genesis,crypto=None):
        g=deepcopy(genesis)
        b=g['base']
        check(g['stage'] in ('post-G','dormant') and set(b['validators'])==set(V),'stage or validators')
        pol={a:x['policy'] for a,x in b['accounts'].items()}|b.get('governors',{})
        check(canonical(g)==canonical(make(pol,b['validators'],g['catalog'],g['stage'])),'opening or profile')
        check(all(p['threshold']==2 and set(p['keys'])==set(L.PQ_ONLY_ALGORITHMS) for p in [*pol.values(),*b['validators'].values()]),'dual signatures')
        super().__init__(b,crypto=crypto)
        self._chain_id=self._tip=digest('necessity-test-genesis',g)
        self._genesis=dict(b,necessity_profile=g)
        self._state['necessity']=m.new('hybrid',m.identity(g),g['catalog'])
        self.reconcile(self._state)
    @property
    def genesis(self):return deepcopy(self._genesis["necessity_profile"])
    @property
    def book(self):return deepcopy(self._state['necessity'])
    def reconcile(self,state):
        st=state['necessity']
        m.invariant(st)
        balances={k:v['balance'] for k,v in state['accounts'].items()}
        check(balances=={k:st['wallets'].get(k,0) for k in BASE},'native accounts')
        check(sum(balances.values())+st['matched_locked']+st['fees_locked']==sum(st['issued'].values())<=10**18,'conservation')
    def order(self,act):
        st=self.book
        return dict(chain_id=self.chain_id,height=self.height+1,parent=self.tip,authority=st['authority'],custody=st['custody'],action=act)
    def approvals(self,act):
        check(self._genesis["necessity_profile"]["stage"]=='post-G','dormant')
        st=self.book
        check(act['kind'] in ('book','accept','deliver','settle','loss','recover','contest','resolve','succeed','cancel'),'unsupported')
        if act['kind']=='book':m.validate_terms(st,act['key'])
        return m.projection(st,self.tip,act)
    def _execute(self,transactions,height,**kw):
        check(self._genesis["necessity_profile"]["stage"]=='post-G','dormant')
        check(type(transactions)==list and len(transactions)==1 and height==self.height+1,'single order')
        item=transactions[0]
        body=item['body']
        state=self.state
        st=state['necessity']
        if body.get('kind')=='handoff':handoff(self,state,item,height)
        elif body.get('kind')=='transfer':
            a=body['actor']
            p=body['payload']
            check(a in m.RECOGNIZED and p['to'] in m.RECOGNIZED and a!=p['to'],'worker payment only')
            check(body['valid_until']==height,'exact height')
            self._apply(state,item,height)
            st['payments'].append({'from':a,'to':p['to'],'amount':p['amount'],'height':height,'id':transaction_id(item)})
            for k in (a,p['to']):st['wallets'][k]=state['accounts'][k]['balance']
            st['version']+=1
        else:
            check(set(item)=={'body','signatures'} and 'action' in body,'order schema')
            act=body['action']
            check(canonical(body)==canonical(self.order(act)),'stale or wrong order')
            projection=self.approvals(act)
            sig=item['signatures']
            check(type(sig)==dict and set(sig)<=set(projection['assents']),'unrecognized role')
            projection['assents']={r:projection['assents'][r] for r in sig}
            m.compare_auth(st,projection)
            for r,s in sig.items():
                policy=state['governors'][r] if r in G else state['accounts'][account(r)]['policy']
                self._authorize(policy,s,sign_bytes(r,body),state['retired_families'],all_keys=True)
            new=state['necessity']=m.transition(st,self.tip,projection)
            for a,v in new['wallets'].items():state['accounts'][a]['balance']=v
        check(state['necessity']['version']==height,'order count')
        self.reconcile(state)
        canonical(state)
        return state
    def finality_message(self,*a,**kw):
        raise ValueError('direct votes disabled')
    def commit(self,record):
        canonical(record)
        check(type(record) is dict and set(record)=={'body','prevote','precommit'},'proof pair required')
        body=record['body']
        state,receipt=self._preview(body)
        verify_pair(self,record)
        self._state=state
        self._proposal_execution=None
        self._height=body['height']
        self._tip=receipt['block_hash']
        return receipt

from qualification.round_transcript import _Rules,DOMAIN
class Context(_Rules):
    """Use the RC9 phase transcript and roster. The outer origin commits to the new rule."""
    def __init__(self,l,b):
        check(type(l) is Ledger and l.genesis['stage']=='post-G','wrong parent')
        l.validate_proposal(b)
        self.ledger=l
        self.proposals=(L.block_id(b),)
        self.state={k:l._state[k] for k in ('validators','retired_families','epoch')}
        self.anchor=dict(chain_id=l.chain_id,height=l.height+1,parent=l.tip,epoch=self.state['epoch'],
            roster=digest('research-round-roster-v1',{k:self.state[k] for k in ('validators','retired_families')}))
    def proof(self,p,phase):
        check(type(p) is dict and p.get('phase')==phase,'wrong phase')
        check(type(p.get('round')) is int and p['round']>=0,'round number')
        self.verify(p)

def verify_pair(l,record):
    r=Context(l,record['body'])
    if record['body']['transactions'][0]['body'].get('kind')=='handoff':
        for phase in ['prevote','precommit']:check('V5' not in record[phase]['signatures'],'outgoing recused')
    r.proof(record['prevote'],'prevote')
    r.proof(record['precommit'],'precommit')
    check(record['prevote']['round']==record['precommit']['round'],'mixed rounds')

def replay(g,records,expected):
    l=Ledger(g)
    check(l.chain_id==expected['origin'],'origin pin')
    check(type(expected['height']) is int and expected['height']==len(records),'length')
    for record in records:l.commit(record)
    check(canonical(pin(l))==canonical(expected),'head pin')
    return l

def pin(l):
    return dict(origin=l.chain_id,tip=l.tip,height=l.height,root=l.state_commitment())
def snapshot(l):
    s=l.book
    return dict(pin=pin(l),wallets=s['wallets'],accounts={a:v['balance'] for a,v in l.state['accounts'].items()},
                amounts=m.amounts(s),orders={k:[v['status'],v['holds']] for k,v in s['jobs'].items()},
                receipts=s['transfers'],lost=s['lost'],office=s['office'],payments=s['payments'])

def handover(l,suggestions,preferred,number):
    """A stable proposer prefers the highest disclosed valid prevote certificate.
    Signers check their own locks. Missing evidence can block progress."""
    check(type(number) is int and number>=0,'bad round')
    l.validate_proposal(preferred)
    selected=preferred
    floor=-1
    carry=None
    for rec in suggestions:
        b,p=rec['body'],rec['proof']
        r=Context(l,b)
        r.proof(p,'prevote')
        n=p['round']
        check(n<number,'not prior')
        if n==floor:check(L.block_id(b)==L.block_id(selected),'contradictory certificates')
        if n>floor:floor,selected,carry=n,b,p
    return dict(body=selected,round=number,phase='prevote',proof=carry)

# Single synthetic consented retirement. Preconditions are fixture attestations.
ENDORSE=['F.first-holder','operator','seat-owner','seat-custody','rights-holder',
         'verified-ground','competent-resolution','independent-record-1','independent-record-2',
         'G1','G2','G3','R1','R2','R3','V5','V8']
def case(l):
    s=l._state
    st=l.book
    check(l.height==7 and s['epoch']==0 and st['office']=='first-holder'
          and not st['lost'] and st['custody']==st['authority']==1,'inactive handoff window')
    check(st['jobs']['d']['status']=='earned' and not st['jobs']['d']['holds'],'claim prerequisite')
    op=l.transaction('replace_validator','governance',
        dict(outgoing='V5',incoming='V8',policy=l.genesis['catalog']['standby']),valid_for=1)
    return dict(kind='handoff',change=op,head=pin(l),class_id='C-TEST',expires=8,
        policy=PROFILE,proposer='operator',executor='operator',authority=1,custody=1,
        basis='agreed retirement TEST',notice='fixture-reviewed',grounds='end-of-term',
        due_process='fixture-complete',objections=[],assents=ENDORSE,
        generations=dict(G=1,R=1),electorates=dict(G=G,R=m.VOTES['R']),
        required=dict(G=3,R=3,V=5),excluded=['G4','R4','V5'],standby='V8')
def endorse(l,keys):
    b=case(l)
    def sig(a,msg):return wallet.sign_message(OpenSSLCrypto(),keys[a],msg)
    return dict(consents={a:sig(a,sign_bytes(a,b)) for a in ENDORSE if a in keys},
        approvals={a:sig(a,L.tx_message(b['change'])) for a in G[:3] if a in keys},
        proof=sig('V8',L.proof_message(b['change'])) if 'V8' in keys else {})
def handoff(l,state,item,h):
    check(set(item)=={'body','consents','approvals','proof'},'handoff fields')
    b=case(l)
    check(canonical(item['body'])==canonical(b),'wrong case or parent')
    check(set(item['consents'])==set(ENDORSE) and set(item['approvals'])==set(G[:3]),'consent set')
    for a in ENDORSE:
        policy=(b['change']['payload']['policy'] if a=='V8' else state['validators'][a] if a=='V5'
                else state['governors'][a] if a in G else state['accounts'][a]['policy'])
        l._authorize(policy,item['consents'][a],sign_bytes(a,b),state['retired_families'],all_keys=True)
    l._apply(state,L.envelope(b['change'],proof=item['proof'],approvals=item['approvals']),h)
    check(set(state['validators'])==set(V)-{'V5'}|{'V8'} and state['epoch']==1
          and state['retired_validators']==['V5'],'roster')
    state['necessity']['version']+=1
