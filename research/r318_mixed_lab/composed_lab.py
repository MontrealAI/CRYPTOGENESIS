"""Source-bound composed recovery and seven-process laboratory, no field or production authority."""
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
from research.genesis_test.constitutional_experiment.newnet import program
from mixed_r318 import Trial, genesis_for
import mixed_r318, recovery_profile, transport_lab
from transport_lab import need, NetworkTrial, SEATS, WITNESSES

PREFIX='SOVEREIGN-R318-LOCAL-COMPOSED-TEST-'
PROOF=b'R318/composed/checkpoint-possession/1\0'
CHECKPOINT=b'R318/composed/checkpoint/1\0'
FRESHNESS=b'R318/composed/freshness/1\0'
def pin():
    return sha256(codec.canonical([recovery_profile.pin(),sha256(Path(transport_lab.__file__).read_bytes()).hexdigest(),sha256(Path(__file__).read_bytes()).hexdigest()])).hexdigest()

class ComposedLab(recovery_profile.RecoveryLab):
    def __init__(self,envelope,origin,edition,crypto=None):
        L._object(envelope,{'instrument','signatures','checkpoint_proofs'})
        x=deepcopy(envelope['instrument'])
        L._object(x,{'genesis','roles','edition','profile','build','terms','admission','opening','adapter','checkpoint_policies'})
        g=x['genesis']
        m.require(x['adapter']==pin() and x['edition']==edition==m.EDITION
            and origin==codec.digest('os-instrument',x) and x['profile']=='constitutional-test'
            and x['build']==m.build() and codec.canonical(x['terms'])==codec.canonical(m.TERMS)
            and x['admission']==m.opening_rule('zero') and m.opening.mode(x)=='zero','UNTRUSTED_COMPOSED_LAB')
        m.require(re.fullmatch(PREFIX+r'[a-f0-9]{32}',g['name'])
            and g==genesis_for(g['accounts'],g['validators'],g['name'])
            and set(g['validators'])==set(m.VALIDATORS)
            and {k:a['balance'] for k,a in g['accounts'].items()}==m.OPENING,'BAD_COMPOSED_ORIGIN')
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

class BoundLedger(ComposedLab):
    def __init__(self, genesis, crypto=None):
        L._object(genesis,{'envelope','edition','origin'})
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)

class BoundStore(Store):
    _ledger_type=BoundLedger



def roster_pin(ledger):
    policies=L._object(ledger.state['operating']['checkpoints'],set(WITNESSES))
    return codec.digest('composed-consensus-witness-policies', policies)

def claim(ledger,pin):
    need(pin==roster_pin(ledger),'CONSENSUS_WITNESS_PIN')
    return dict(origin=ledger.chain_id,roster=pin,height=ledger.height,tip=ledger.tip,state=ledger.state_commitment())

def verify_checkpoint(ledger,record,roster,pin):
    L._object(record,{'claim','proof'})
    need(record['claim']==claim(ledger,pin),'CHECKPOINT_MISMATCH')
    proof=L._object(record['proof'])
    need(len(proof)==2 and set(proof)<=set(WITNESSES),'CHECKPOINT_QUORUM')
    for name,signature in proof.items():
        ledger._authorize(ledger.state['operating']['checkpoints'][name],signature,
                           CHECKPOINT+codec.canonical(record['claim']),[],all_keys=True)

def nonce_valid(nonce):
    return isinstance(nonce,str) and re.fullmatch(r'[0-9a-f]{64}',nonce) is not None

def verify_fresh(ledger,record,nonce):
    L._object(record,{'claim','nonce','proof'})
    need(nonce_valid(nonce) and nonce==record['nonce'],'FRESHNESS_NONCE_MISMATCH')
    need(record['claim']==claim(ledger,roster_pin(ledger)),'FRESHNESS_HEAD_MISMATCH')
    proof=L._object(record['proof'])
    need(len(proof)==2 and set(proof)<=set(WITNESSES),'FRESHNESS_QUORUM')
    for name,signature in proof.items():
        ledger._authorize(ledger.state['operating']['checkpoints'][name],signature,
                           FRESHNESS+codec.canonical([record['claim'],nonce]),[],all_keys=True)

def accept_fresh(root,ledger,record,nonce):
    verify_fresh(ledger,record,nonce)
    f=root/f'fresh-accepted-{nonce}.json'
    # A single requester is the only writer; O_EXCL also refuses a duplicate
    # claimant racing that writer. fsync before success and fail closed on crash.
    try:
        with f.open('xb') as out:
            out.write(codec.canonical(record)); out.flush(); os.fsync(out.fileno())
    except FileExistsError:
        raise ValueError('FRESHNESS_REPLAY')
    fd=os.open(root,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)

