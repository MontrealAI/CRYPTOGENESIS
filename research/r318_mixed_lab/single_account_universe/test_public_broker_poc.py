"""Fresh disposable native TEST participant journey; all keys ephemeral in test.
Neither broker nor test opens any network listener or AWS connection.
"""
from copy import deepcopy
from pathlib import Path
import tempfile,base64
from threading import Event
from concurrent.futures import ThreadPoolExecutor
from cryptogenesis import codec,crypto,wallet,ledger as L
from cryptogenesis.submission import MAX_ENVELOPE,MAX_ACTIVE,transaction_id
from transport_lab import MixedLab,Trial,verify_roster,verify_checkpoint,claim,ROSTER,CHECKPOINT,SCHEMA,WITNESSES,SEATS,e
from public_broker_poc import Broker,participant_id

class IsolatedFixture:
    def __init__(self,path,edition):
        self.t=Trial(path,edition)
        self.edition=edition
        self.policies={n:self.t.new(n) for n in WITNESSES}
        ins=dict(schema=SCHEMA,origin=self.t.origin,policies=self.policies)
        msg=ROSTER+codec.canonical(ins)
        self.roster=dict(instrument=ins,validators={n:wallet.sign_message(self.t.crypto,self.t.keys[n],msg) for n in SEATS},
            witnesses={n:wallet.sign_message(self.t.crypto,self.t.keys[n],msg) for n in WITNESSES})
        self.pin=verify_roster(self.t.ledger,self.roster)
        self.records=[]
        self.sign_count=0
        self.interrupt=False
        self.sign_started=Event()
        self.t.do('owner',{'ref':'local-public-broker-funding','recipient':'provider','amount':2000000,'fee':9})
        self.witness()
    def witness(self):
        h=self.t.ledger.height
        row=e.read(self.t.root/str(h))
        wanted=claim(self.t.ledger,self.pin)
        record=dict(claim=wanted,proof={n:wallet.sign_message(self.t.crypto,self.t.keys[n],CHECKPOINT+codec.canonical(wanted)) for n in WITNESSES[:2]})
        verify_checkpoint(self.t.ledger,record,self.roster,self.pin)
        self.records.append({'row':row,'checkpoint':record})
        (self.t.root/('witness-'+str(h))).write_bytes(codec.canonical(record))
    def history(self):
        l=self.t.ledger
        p={'bound':{'origin':self.t.origin,'edition':self.edition,'envelope':e.read(self.t.root/'origin')},
           'opening_prior':e.read(self.t.root/'opening-prior'),'roster':self.roster}
        return p,deepcopy(self.records),l,dict(origin_pin=self.t.origin,roster_pin=self.pin,head_pin=l.tip,height_pin=l.height,edition=self.edition)
    def sign_sponsor(self,body):
        assert body['kind']=='sponsor_account' and body['actor']=='provider' and body['payload']['amount']==900000
        self.sign_count+=1
        self.sign_started.set()
        return wallet.sign_message(self.t.crypto,self.t.keys['provider'],L.tx_message(body))
    def commit(self,item):
        self.t.submit(item);self.witness()
        if self.interrupt:
            self.interrupt=False
            raise ConnectionError('deliberately lost response after durable certificate')
    def restart(self):
        self.t.restart()
        self.records=[{'row':e.read(self.t.root/str(h)),'checkpoint':e.read(self.t.root/('witness-'+str(h)))} for h in range(1,self.t.ledger.height+1)]
    def broker(self): return Broker(self.history,self.commit,self.sign_sponsor,'provider',900000,1800028)

def client_policy(c):
    k=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS)
    return k,L.make_policy(k.values())
def query(b,policy,origin):
    return b.prepare(codec.canonical({'origin':origin,'policy':policy}))
def prove(c,k,offer):
    return codec.canonical({'body':offer['body'],'proof':wallet.sign_message(c,k,L.proof_message(offer['body']))})
def refuse(label,fn):
    try: fn()
    except (ValueError,KeyError,TypeError) as err: print('PASS reject',label,type(err).__name__,str(err)[:95],flush=True)
    else:raise AssertionError('accepted '+label)
def interrupted(fn):
    try:fn()
    except ConnectionError: pass
    else:raise AssertionError('response loss absent')
