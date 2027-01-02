"""Actual loopback peer-driven counted-registry rotation; isolated TEST, common admin.

A withheld contribution defers the change rather than choosing a different seed.
Ordinary transfers must continue under the predecessor quorum. No claim of
unbiased/live entropy, physical decentralization or independent key custody.
"""
import json, secrets, time
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from cryptogenesis import codec, crypto, wallet, ledger as L, validator_registry as vr
from cryptogenesis.node import Store, NodeError
from registry_committee_relay_lab import (RegistryTrial, RegistryBound, record_for,
    commitment, seed_of, pin_for_draw, WITNESSES)
from dynamic_round_lab import DynamicPeer, ReplayCohort
from sustained_round_lab import SustainedTrial, need
from qualification.distributed_peer import _Server, _Handler, leader
from qualification.chained_peer import verify_seal
from research.operational_sovereignty.engine import exercise as e, model as m
from century_lab import utc

# This is the finite test journey, not a protocol population or usage bound.
LIMIT=24

class RelayObservationCohort(ReplayCohort):
    def wait(self,predicate,condition):
        # Observation budget only: transferred 15-block native/round histories
        # replay independently in three incoming stores under shared CPU.
        # Consensus thresholds, rounds and protocol deadlines are unchanged.
        if condition=='peer startup':return super().wait(predicate,condition)
        deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            for proc,_ in self.members.values():
                need(proc.exitcode is None,f'{proc.name} exited during {condition}')
            observed=predicate()
            if observed:return observed
            time.sleep(.025)
        for identity in self.members:
            f=Path(self.root)/identity/'status.json'
            if f.exists():print('OBSERVATION_STATUS',identity,wallet.read_json(f),flush=True)
        raise TimeoutError('local laboratory observation expired: '+condition)

class RegistryStore(Store):
    _ledger_type=RegistryBound

class RegistryPeer(DynamicPeer):
    def __init__(self,identity,node,bound,commands,server):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=crypto.OpenSSLCrypto()
        self.ledger=RegistryBound(bound,self.backend)
        self.terminal_height=LIMIT
        self.seals,self.sources={},{}
        self.db=self.peer=None
        self.status=node/'status.json'
        self.store_path=node/'validated'
        self.store=RegistryStore(self.store_path,bound,crypto=self.backend)
        try:
            if identity in self.store.ledger.state['validators']:
                self.activate()
            for h in range(1,LIMIT+1):
                p=self.seal_path(h)
                if not p.exists():
                    need(not any(self.seal_path(x).exists() for x in range(h+1,LIMIT+1)),'NONCONTIGUOUS_SEALS')
                    break
                row=wallet.read_json(p)
                need(row['source'] in ('local-quorum','peer-sync'),'BAD_SEAL_SOURCE')
                self.accept(row['seal'],row['source'],durable=True)
            need(self.store.ledger.height==self.ledger.height and self.store.ledger.tip==self.ledger.tip,'DURABLE_STORE_DIVERGENCE')
            self.initial_height=self.ledger.height
            self.report()
        except BaseException:
            self.store.close();raise

    def activate(self):
        self.store.close()
        self.store=RegistryStore(self.store_path,self.genesis,validator=self.identity,
                         crypto=self.backend,wallet_resolver=self.resolve_wallet)

    def _install_certified(self,seal,advanced,source,*,durable=False):
        # Inactivity is *not permanent retirement*: preserve the same pinned
        # store and prefix; only active certified members may access signing.
        h=advanced.height;native=seal['native_block'];was_height=self.store.ledger.height
        if not durable:wallet.write_json(self.seal_path(h),dict(source=source,seal=seal))
        self.seals[h]=seal
        if was_height<h:
            if self.store._pinned_validator==self.identity:
                self.store.commit(native)
            elif self.identity in advanced.state['validators']:
                keys=self.resolve_wallet(advanced.state['validators'][self.identity],advanced.state['retired_families'])
                anchor=self.store.install_member(self.identity,None,advanced.tip,keys,
                    blocks=[self.seals[i]['native_block'] for i in range(1,h+1)])
                need(anchor==dict(validator=self.identity,height=h,tip=advanced.tip),'WRONG_BOOTSTRAP')
                wallet.write_json(self.node/'bootstrap.json',anchor,replace=True)
        if self.store.ledger.height>=h:need(self.store.block(h)==native,'NATIVE_PERSISTENCE')
        # During durable prefix replay, do not change current store signing
        # access based on a historical height; the persisted tip governs it.
        if not durable:
            if self.identity in advanced.state['validators'] and self.store.validator is None:self.activate()
            if self.identity not in advanced.state['validators']:
                self.store.keys=None;self.store.signing_policy_version=None
        self.ledger=advanced;self.sources[h]=source
        self.server.sealed[f'/certified/{h}']=codec.canonical(seal)
        if not durable:self.report()

    def report(self):
        super().report()
        r=wallet.read_json(self.status)
        r.update(active=self.identity in self.ledger.state['validators'],
            signing_keys_loaded=self.store.keys is not None,
            pinned_identity=self.store._pinned_validator)
        wallet.write_json(self.status,r,replace=True)

