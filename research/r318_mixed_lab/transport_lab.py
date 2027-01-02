"""Seven-process loopback R3.18 research exercise, not field commissioning.

Native Store persists every validator lock and certified block. Three separate
checkpoint processes verify the same history and attest using distinct
disposable dual-PQ keys. Common lab administration is explicit.
"""
import argparse
from copy import deepcopy
import hashlib
import json
import multiprocessing as mp
from multiprocessing.connection import Listener, Client
import os
from pathlib import Path
import secrets
from cryptogenesis import codec, crypto, ledger as L, wallet
from cryptogenesis.node import Store
from mixed_r318 import MixedLab, Trial
from research.operational_sovereignty.engine import model as m, exercise as e
from research.genesis_test.constitutional_experiment.newnet import program

SEATS=tuple(m.VALIDATORS)
WITNESSES=('checkpoint1','checkpoint2','checkpoint3')
ROSTER=b'R318/mixed-lab/checkpoint-roster/1\0'
CHECKPOINT=b'R318/mixed-lab/checkpoint/1\0'
SCHEMA='R318-disposable-loopback/1'

def need(ok, reason):
    if not ok: raise ValueError(reason)

class BoundLedger(MixedLab):
    def __init__(self, genesis, crypto=None):
        L._object(genesis,{'envelope','edition','origin'})
        super().__init__(genesis['envelope'],genesis['origin'],genesis['edition'],crypto)

class BoundStore(Store):
    _ledger_type=BoundLedger

def roster_message(instrument):
    return ROSTER+codec.canonical(instrument)

def verify_roster(ledger,record):
    L._object(record,{'instrument','validators','witnesses'})
    instrument=L._object(record['instrument'],{'schema','origin','policies'})
    need(instrument['schema']==SCHEMA and instrument['origin']==ledger.chain_id,'ROSTER_ORIGIN')
    policies=L._object(instrument['policies'],set(WITNESSES))
    used=set(ledger.state['operating']['used'])
    for name,policy in policies.items():
        ledger._policy(policy,[],expected_version=1,admitted=L.PQ_ONLY_ALGORITHMS)
        for key in policy['keys'].values():
            h=hashlib.sha256(key.encode('ascii')).hexdigest()
            need(h not in used,'WITNESS_KEY_COLLISION')
            used.add(h)
        ledger._authorize(policy,record['witnesses'][name],roster_message(instrument),[],all_keys=True)
    for seat in SEATS:
        ledger._authorize(ledger.genesis['validators'][seat],record['validators'][seat],
                          roster_message(instrument),[],all_keys=True)
    need(set(record['validators'])==set(SEATS) and set(record['witnesses'])==set(WITNESSES),'ROSTER_PROOF')
    return codec.digest('mixed-lab-witness-roster',record)

def claim(ledger,roster_pin):
    return dict(origin=ledger.chain_id,roster=roster_pin,height=ledger.height,tip=ledger.tip,state=ledger.state_commitment())

def verify_checkpoint(ledger,record,roster,roster_pin):
    L._object(record,{'claim','proof'})
    need(record['claim']==claim(ledger,roster_pin),'CHECKPOINT_MISMATCH')
    proof=L._object(record['proof'])
    need(len(proof)==2 and set(proof)<=set(WITNESSES),'CHECKPOINT_QUORUM')
    for name,signature in proof.items():
        ledger._authorize(roster['instrument']['policies'][name],signature,
                          CHECKPOINT+codec.canonical(record['claim']),[],all_keys=True)

def worker(name,path,bound,keys,authkey,roster,ready):
    os.umask(0o077)
    store=None
    try:
        store=BoundStore(path,bound,validator=name if name in SEATS else None,
                         keys=keys if name in SEATS else None)
        origin=BoundLedger(bound)
        pin=verify_roster(origin,roster)
        if name in WITNESSES:
            need(L.make_policy(keys.values())==roster['instrument']['policies'][name],'WITNESS_POLICY')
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