with tempfile.TemporaryDirectory(dir='tmp') as d:
    f=IsolatedFixture(Path(d)/'ephemeral-origin',e.manifest(Path('R3.18-source-commitments.json')))
    b=f.broker();c=crypto.OpenSSLCrypto()
    human,hpolicy=client_policy(c);agent,apolicy=client_policy(c)
    # Both clients independently retain their own recovery material, never sent to broker.
    human_backup=wallet.wallet_document(human)
    agent_backup=wallet.wallet_document(agent)
    ha,aa=participant_id(hpolicy),participant_id(apolicy)
    assert ha!=aa
    for lang in ('en','fr'):
        status,contract=b.route('GET','/v1/contract/'+lang)
        assert status==200 and contract['live_public'] is False
        assert ('not in the browser' if lang=='en' else 'pas dans le navigateur') in contract['scope']
    for _ in range(MAX_ACTIVE):assert b._slots.acquire(blocking=False)
    assert b.route('GET','/v1/contract/en')[0]==429
    for _ in range(MAX_ACTIVE):b._slots.release()
    assert b.route('GET','/v1/contract/en')[0]==200
    print('PASS existing protocol relay concurrency backpressure and retry',flush=True)
    assert b.route('GET','/v1/sign')[0]==404 and b.route('POST','/v1/role/exec',b'{}')[0]==404
    refuse('oversized request',lambda:b.prepare(b'x'*(MAX_ENVELOPE+1)))
    refuse('duplicate JSON field',lambda:b.prepare(b'{"origin":"x","origin":"y","policy":{}}'))
    refuse('cross-origin enrollment',lambda:query(b,hpolicy,'another-origin'))
    o=query(b,hpolicy,f.t.origin)
    assert o==query(b,hpolicy,f.t.origin) and f.sign_count==0
    altered=deepcopy(o);altered['body']['payload']['amount']+=1
    refuse('arbitrary sponsor amount',lambda:b.enroll(prove(c,human,altered)))
    refuse('wrong participant proof',lambda:b.enroll(prove(c,agent,o)))
    assert f.sign_count==0 and f.t.ledger.height==1
    exact_human=prove(c,human,o)
    competing=prove(c,agent,query(b,apolicy,f.t.origin))
    assert codec.loads(competing)['body']['nonce']==codec.loads(exact_human)['body']['nonce']
    f.interrupt=True
    with ThreadPoolExecutor(max_workers=2) as ex:
        first=ex.submit(b.enroll,exact_human)
        assert f.sign_started.wait(60)
        second=ex.submit(b.enroll,competing)
        interrupted(first.result)
        refuse('concurrent independently prepared same sponsor nonce',second.result)
    print('PASS one single-writer broker serializes competing signed possession requests; only one sponsor signature',flush=True)
    assert f.t.ledger.height==2 and f.sign_count==1
    f.restart(); b=f.broker()
    assert query(b,hpolicy,f.t.origin)['status']=='already-funded'
    hr=b.enroll(exact_human);assert hr['recovered'] and hr['receipt']['height']==2
    assert f.sign_count==1
    # Same policy replay cannot consume one more grant/signature.
    assert b.enroll(exact_human)==hr and f.sign_count==1
    mutated=b.enroll(exact_human);mutated['receipt']['height']=999
    assert b.enroll(exact_human)==hr and f.sign_count==1
    ar=b.enroll(prove(c,agent,query(b,apolicy,f.t.origin)))
    assert ar['receipt']['height']==3 and f.sign_count==2
    assert f.t.ledger.state['accounts'][ha]['balance']==900000
    assert f.t.ledger.state['accounts'][aa]['balance']==900000
    # Independently recover client-owned wallets, not a server secret.
    human=wallet.validate_wallet(human_backup,c);agent=wallet.validate_wallet(agent_backup,c)
    assert L.make_policy(human.values())==hpolicy and L.make_policy(agent.values())==apolicy
    body=f.t.ledger.transaction('transfer',ha,{'to':aa,'amount':888})
    signed=L.envelope(body,wallet.sign_message(c,human,L.tx_message(body)))
    invalid=deepcopy(signed);invalid['body']['chain_id']='bad'
    refuse('wrong-chain payment',lambda:b.submit(codec.canonical(invalid)))
    invalid=deepcopy(signed);invalid['body']['payload']['amount']=999
    refuse('altered signed payment',lambda:b.submit(codec.canonical(invalid)))
    invalid=deepcopy(signed);invalid['body']['actor']='provider'
    refuse('arbitrary sponsor transfer',lambda:b.submit(codec.canonical(invalid)))
    refuse('arbitrary signer kind',lambda:b.submit(codec.canonical(hr['receipt']['envelope'])))
    assert f.t.ledger.height==3
    raw=codec.canonical(signed);ident=transaction_id(signed)
    assert b.receipt(ident)['status']=='not-found'
    f.interrupt=True;interrupted(lambda:b.submit(raw))
    assert f.t.ledger.height==4
    f.restart();b=f.broker()
    payment=b.submit(raw);assert payment['recovered'] and payment['receipt']['id']==ident and payment['receipt']['height']==4
    assert b.receipt(ident)['receipt']==payment['receipt']
    assert b.submit(raw)==payment and f.t.ledger.height==4 and f.sign_count==2
    assert f.t.ledger.state['accounts'][ha]['balance']==900000-888-9
    assert f.t.ledger.state['accounts'][aa]['balance']==900888
    assert b.route('GET','/v1/receipt/'+'0'*64)[0]==404
    assert b.route('POST','/v1/enrollment/prove',b'{}')[0]==400
    # Native balance alone must not enlarge a previously approved sponsorship budget.
    assert f.t.ledger.state['accounts']['provider']['balance']==199972
    third,third_policy=client_policy(c)
    assert participant_id(third_policy) not in (ha,aa)
    before=f.t.ledger.state_commitment()
    refuse('distinct third policy after lawful grant budget exhausted',lambda:query(b,third_policy,f.t.origin))
    assert b.route('POST','/v1/enrollment/prepare',codec.canonical({'origin':f.t.origin,'policy':third_policy}))[0]==409
    assert f.t.ledger.state_commitment()==before and f.sign_count==2
    # Lawful separate top-up occurs, but it is not sponsor consent to enlarge this budget.
    f.t.do('owner',{'ref':'unallocated-provider-topup','recipient':'provider','amount':2000000,'fee':9});f.witness()
    assert f.t.ledger.state['accounts']['provider']['balance']>=900014
    f.restart();b=f.broker();before=f.t.ledger.state_commitment()
    refuse('fresh balance does not enlarge approved grant budget',lambda:query(b,third_policy,f.t.origin))
    assert f.t.ledger.state_commitment()==before and f.sign_count==2 and f.t.ledger.height==5
    assert b.enroll(exact_human)['receipt']==hr['receipt']
    print('PASS exact 1,800,028-atom approved grant budget conserved; 2 distinct grants incl native fees; third refused before signer both before/after provider top-up and broker restart',flush=True)
    print('PASS fresh disposable exact TEST origin, human and AI wallet proof, two one-time native grants, original transfer receipt H4, same wallet recovery, lost response and restart without duplicate, both languages contract, invalid/oversized rejection, no actual elapsed day or public browser verification',flush=True)