def run_registry_peer(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stopped):
    server=_Server(reservation.getsockname(),_Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate();server.wire,server.sealed=b'[]',{}
    thread=Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05});thread.start()
    peer=None
    try:
        peer=RegistryPeer(identity,Path(root)/identity,bound,commands,server)
        ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        while not stopped.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        if peer is not None:peer.close()
        server.shutdown();server.server_close()

class RegistryPeerTrial(SustainedTrial,RegistryTrial):
    def __init__(self,root,edition):
        RegistryTrial.__init__(self,root,edition);need(not self.links,'DIRECT_QUORUM_NOT_PERMITTED')
        self.seals=[];self.round_events=[];self.commands=root/'intents';self.commands.mkdir(mode=0o700)
        (root/'bound.json').write_bytes(codec.canonical(self.bound))
    def start(self,name):pass
    def submit(self,item,**kw):return self.submit_round(item,**kw)

def main(root,source):
    t=RegistryPeerTrial(root,e.manifest(source));t.utc=utc(2027)
    names=tuple(sorted(m.VALIDATORS));extra={f'v{i}':t.new(f'v{i}') for i in range(5,8)}
    all_names=(*names,*extra)
    with TemporaryDirectory(prefix='r318-peer-registry-') as tmp:
      t.path=Path(tmp)
      with RelayObservationCohort(t.path,t.bound,str(t.commands.resolve()),{n:t.keys[n] for n in all_names},'peer-registry',runner=run_registry_peer) as c:
        t.cohort=c;c.start(names);c.start_rounds.value=1
        t.do('owner',dict(ref='peer-registry-fund',recipient='provider',amount=10000000,fee=9))
        for n in ('registryvisitor','registryagent'):
            p=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000000,fee=14,policy=p)),n))
        for i in range(1,5):e.add(t,i,ready=(i==4))
        need(t.pd['first']==t.pd['retired']==7,'FIRST_G')
        t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=888,fee=9))))
        original=t.ledger.tip
        reg=vr.ValidatorRegistry()
        for row in sorted(t.pd['registry_control']['rows'].values(),key=lambda x:x['member']['role']):reg=reg.add(row['member'])
        for n,policy in extra.items():
            data=dict(role=n,policy=policy,member=record_for(n,policy),prior=reg.summary,proof=reg.prove_role(n))
            t.submit(t.registry_item('registry_admit',data));reg=reg.add(data['member'])
            need(t.ledger.validator_count==4 and reg.summary==t.pd['registry_control']['summary'],'ACTIVE_REGISTRY_CONFLATED')
        transitions=[]
        # At 7/7 every enrolled member is selected. The 4/7 draw is random
        # under these common-admin fixture contributions, not adversary proof.
        for size in (7,4,7):
            r=t.pd['registry_control'];epoch=r['epoch']+1;parent=t.ledger.tip
            reveals={n:secrets.token_hex(32) for n in WITNESSES}
            data=dict(epoch=epoch,size=size,registry=reg.summary,commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in reveals.items()},sizing_evidence=codec.digest('local-peer-conditional-scope',[size,epoch]))
            old=set(t.ledger.state['validators'])
            t.refuse('missing contributor consent at commitment',lambda:t.ledger.prepare_block([t.registry_item('registry_commit',data,(WITNESSES[0],))]))
            t.submit(t.registry_item('registry_commit',data))
            t.refuse('withheld contribution cannot reveal',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,reveals={n:reveals[n] for n in WITNESSES[:-1]})))
            t.refuse('pending draw cannot be redrawn',lambda:t.registry_item('registry_commit',data))
            t.refuse('withheld contributor cannot activate successor',lambda:t.registry_item('registry_rotate',dict(epoch=epoch,proofs=[])))
            if epoch==1:
                pending=deepcopy(t.pd['registry_control']['pending'])
                t.submit(t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=5,fee=9))))
                need(t.pd['registry_control']['pending']==pending and set(t.ledger.state['validators'])==old,'PENDING_DRAW_CHANGED_ORDINARY_PAYMENT')
                withheld_payment=t.ledger.height
            wrong=deepcopy(reveals);who=WITNESSES[0];wrong[who]=('0' if wrong[who][0]!='0' else '1')+wrong[who][1:]
            t.refuse('wrong relayed opening',lambda:t.registry_item('registry_reveal',dict(epoch=epoch,reveals=wrong)))
            openings=dict(epoch=epoch,reveals=reveals)
            # Withdraw every live entropy signing capability from the
            # transaction builder. Existing openings are public evidence.
            unavailable={n:t.keys.pop(n) for n in WITNESSES}
            try:
                t.refuse('missing founder authority at relay',lambda:t.ledger.prepare_block([t.registry_item('registry_reveal',openings,('founder',))]))
                t.refuse('missing operator authority at relay',lambda:t.ledger.prepare_block([t.registry_item('registry_reveal',openings,('operator',))]))
                relay=t.registry_item('registry_reveal',openings)
                need(not set(relay['signatures'])&set(WITNESSES),'ENTROPY_SIGNATURE_REINTRODUCED')
                t.submit(relay)
                need(t.pd['registry_control']['pending']['seed']==seed_of(t.origin,parent,epoch,reveals),'RELAY_WRONG_SEED')
            finally:
                t.keys.update(unavailable)
            seed=seed_of(t.origin,parent,epoch,reveals)
            ranks=vr.committee_ordinals(reg.summary,size,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
            data=dict(epoch=epoch,proofs=[reg.prove(k) for k in ranks])
            item=t.registry_item('registry_rotate',data);new=set(item['body']['admission']['successor'])
            incoming=new-old
            if incoming:t.refuse('missing selected member authorization',lambda:t.ledger.prepare_block([t.registry_item('registry_rotate',data,(sorted(incoming)[0],))]))
            before=t.ledger.state['accounts'];t.submit(item,interrupt=True);h=t.ledger.height
            need(set(t.ledger.state['validators'])==new and before==t.ledger.state['accounts'],'ROTATION')
            if epoch==1:
                c.start(tuple(sorted(incoming)))
                statuses=t.wait_height(all_names,h)
                for n in incoming:
                    s=next(x for x in statuses if x['identity']==n)
                    need(s['initial_height']==0 and all(v=='peer-sync' for v in s['sources'].values()),'ENTRANT_PREFIX')
                    boot=wallet.read_json(t.path/n/'bootstrap.json')
                    need(boot==dict(validator=n,height=h,tip=t.ledger.tip),'ENTRANT_BOOTSTRAP')
                    (root/f'bootstrap-{n}.json').write_bytes(codec.canonical(boot))
            else:statuses=t.wait_height(all_names,h)
            parked=old-new
            for n in parked:
                p=next(x for x in statuses if x['identity']==n)
                need(not p['active'] and not p['signing_keys_loaded'] and p['pinned_identity']==n,'PARKED_SIGNING')
            if parked:
                n=sorted(parked)[0];oldpid,newpid=c.restart(n);p=next(x for x in t.wait_height(all_names,h) if x['identity']==n)
                need(oldpid!=newpid and p['initial_height']==h and not p['active'] and not p['signing_keys_loaded'],'PARKED_RESTART')
                body=t.ledger.prepare_block([t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=size,fee=9)))])
                vote=dict(validator=n,block_id=L.block_id(body),signatures=wallet.sign_message(t.crypto,t.keys[n],t.ledger.finality_message(body)))
                t.refuse('parked valid keys cannot authorize successor',lambda:t.ledger.validate_vote(body,vote))
            # Native payment must be certified under the selected committee only.
            t.submit(t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=size,fee=9))))
            cert=t.seals[-1]['native_block']['certificate'];need(set(cert)<=new and len(cert)>=t.ledger.quorum,'SUCCESSOR_CERTIFICATE')
            if epoch==3:
                # Require actual native certificate participation of reselected roles,
                # since 5/7 cannot be supplied entirely by the prior four.
                need(bool(set(cert)&incoming),'RESELECTED_ROLE_NOT_CERTIFIER')
            transitions.append(dict(epoch=epoch,height=h,prior=sorted(old),selected=sorted(new),parked=sorted(parked),incoming=sorted(incoming),payment_height=t.ledger.height,certifiers=sorted(cert),quorum=t.ledger.quorum))
            print('PEER_REGISTRY',epoch,size,t.ledger.height,flush=True)
        final=t.wait_height(all_names,t.ledger.height)
        need(t.ledger.height==LIMIT,'FINITE_TEST_JOURNEY')
        report=dict(scope='actual common-admin loopback peer rotation with consent-bound relay; permanent missing openings still block rotation; no independent entropy/custody or production qualification',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,original_payment=original,withheld_payment=withheld_payment,registry=reg.summary,transitions=transitions,relay_without_contributor_signatures=3,refusals=t.failures,events=t.round_events,final_statuses=final,supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
        need(report['supply_atoms']==10**18,'CONSERVATION')
        (root/'summary.json').write_bytes(codec.canonical(report))
    replay=RegistryBound(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.tip==t.ledger.tip and replay.state==t.ledger.state,'DETACHED_ROUND_REPLAY')
    print('PEER_REGISTRY_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