class NetworkTrial(Trial):
    def __init__(self,root,edition):
        super().__init__(root,edition)
        self.bound=dict(envelope=e.read(root/'origin'),edition=self.edition,origin=self.origin)
        witness_policies={n:self.new(n) for n in WITNESSES}
        instrument=dict(schema=SCHEMA,origin=self.origin,policies=witness_policies)
        msg=roster_message(instrument)
        self.roster=dict(instrument=instrument,validators={n:wallet.sign_message(self.crypto,self.keys[n],msg) for n in SEATS},
                         witnesses={n:wallet.sign_message(self.crypto,self.keys[n],msg) for n in WITNESSES})
        self.roster_pin=verify_roster(self.ledger,self.roster)
        (root/'witness-roster').write_bytes(codec.canonical(self.roster))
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
    def request(self,name,op,**payload):
        p,address,token=self.links[name]
        need(p.is_alive(),'PROCESS_NOT_RUNNING')
        with Client(address,authkey=token) as conn:
            conn.send_bytes(codec.canonical(dict(op=op,**payload)))
            need(conn.poll(45),'REQUEST_TIMEOUT')
            res=codec.loads(conn.recv_bytes(codec.MAX_BYTES))
        if not res['ok']: raise ValueError(res['error'])
        return res['result']
    def stop(self,name,crash=False):
        p,_,_=self.links[name]
        try:
            if crash: p.terminate()
            elif p.is_alive(): self.request(name,'stop')
            p.join(10)
        finally:
            if p.is_alive(): p.kill();p.join()
            del self.links[name]
    def close(self):
        for name in list(self.links):
            try: self.stop(name)
            except Exception: pass
    def catchup(self,name):
        h=self.request(name,'status')['height']
        for i in range(h+1,self.ledger.height+1): self.request(name,'commit',block=e.read(self.root/str(i))['block'])
        need(self.request(name,'status')==claim(self.ledger,self.roster_pin),'CATCHUP_DISAGREEMENT')
    def network_refuse(self,label,call,reason):
        try: call()
        except ValueError as exc:
            need(reason in str(exc),'UNEXPECTED_REFUSAL '+label+': '+str(exc))
            self.observations.append(label)
        else: raise ValueError('UNEXPECTED_ACCEPTANCE '+label)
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

def replay(root,source,origin,tip,height,roster_pin):
    env=e.read(root/'origin')
    m.opening.compare_prior(env,e.read(root/'opening-prior'))
    ledger=MixedLab(env,origin,e.manifest(source))
    roster=e.read(root/'witness-roster')
    need(verify_roster(ledger,roster)==roster_pin,'UNTRUSTED_ROSTER_PIN')
    from sovereign_compute import native
    for h in range(1,height+1):
        row=e.read(root/str(h));receipt=ledger.commit(row['block'])
        need(row['receipt']==receipt and row['state']==ledger.state,'REPLAY_MISMATCH')
        verify_checkpoint(ledger,e.read(root/f'witness-{h}'),roster,roster_pin)
        need(sum(a['balance'] for a in ledger.state['accounts'].values())+native.locked_supply(ledger.state)==10**18,'SUPPLY_MISMATCH')
    need(ledger.tip==tip,'TERMINAL_MISMATCH')
    return ledger

def main(root,source):
    t=NetworkTrial(root,e.manifest(source))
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
        # Stop every process, preserving local signer locks and all history.
        for name in list(t.links): t.stop(name,crash=True)
        for name in (*SEATS,*WITNESSES):
            t.start(name);t.catchup(name)
        need(t.ledger.tip==paid,'RECEIPT_CHANGED')
        t.network_refuse('replayed payment refused',lambda:t.request('v1','vote',body=t.ledger.prepare_block([signed])),'stale account nonce')
        result=program.journey(t.ledger,'visitor1','agentvisitor',lambda b:t.submit(t.add_native(b)))
        t.do('observe')
        for i in range(1,5): e.add(t,i,ready=(i==4))
        need(t.pd['first']==t.pd['retired']==16,'HANDOFF_MISMATCH')
        payment=t.ledger.transaction('transfer','agentvisitor',{'to':'visitor1','amount':77,'fee':9})
        t.submit(t.add_native(payment))
        for name in (*SEATS,*WITNESSES):
            t.stop(name);t.start(name);t.catchup(name)
        ledger=replay(root,source,t.origin,t.ledger.tip,t.ledger.height,t.roster_pin)
        report=dict(origin=t.origin,tip=ledger.tip,height=ledger.height,roster_pin=t.roster_pin,
            validators=4,witnesses=3,checkpoint_quorum=2,governor_handoff=t.pd['first'],
            native_wasm_receipts=len(result['receipts']),observations=t.observations,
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
