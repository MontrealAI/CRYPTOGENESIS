"""New distinct post-reset integrated peer laboratory; no reassertion of lost predecessor evidence."""
import json, secrets, time
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from cryptogenesis import codec, crypto, wallet, ledger as L, validator_registry as vr
from cryptogenesis.node import Store, NodeError
from integrated_economic_registry_lab import (RegistryTrial, RegistryBound, record_for,
    commitment, seed_of, pin_for_draw, WITNESSES)
from dynamic_round_lab import DynamicPeer, ReplayCohort
from sustained_round_lab import SustainedTrial, need
from qualification.distributed_peer import _Server, _Handler, leader
from qualification.chained_peer import verify_seal
from research.operational_sovereignty.engine import exercise as e, model as m
from century_lab import utc

# This is the finite test journey, not a protocol population or usage bound.
LIMIT=39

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

from integrated_economic_registry_lab import expected_evidence,spec_for
from sovereign_compute import native

def main(root,source):
    t=RegistryPeerTrial(root,e.manifest(source));t.utc=utc(2027)
    names=tuple(sorted(m.VALIDATORS));extra={f'v{i}':t.new(f'v{i}') for i in range(5,8)}
    all_names=(*names,*extra)
    with TemporaryDirectory(prefix='r318-integrated-peer-') as tmp:
      t.path=Path(tmp)
      with RelayObservationCohort(t.path,t.bound,str(t.commands.resolve()),{n:t.keys[n] for n in all_names},'integrated-peer',runner=run_registry_peer) as c:
        t.cohort=c;c.start(names);c.start_rounds.value=1
        t.do('owner',dict(ref='integrated-fund',recipient='provider',amount=10000000,fee=9))
        for n in ('job-sponsor','job-worker','job-reviewer','job-arbiter'):
            policy=t.new(n);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=1000000,fee=14,policy=policy)),n))
        for i in range(1,5):e.add(t,i,ready=(i==4))
        need(t.pd['first']==t.pd['retired']==9,'FOUNDING_RETIRED')
        def jobitem(who,a,d):return t.add_native(t.ledger.transaction('compute',who,dict(action=a,input=d)))
        # Reserve job funds and approve valid work before changing the native roster.
        d=dict(job='earned-integrated',worker='job-worker',reviewer='job-reviewer',arbiter='job-arbiter',amount=1000,expires=t.ledger.height+9)
        d['spec']=spec_for(d);n=d['job']
        t.submit(jobitem('job-sponsor','job_commission',d))
        ev=expected_evidence(n)
        t.submit(jobitem('job-worker','job_submit',dict(job=n,spec=d['spec'],evidence=ev)))
        t.submit(jobitem('job-reviewer','job_review',dict(job=n,spec=d['spec'],evidence=ev,verdict=codec.digest('review',n),approve=True)))
        approved=t.ledger.height
        t.refuse('approved amount cannot settle before challenge closes',lambda:t.ledger.prepare_block([jobitem('job-worker','job_settle',dict(job=n))]))
        oldjob=deepcopy(t.ledger.state['compute']['jobs'][n])
        reg=vr.ValidatorRegistry()
        for name,row in sorted(t.pd['registry_control']['rows'].items()):reg=reg.add(row['member'])
        for i in range(5,8):
            role=f'v{i}';p=extra[role];data=dict(role=role,policy=p,member=record_for(role,p),prior=reg.summary,proof=reg.prove_role(role))
            t.submit(t.registry_item('registry_admit',data));reg=reg.add(data['member'])
        epoch=1;parent=t.ledger.tip;reveals={who:secrets.token_hex(32) for who in WITNESSES}
        data=dict(epoch=epoch,size=7,registry=reg.summary,commitments={who:commitment(t.origin,parent,epoch,who,v) for who,v in reveals.items()},sizing_evidence=codec.digest('integrated-test-conditional-sizing',[7,epoch]))
        t.submit(t.registry_item('registry_commit',data))
        unavailable={who:t.keys.pop(who) for who in WITNESSES}
        try:
            relay=t.registry_item('registry_reveal',dict(epoch=epoch,reveals=reveals))
            need(not set(relay['signatures'])&set(WITNESSES),'UNNECESSARY_ENTROPY_RELAY_SIGNATURE')
            t.submit(relay)
        finally:t.keys.update(unavailable)
        seed=seed_of(t.origin,parent,epoch,reveals)
        ranks=vr.committee_ordinals(reg.summary,7,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
        data=dict(epoch=epoch,proofs=[reg.prove(k) for k in ranks])
        t.submit(t.registry_item('registry_rotate',data),interrupt=True)
        rotate=t.ledger.height
        c.start(tuple(sorted(extra)))
        statuses=t.wait_height(all_names,rotate)
        for who in extra:
            status=next(s for s in statuses if s['identity']==who)
            need(status['initial_height']==0 and all(v=='peer-sync' for v in status['sources'].values()),'ENTRANT_PREFIX')
            boot=wallet.read_json(t.path/who/'bootstrap.json')
            need(boot==dict(validator=who,height=rotate,tip=t.ledger.tip),'ENTRANT_BOOTSTRAP')
            (root/f'bootstrap-{who}.json').write_bytes(codec.canonical(boot))
        need(t.ledger.validator_count==7 and t.ledger.quorum==5 and oldjob==t.ledger.state['compute']['jobs'][n],'COMMITTEE_CHANGED_EARNED_ESCROW')
        while t.ledger.height<d['expires']:t.do('observe')
        t.refuse('sponsor cannot erase approved earnings after expiry',lambda:t.ledger.prepare_block([jobitem('job-sponsor','job_refund',dict(job=n))]))
        before=t.ledger.state['accounts']['job-worker']['balance']
        t.submit(jobitem('job-worker','job_settle',dict(job=n)),interrupt=True)
        payh=t.ledger.height
        need(t.ledger.state['compute']['jobs'][n]['status']=='settled' and t.ledger.state['accounts']['job-worker']['balance']==before+997,'EXACT_WORKER_SETTLEMENT')
        need(len(e.read(root/str(payh))['block']['certificate'])==5,'SUCCESSOR_QUORUM_PAYMENT')
        t.refuse('duplicate earned payment',lambda:t.ledger.prepare_block([jobitem('job-worker','job_settle',dict(job=n))]))
        # Both independent payment queue and exact unused-capacity release
        # remain usable under the same new committee and original Genesis.
        def earned(tag,ind):
            g=e.terms('grant-'+tag,'security',until=t.ledger.height+45,independent=ind)
            t.do('mandate',e.mandate(g,until=t.ledger.height+55,ceiling=436))
            t.do('authorize',g);t.do('earn',e.order(g,tag));return g
        def due(tag):return m.next_effect(t.pd['claims'][tag])
        earlier=earned('earlier',False);later=earned('later',True)
        t.refuse('cannot bypass payable predecessor',lambda:t.ledger.prepare_block([t.item('settle',due('later'))]))
        t.do('revoke',dict(id=earlier['id']));frozen=deepcopy(t.pd['claims']['earlier'])
        t.do('loss',dict(seats=['gov1','gov2']))
        t.do('settle',due('later'))
        need(t.pd['claims']['earlier']==frozen and t.pd['queue']['security']==['earlier'],'EARLIER_LIABILITY_CHANGED')
        t.do('return',dict(seats=['gov1','gov2']));t.do('discharge',due('earlier'))
        need(t.pd['claims']['earlier']['status']==t.pd['claims']['later']['status']=='paid','QUEUE_SETTLEMENT')
        g=e.terms('integrated-first-grant','security',until=t.ledger.height+25,independent=True)
        t.do('mandate',e.mandate(g,until=t.ledger.height+75,ceiling=327));t.do('authorize',g);t.do('earn',e.order(g,'retained'))
        old=deepcopy(t.pd['claims']['retained'])
        nextg=dict(g,id='integrated-second-grant',previous=g['id'],until=g['until']+20)
        t.no('no unauthorized reissue growth','reissue',dict(nextg,cap=219))
        t.do('reissue',nextg)
        need(t.pd['claims']['retained']==old and t.pd['mandates'][g['mandate']]['committed']==327,'REISSUE_OVERCHARGE')
        t.no('predecessor cannot earn again','earn',e.order(g,'revived'))
        t.do('earn',e.order(nextg,'new-one'));t.do('earn',e.order(nextg,'new-two'))
        t.no('new cap cannot be exceeded','earn',e.order(nextg,'excess'))
        t.do('discharge',due('retained'));t.do('settle',due('new-one'));t.do('settle',due('new-two'))
        need(all(x['status']=='paid' for x in t.pd['claims'].values()),'RETAINED_OBLIGATIONS')
        state=t.ledger.state;need(sum(a['balance'] for a in state['accounts'].values())+native.locked_supply(state)==10**18,'CONSERVATION')
        result=dict(scope='distinct source-pinned integrated common-admin local TEST; direct native quorum, not field or market evidence',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,approved_height=approved,rotation_height=rotate,job_payment_height=payh,job_payment=1000,queue=t.pd['queueBypasses'],unused_release=t.pd['releasedUnused'],claims_paid=len(t.pd['claims']),supply_atoms=10**18,refusals=t.failures)
        result.update(scope='distinct post-reset integrated local TEST; actual common-admin independent-process peer certificates, not independent custody or field',events=t.round_events,final_statuses=t.wait_height(all_names,t.ledger.height))
        need(t.ledger.height==LIMIT,'FINITE_TEST_JOURNEY')
        (root/'summary.json').write_bytes(codec.canonical(result))
    replay=RegistryBound(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.tip==t.ledger.tip and replay.state==t.ledger.state,'DETACHED_ROUND_REPLAY')
    print('INTEGRATED_PEER_REPLAY_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