def worker(name,path,bound,keys,authkey,roster,ready):
    os.umask(0o077)
    store=None
    try:
        store=BoundStore(path,bound,validator=name if name in SEATS else None,
                         keys=keys if name in SEATS else None)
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
                            need(name in SEATS,'NOT_VALIDATOR')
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


class ComposedTrial(NetworkTrial):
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
        self.ledger=ComposedLab(env,self.origin,edition,self.crypto)
        (root/'origin').write_bytes(codec.canonical(env))
        self.utc=1780000010
        self.bound=dict(envelope=env,edition=self.edition,origin=self.origin)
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
    def submit(self,item,interrupt=False):
        h=self.ledger.height+1
        pre=self.ledger.prepare_block([item])
        voters=[n for n in SEATS if n in self.links]
        need(len(voters)>=self.ledger.quorum,'OFFLINE_QUORUM')
        votes={}
        for seat in voters[:self.ledger.quorum]:
            v=self.request(seat,'vote',body=pre)
            self.ledger.validate_vote(pre,v)
            votes[seat]=v['signatures']
            if h==4 and seat==voters[1]:
                # Kill the process after the durable signature has been returned.
                self.stop(seat,crash=True)
                self.start(seat)
                same=self.request(seat,'vote',body=pre)
                need(same==v,'DURABLE_VOTE_CHANGED')
                alternative=self.ledger.transaction('transfer','visitor1',{'to':'agentvisitor','amount':889,'fee':9})
                alt=self.ledger.prepare_block([self.add_native(alternative)])
                self.network_refuse('conflicting vote after process crash',
                    lambda:self.request(seat,'vote',body=alt),'durably locked')
                self.observations.append('exact durable vote recovered')
        cert=dict(body=pre,certificate=votes)
        if h==4 or interrupt:
            partial=dict(body=pre,certificate=dict(list(votes.items())[:2]))
            self.network_refuse('two-validator certificate refused',
                lambda:self.request(voters[0],'commit',block=partial),'approvals are required')
        receipt=self.ledger.commit(cert)
        (self.root/str(h)).write_bytes(codec.canonical(dict(block=cert,receipt=receipt,state=self.ledger.state)))
        for name in list(self.links):
            self.request(name,'commit',block=cert)
            need(self.request(name,'status')==claim(self.ledger,self.roster_pin),'PROCESS_DISAGREEMENT')
        want=claim(self.ledger,self.roster_pin)
        proofs={}
        active=[n for n in WITNESSES if n in self.links]
        need(len(active)>=2,'WITNESS_QUORUM_UNAVAILABLE')
        for name in active[:2]:
            result=self.request(name,'checkpoint',claim=want)
            need(result['claim']==want,'BAD_WITNESS_HEAD')
            proofs[name]=result['signature']
        record=dict(claim=want,proof=proofs)
        verify_checkpoint(self.ledger,record,self.roster,self.roster_pin)
        (self.root/f'witness-{h}').write_bytes(codec.canonical(record))
        if h==4:
            tampered=deepcopy(record);tampered['claim']['tip']='wrong'
            self.network_refuse('wrong witness head refused',lambda:verify_checkpoint(self.ledger,tampered,self.roster,self.roster_pin),'CHECKPOINT_MISMATCH')
            self.network_refuse('single witness refused',lambda:verify_checkpoint(self.ledger,dict(claim=want,proof=dict(list(proofs.items())[:1])),self.roster,self.roster_pin),'CHECKPOINT_QUORUM')
        print('NETWORK CERTIFIED',h,item['body']['kind'],flush=True)
        return receipt
    def do(self,action,d=None,interrupt=False):
        return self.submit(self.item(action,d),interrupt=interrupt)


    def fresh(self):
        nonce=secrets.token_hex(32); want=claim(self.ledger,self.roster_pin)
        a={}
        for name in WITNESSES[:2]:
            result=self.request(name,'fresh',claim=want,nonce=nonce)
            need(result['claim']==want and result['nonce']==nonce,'BAD_FRESH_RESPONSE')
            a[name]=result['signature']
        record=dict(claim=want,nonce=nonce,proof=a)
        accept_fresh(self.root,self.ledger,record,nonce)
        return record

