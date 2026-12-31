"""MILLENNIUM Ω modeled constitutional time: new, varied signed TEST campaign.
No native certified wall-clock time, independent administration or live scale claim.
Compact per-height proof retains full signed blocks, receipts and state commitments.
"""
from pathlib import Path
from random import Random
import argparse,json
from cryptogenesis import codec,ledger as L,wallet
from research.operational_sovereignty.engine import exercise as e,model as m
from century_lab import CenturyTrial,utc,date_of,handoff_data,need
from membership_lab import BoundLedger
from sovereign_compute import native

# Large *documentary* summaries are not protocol messages. Preserve exact
# canonical JSON ordering without applying the native wire item bound to a report.
def report_bytes(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')

SEED=3027
def schedule():
    rng=Random(SEED);events={}
    for name,step in [('obligation',(9,16)),('replacement',(22,43)),('restoration',(28,48))]:
        n=rng.randint(*step)
        while n<=1000:
            events.setdefault(n,[]).append(name)
            n+=rng.randint(*step)
    # Deliberate correlated end-of-era overlap, with predeclared varied order.
    for n,order in [(100,['restoration','obligation','replacement']),
                   (250,['replacement','restoration','obligation']),
                   (500,['obligation','replacement','restoration']),
                   (750,['restoration','replacement','obligation']),
                   (1000,['replacement','obligation','restoration'])]:
        events[n]=order
    for n,items in events.items():
        if n not in (100,250,500,750,1000):rng.shuffle(items)
    return events

class MillenniumTrial(CenturyTrial):
    def submit(self,item,interrupt=False,**kw):
        h=self.ledger.height+1;body=self.ledger.prepare_block([item]);roster=sorted(self.ledger.state['validators'])
        cert={n:wallet.sign_message(self.crypto,self.keys[n],self.ledger.finality_message(body)) for n in roster[:self.ledger.quorum]}
        block=dict(body=body,certificate=cert)
        if interrupt:self.refuse('native subquorum rejected',lambda:self.ledger.commit(dict(body=body,certificate=dict(list(cert.items())[:-1]))))
        receipt=self.ledger.commit(block);s=self.ledger.state
        balances={k:a['balance'] for k,a in s['accounts'].items()}
        need(sum(balances.values())+native.locked_supply(s)==10**18,'CONSERVATION')
        need(s['operating']['first'] is None or s['operating']['retired'] is not None,'FOUNDING_NOT_RETIRED')
        (self.root/str(h)).write_bytes(codec.canonical(dict(block=block,receipt=receipt,state_root=self.ledger.state_commitment(),balances=balances)))
        self.events.append(dict(height=h,utc=s['operating']['clock'],action=item['body'].get('action',item['body']['kind']),
                     certifiers=list(cert),tip=self.ledger.tip,revision=s['operating']['revision'],roster=sorted(s['validators']),recovery=s['operating']['coverage']))
        print('MILLENNIUM_CERTIFIED',h,date_of(s['operating']['clock']),self.events[-1]['action'],flush=True)
        return receipt
    def replay(self):
        l=BoundLedger(self.bound)
        for h in range(1,self.ledger.height+1):
            r=e.read(self.root/str(h));receipt=l.commit(r['block'])
            need(l.state_commitment()==r['state_root'] and receipt==r['receipt'] and {k:a['balance'] for k,a in l.state['accounts'].items()}==r['balances'],'REPLAY_DIVERGENCE')
        need(l.state==self.ledger.state and l.tip==self.ledger.tip,'REPLAY_TIP')
        return l


# Disposably PUBLIC derivable fixtures, never custody/security qualification.
# Preserve complete signed records across interruption; no secret key backup.
import base64, hashlib, os
from uuid import uuid4
from time import monotonic
from cryptogenesis import crypto
from copy import deepcopy
from millennium_lab_report_v2 import MillenniumTrial as OriginalTrial
SUITES={'ml-dsa-65':('ML-DSA-65',32),'slh-dsa-sha2-128f':('SLH-DSA-SHA2-128f',48)}
def fixture_key(backend,label,index,name,suite):
    openssl,n=SUITES[suite]
    public_seed=hashlib.shake_256(codec.canonical(['PUBLIC-DISPOSABLE-TEST-ONLY-MILLENNIUM-V5',label,index,name,suite])).hexdigest(n)
    pem=backend.memory.generate(openssl,[('hexseed',public_seed)]) if backend.memory is not None else backend._run(['genpkey','-algorithm',openssl,'-pkeyopt','hexseed:'+public_seed,*backend._provider_options()]).stdout
    pub=base64.b64encode(backend._private_public_bytes(pem)).decode('ascii')
    need(backend.validate_public_key(suite,pub),'FIXTURE_PUBLIC_KEY')
    return crypto.KeyPair(suite,pem,pub)
def fixture_keys(backend,label,index,name):
    return {suite:fixture_key(backend,label,index,name,suite) for suite in SUITES}
def identity(keys):
    return sorted((s,k.public_key) for s,k in keys.items())
def atomic(path,data):
    tmp=path.with_name(path.name+'.tmp')
    with tmp.open('wb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
class ResumableTrial(OriginalTrial):
    def __init__(self,root,edition):
        meta=root/'public-fixture.json';self.descriptors=[]
        if not root.exists():
            self.label=uuid4().hex
            super().__init__(root,edition)
            inventory={n:next(i for i,(_,_,ids) in enumerate(self.descriptors) if ids==identity(keys)) for n,keys in self.keys.items()}
            initial=dict(schema='PUBLIC-DISPOSABLE-TEST-ONLY-MILLENNIUM-V5',label=self.label,edition=edition,origin=self.origin,
                initial_generation=[dict(name=n,version=v) for n,v,_ in self.descriptors],inventory=inventory)
            atomic(root/'bound.json',codec.canonical(self.bound));atomic(meta,codec.canonical(initial))
            print('PUBLIC_FIXTURE_ORIGIN',self.origin,flush=True)
            return
        saved=e.read(meta);need(saved['schema']=='PUBLIC-DISPOSABLE-TEST-ONLY-MILLENNIUM-V5' and saved['edition']==edition,'FIXTURE_META')
        self.label=saved['label'];self.root=root;self.edition=edition;self.profile='constitutional-test';self.zero=monotonic()
        self.crypto=crypto.OpenSSLCrypto();self.keys={};self.events=[];self.failures=[];self.links={};self.observations=[];self.utc=1780000010
        self.bound=e.read(root/'bound.json');self.origin=self.bound['origin'];need(self.origin==saved['origin'],'FIXTURE_ORIGIN')
        self.ledger=BoundLedger(self.bound,self.crypto)
        generated=[]
        for idx,desc in enumerate(saved['initial_generation']):
            ks=fixture_keys(self.crypto,self.label,idx,desc['name']);self.descriptors.append((desc['name'],desc['version'],identity(ks)));generated.append(ks)
        self.keys={n:generated[i] for n,i in saved['inventory'].items()}
        print('RESUMING_EXACT_ORIGIN',self.origin,'existing',len([p for p in root.iterdir() if p.name.isdecimal()]),flush=True)
    def new(self,n,version=1):
        need(n not in self.keys,'DUPLICATE_FIXTURE_KEY')
        keys=fixture_keys(self.crypto,self.label,len(self.descriptors),n)
        self.descriptors.append((n,version,identity(keys)))
        self.keys[n]=keys
        return L.make_policy(keys.values(),version=version)
    def submit(self,item,interrupt=False,**kw):
        h=self.ledger.height+1;p=self.root/str(h)
        if p.is_file():
            row=e.read(p);block=row['block'];old,=block['body']['transactions']
            need(old['body']==item['body'],'EXISTING_INTENT_DIVERGENCE')
            need(set(old)==set(item) and set(old['signatures'])==set(item['signatures']),'EXISTING_SIGNER_DIVERGENCE')
            if interrupt:
                cert=block['certificate']
                self.refuse('native subquorum rejected',lambda:self.ledger.commit(dict(body=block['body'],certificate=dict(list(cert.items())[:-1]))))
            receipt=self.ledger.commit(block);s=self.ledger.state
            balances={k:a['balance'] for k,a in s['accounts'].items()}
            need(receipt==row['receipt'] and balances==row['balances'] and self.ledger.state_commitment()==row['state_root'],'EXISTING_REPLAY')
            need(sum(balances.values())+native.locked_supply(s)==10**18,'EXISTING_CONSERVATION')
            self.events.append(dict(height=h,utc=s['operating']['clock'],action=item['body'].get('action',item['body']['kind']),
                   certifiers=sorted(block['certificate']),tip=self.ledger.tip,revision=s['operating']['revision'],roster=sorted(s['validators']),recovery=s['operating']['coverage']))
            if h%50==0:print('EXACT_PREFIX_REPLAY',h,flush=True)
            return receipt
        body=self.ledger.prepare_block([item]);roster=sorted(self.ledger.state['validators'])
        cert={n:wallet.sign_message(self.crypto,self.keys[n],self.ledger.finality_message(body)) for n in roster[:self.ledger.quorum]}
        block=dict(body=body,certificate=cert)
        if interrupt:self.refuse('native subquorum rejected',lambda:self.ledger.commit(dict(body=body,certificate=dict(list(cert.items())[:-1]))))
        receipt=self.ledger.commit(block);s=self.ledger.state;balances={k:a['balance'] for k,a in s['accounts'].items()}
        need(sum(balances.values())+native.locked_supply(s)==10**18,'CONSERVATION')
        need(not p.exists(),'SIGNED_HEIGHT_EXISTS')
        atomic(p,codec.canonical(dict(block=block,receipt=receipt,state_root=self.ledger.state_commitment(),balances=balances)))
        self.events.append(dict(height=h,utc=s['operating']['clock'],action=item['body'].get('action',item['body']['kind']),certifiers=list(cert),tip=self.ledger.tip,revision=s['operating']['revision'],roster=sorted(s['validators']),recovery=s['operating']['coverage']))
        print('MILLENNIUM_CERTIFIED',h,date_of(s['operating']['clock']),self.events[-1]['action'],flush=True)
def campaign(root,source,limit=1000):
    t=ResumableTrial(root,e.manifest(source));need(not t.links,'DIRECT_SCOPE')
    need(e.read(root/'bound.json')==t.bound,'BOUND_READBACK')
    work=schedule();schedule_bytes=codec.canonical({str(y):v for y,v in sorted(work.items())}); schedule_path=root/'schedule.json';
    if schedule_path.exists():need(schedule_path.read_bytes()==schedule_bytes,'SCHEDULE_READBACK')
    else:atomic(schedule_path,schedule_bytes)
    t.utc=utc(2027)
    t.do('owner',dict(ref='origin-fund',recipient='provider',amount=10000000,fee=9))
    for name in ('centuryvisitor','centuryagent'):
        pol=t.new(name);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=2000000,fee=14,policy=pol)),name))
    for i in range(1,5):e.add(t,i,ready=(i==4))
    need(t.pd['first']==t.pd['retired']==7,'FIRST_G')
    old_signed=t.add_native(t.ledger.transaction('transfer','centuryvisitor',dict(to='centuryagent',amount=888,fee=9)));t.submit(old_signed)
    original=t.ledger.tip;annual=[];claims=[];retirements=[];restorations=[]
    def summary(n):
        return dict(scope='PUBLIC DERIVABLE DISPOSABLE FIXTURE KEYS. Millennium common-admin signed modeled-UTC direct native TEST; no claim of secret-key custody, adversarial signer identity, operational adoption, or physical scale',
                    start=2027,end=2027+n,years=n,origin=t.origin,tip=t.ledger.tip,height=t.ledger.height,
                    initial_payment_tip=original,annual=annual,events=t.events,refusals=t.failures,
                    first=t.pd['first'],retired=t.pd['retired'],recovery_generations=t.pd['coverage']-1,
                    validator_replacements=len(t.pd['membershipHistory']),retired_validators=t.ledger.state['retired_validators'],
                    settled_claims=sum(c['status']=='paid' for c in t.pd['claims'].values()),claims=claims,retirements=retirements,restorations=restorations,
                    final_supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
    for n in range(1,limit+1):
        t.utc=utc(2027+n);t.do('observe')
        annual.append(dict(year=2027+n,height=t.ledger.height,tip=t.ledger.tip,utc=t.utc))
        for choice in work.get(n,[]):
            if choice=='obligation':
                t.refuse('old participant payment duplicate',lambda:t.ledger.prepare_block([old_signed]))
                i=len(claims);a,b=('centuryvisitor','centuryagent') if i%2==0 else ('centuryagent','centuryvisitor')
                t.submit(t.add_native(t.ledger.transaction('transfer',a,dict(to=b,amount=17+n,fee=9))))
                independent=i%2==0
                payer=m.PAYERS[i%4];g=e.terms('claim'+str(n),payer,until=t.ledger.height+16,independent=independent)
                t.do('mandate',e.mandate(g,until=t.ledger.height+25,ceiling=436))
                t.do('authorize',g);ref='work'+str(n);t.do('earn',e.order(g,ref))
                due=m.next_effect(t.pd['claims'][ref]);t.do('loss',dict(seats=['gov1','gov2']))
                t.no('no revival during absence','terminate',reason='ALREADY_RETIRED')
                if independent:
                    t.do('settle',due);t.do('return',dict(seats=['gov1','gov2']))
                else:
                    t.no('dependent settlement must hold during loss','settle',due,reason='NO_AUTHORITY')
                    t.do('return',dict(seats=['gov1','gov2']));t.do('settle',due)
                t.no('duplicate settled obligation','settle',due)
                need(t.pd['claims'][ref]['status']=='paid','OBLIGATION')
                claims.append(dict(year=2027+n,independent=independent,claim=ref,payer=payer,paid=t.pd['claims'][ref]['paid']))
            elif choice=='replacement':
                old=sorted(t.ledger.state['validators'],key=lambda s:int(s[1:]))[0];inc='v'+str(5+len(retirements))
                d=handoff_data(old,inc,t.new(inc))
                t.refuse('missing incoming possession',lambda:t.ledger.prepare_block([t.handoff(d,('incoming',))]))
                prev=t.ledger.state['accounts'];t.submit(t.handoff(d),interrupt=True)
                need(prev==t.ledger.state['accounts'] and old in t.ledger.state['retired_validators'],'MEMBERSHIP_PROPERTY')
                body=t.ledger.prepare_block([t.item('observe')])
                vote=dict(validator=old,block_id=L.block_id(body),signatures=wallet.sign_message(t.crypto,t.keys[old],t.ledger.finality_message(body)))
                t.refuse('retired signer on successor parent',lambda:t.ledger.validate_vote(body,vote))
                retirements.append(dict(year=2027+n,height=t.ledger.height,outgoing=old,incoming=inc))
                t.utc-=1;t.no('calendar rollback','observe');t.utc+=1
            elif choice=='restoration':
                prev={k:t.ledger.state['accounts'][k]['balance'] for k in m.PAYERS}
                t.recover('year'+str(n),disappear=True)
                need(prev=={k:t.ledger.state['accounts'][k]['balance'] for k in m.PAYERS},'RECOVERY_PROPERTY')
                restorations.append(dict(year=2027+n,height=t.ledger.height,coverage=t.pd['coverage']))
            else:raise ValueError(choice)
        if n%100==0 or n==limit:
            ck=root/f'checkpoint-{n}.json';report=summary(n)
            if ck.is_file():
                old=json.loads(ck.read_bytes());need(report_bytes(old)==ck.read_bytes(),'CHECKPOINT_CANONICAL');need(old['height']==report['height'] and old['tip']==report['tip'] and old['origin']==report['origin'] and old['annual']==report['annual'],'IMMUTABLE_CHECKPOINT')
            else:atomic(ck,report_bytes(report))
            print('MILLENNIUM_CHECKPOINT',n,'years',t.ledger.height,flush=True)
    need(t.pd['clock']==utc(2027+limit),'FINAL_CLOCK')
    if limit==1000:atomic(root/'summary.json',report_bytes(summary(1000)))
    t.replay();print('MILLENNIUM_PRODUCER_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);p.add_argument('--limit',type=int,default=1000);a=p.parse_args();need(1<=a.limit<=1000,'HORIZON');campaign(a.root,a.source,a.limit)