def replay(root,source,origin,tip,height,roster_pin):
    env=e.read(root/'origin')
    m.opening.compare_prior(env,e.read(root/'opening-prior'))
    ledger=ComposedLab(env,origin,e.manifest(source))
    roster=None
    need(globals()['roster_pin'](ledger)==roster_pin,'UNTRUSTED_ROSTER_PIN')
    fresh=[e.read(f) for f in root.glob("fresh-accepted-*.json")]
    need(len(fresh)==2 and len({r["nonce"] for r in fresh})==2 and len({r["claim"]["height"] for r in fresh})==1,"FRESHNESS_RECORD_SET")
    from sovereign_compute import native
    for h in range(1,height+1):
        row=e.read(root/str(h));receipt=ledger.commit(row['block'])
        need(row['receipt']==receipt and row['state']==ledger.state,'REPLAY_MISMATCH')
        verify_checkpoint(ledger,e.read(root/f'witness-{h}'),roster,roster_pin)
        for rec in fresh:
            if rec['claim']['height']==h: verify_fresh(ledger,rec,rec['nonce'])
        need(sum(a['balance'] for a in ledger.state['accounts'].values())+native.locked_supply(ledger.state)==10**18,'SUPPLY_MISMATCH')
    need(ledger.tip==tip,'TERMINAL_MISMATCH')
    return ledger


def main(root,source):
    t=ComposedTrial(root,e.manifest(source))
    try:
        t.do('owner',{'ref':'network-funding','recipient':'provider','amount':2000000,'fee':9})
        t.stop('v4',crash=True)
        t.stop('checkpoint3',crash=True)
        for actor in ('visitor1','agentvisitor'):
            policy=t.new(actor)
            b=t.ledger.transaction('sponsor_account','provider',{'account':actor,'amount':900000,'fee':14,'policy':policy})
            t.submit(t.add_native(b,actor))
        for name in ('v4','checkpoint3'):
            t.start(name);t.catchup(name)
        t.observations.append('offline validator and witness caught up to same chain')
        b=t.ledger.transaction('transfer','visitor1',{'to':'agentvisitor','amount':888,'fee':9})
        signed=t.add_native(b); t.submit(signed)
        paid=t.ledger.tip
        first_fresh=t.fresh()
        # Stop every process, preserving local signer locks and all history.
        for name in list(t.links): t.stop(name,crash=True)
        for name in (*SEATS,*WITNESSES):
            t.start(name);t.catchup(name)
        need(t.ledger.tip==paid,'RECEIPT_CHANGED')
        second_fresh=t.fresh()
        need(first_fresh['claim']==second_fresh['claim'],'SAME_HEIGHT_FRESHNESS')
        t.network_refuse('old response refused for new challenge',lambda:verify_fresh(t.ledger,first_fresh,second_fresh['nonce']),'FRESHNESS_NONCE_MISMATCH')
        t.network_refuse('durably consumed requester nonce refused',lambda:accept_fresh(root,t.ledger,first_fresh,first_fresh['nonce']),'FRESHNESS_REPLAY')
        t.network_refuse('durably consumed witness nonce refused after crash',lambda:t.request('checkpoint1','fresh',claim=first_fresh['claim'],nonce=first_fresh['nonce']),'FRESHNESS_REPLAY')
        t.observations.append('two independently challenged responses at same certified height across cold restart')
        cp=t.ledger.state['operating']['checkpoints']['checkpoint1']
        bad=t.ledger.transaction('set_recovery','visitor1',{'policy':cp})
        t.refuse('checkpoint key cannot become account recovery key',lambda:t.ledger.prepare_block([t.add_native(bad,'checkpoint1')]),'COMMON_OR_RETIRED_KEY')
        founder=t.ledger.state['operating']['roles']['founder']
        bad=t.ledger.transaction('set_recovery','visitor1',{'policy':founder})
        t.refuse('founder key cannot become account recovery key',lambda:t.ledger.prepare_block([t.add_native(bad,'founder')]),'COMMON_OR_RETIRED_KEY')
        balance=t.ledger.state['accounts']['visitor1']['balance']
        back=t.new('backup-visitor1')
        setb=t.ledger.transaction('set_recovery','visitor1',{'policy':back})
        t.refuse('missing replacement proof',lambda:t.ledger.prepare_block([t.add_native(setb)]),'proof of possession')
        t.submit(t.add_native(setb,'backup-visitor1'))
        oldkeys=t.keys.pop('visitor1')
        replacement=t.new('replacement-visitor1',version=2)
        body=t.ledger.transaction('recover','visitor1',{'policy':replacement})
        recovery=L.envelope(body,wallet.sign_message(t.crypto,t.keys['backup-visitor1'],L.tx_message(body)),wallet.sign_message(t.crypto,t.keys['replacement-visitor1'],L.proof_message(body)))
        t.submit(recovery)
        rec=t.ledger.state['accounts']['visitor1']
        need(rec['balance']==balance and rec['policy']==replacement and 'recovery' not in rec,'RECOVERY_STATE')
        need(e.read(root/'4')['receipt']['block_hash']==paid,'ORIGINAL_RECEIPT_LOST')
        following=t.ledger.transaction('transfer','visitor1',{'to':'agentvisitor','amount':77,'fee':9})
        stale=L.envelope(following,wallet.sign_message(t.crypto,oldkeys,L.tx_message(following)))
        t.refuse('retired spending keys cannot authorize',lambda:t.ledger.prepare_block([stale]),'signature')
        t.keys['visitor1']=t.keys.pop('replacement-visitor1')
        t.submit(t.add_native(following))
        bad=t.ledger.transaction('sponsor_account','provider',{'account':'retired-user','amount':1,'fee':14,'policy':L.make_policy(oldkeys.values())})
        invalid=L.envelope(bad,wallet.sign_message(t.crypto,t.keys['provider'],L.tx_message(bad)),wallet.sign_message(t.crypto,oldkeys,L.proof_message(bad)))
        t.refuse('retired credential cannot re-enroll',lambda:t.ledger.prepare_block([invalid]),'COMMON_OR_RETIRED_KEY')
        bad=t.ledger.transaction('sponsor_account','provider',{'account':'checkpoint1','amount':1,'fee':14,'policy':t.new('bad-checkpoint')})
        t.refuse('checkpoint identity cannot re-enroll',lambda:t.ledger.prepare_block([t.add_native(bad,'bad-checkpoint')]),'PROTECTED_CHECKPOINT_IDENTITY')
        fresh=wallet.new_keys(t.crypto,L.PQ_ONLY_ALGORITHMS)
        prior=t.keys['visitor1']; alg=sorted(prior)[0]
        rotkeys={**fresh,alg:prior[alg]}
        rot=L.make_policy(rotkeys.values(),version=3)
        rotbody=t.ledger.transaction('rotate','visitor1',{'policy':rot})
        rotate=L.envelope(rotbody,wallet.sign_message(t.crypto,prior,L.tx_message(rotbody)),wallet.sign_message(t.crypto,rotkeys,L.proof_message(rotbody)))
        t.submit(rotate);t.keys['visitor1']=rotkeys
        need(t.ledger.state['accounts']['visitor1']['policy']==rot,'ROTATION_FAILED')
        t.observations.append('ordinary recovery, original receipt, new payment and partial rotation on same origin')
        t.network_refuse('replayed payment refused',lambda:t.request('v1','vote',body=t.ledger.prepare_block([signed])),'stale account nonce')
        result=program.journey(t.ledger,'visitor1','agentvisitor',lambda b:t.submit(t.add_native(b)))
        t.do('observe')
        for i in range(1,5): e.add(t,i,ready=(i==4))
        need(t.pd['first']==t.pd['retired']==t.ledger.height,'HANDOFF_MISMATCH')
        payment=t.ledger.transaction('transfer','agentvisitor',{'to':'visitor1','amount':77,'fee':9})
        t.submit(t.add_native(payment))
        for name in (*SEATS,*WITNESSES):
            t.stop(name);t.start(name);t.catchup(name)
        ledger=replay(root,source,t.origin,t.ledger.tip,t.ledger.height,t.roster_pin)
        report=dict(origin=t.origin,tip=ledger.tip,height=ledger.height,roster_pin=t.roster_pin,
            validators=4,witnesses=3,checkpoint_quorum=2,governor_handoff=t.pd['first'],
            native_wasm_receipts=len(result['receipts']),observations=t.observations,refusals=t.failures,freshness_records=2,adapter=pin(),supply_atoms=str(10**18),
            scope='Seven separately executing localhost processes, one laboratory controller; signed direct quorum, not independent BFT, custody or field acceptance.')
        (root/'network-summary.json').write_text(json.dumps(report,indent=2)+'\n')
        print('NETWORK FINAL',ledger.height,'checkpoints',ledger.height,'1B TEST; seven process states agree',flush=True)
    finally: t.close()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=('run','verify'))
    p.add_argument('root',type=Path)
    p.add_argument('source',type=Path)
    p.add_argument('--origin');p.add_argument('--tip');p.add_argument('--height',type=int);p.add_argument('--roster-pin')
    args=p.parse_args()
    if args.mode=='run': main(args.root,args.source)
    else:
        need(args.origin and args.tip and args.height and args.roster_pin,'EXTERNAL_PINS_REQUIRED')
        verified=replay(args.root,args.source,args.origin,args.tip,args.height,args.roster_pin)
        print('DETACHED NETWORK REPLAY',verified.height,'checkpoints and all native state transitions verified')
