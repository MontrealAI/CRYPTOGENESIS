"""Sustained native rounds across a lawful local R3.18 Class-C membership replacement."""
import json, os, time
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from cryptogenesis import codec, crypto, ledger as L, wallet
from cryptogenesis.node import NodeError
from qualification.chained_peer import verify_seal
from qualification.distributed_peer import _Server,_Handler,get_peer_value,pull,leader
from qualification.distributed_round import _Cohort
from research.operational_sovereignty.engine import exercise as e, model as m
from membership_lab import MembershipTrial, BoundLedger, BoundStore
from sustained_round_lab import SustainedMixedPeer,SustainedTrial,need
LIMIT=11

class DynamicPeer(SustainedMixedPeer):
    def __init__(self,identity,node,bound,commands,server):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=crypto.OpenSSLCrypto()
        self.ledger=BoundLedger(bound,self.backend)
        self.terminal_height=LIMIT
        self.seals,self.sources={},{}
        self.db=self.peer=None
        self.status=node/'status.json';self.store_path=node/'validated'
        self.store=BoundStore(self.store_path,bound,crypto=self.backend)
        try:
            if identity in self.ledger.state['validators'] or identity in self.store.ledger.state['validators'] or identity in self.store.ledger.state['retired_validators']:
                self.activate()
            for height in range(1,LIMIT+1):
                p=self.seal_path(height)
                if not p.exists():
                    need(not any(self.seal_path(x).exists() for x in range(height+1,LIMIT+1)),'NONCONTIGUOUS_SEALS')
                    break
                item=wallet.read_json(p)
                need(item['source'] in ('local-quorum','peer-sync'),'BAD_SEAL_SOURCE')
                self.accept(item['seal'],item['source'],durable=True)
            need(self.store.ledger.height==self.ledger.height and self.store.ledger.tip==self.ledger.tip,'DURABLE_STORE_DIVERGENCE')
            self.initial_height=self.ledger.height
            self.report()
        except BaseException:
            self.store.close();raise
    def activate(self):
        self.store.close()
        self.store=BoundStore(self.store_path,self.genesis,validator=self.identity,
                             crypto=self.backend,wallet_resolver=self.resolve_wallet)
    def _install_certified(self,seal,advanced,source,*,durable=False):
        height=advanced.height;native=seal['native_block']
        if not durable:wallet.write_json(self.seal_path(height),dict(source=source,seal=seal))
        self.seals[height]=seal
        if self.store.ledger.height<height:
            if self.store.validator is not None:
                self.store.commit(native)
            elif self.identity in advanced.state['validators']:
                # Admission authenticates every predecessor seal before native Store pins the full history.
                keys=self.resolve_wallet(advanced.state['validators'][self.identity],advanced.state['retired_families'])
                anchor=self.store.install_member(self.identity,None,advanced.tip,keys,
                    blocks=[self.seals[h]['native_block'] for h in range(1,height+1)])
                need(anchor==dict(validator=self.identity,height=height,tip=advanced.tip),'WRONG_BOOTSTRAP')
                wallet.write_json(self.node/'bootstrap.json',anchor,replace=True)
                self.activate()
        if self.store.ledger.height>=height:need(self.store.block(height)==native,'DURABLE_NATIVE_MISMATCH')
        self.ledger=advanced;self.sources[height]=source
        self.server.sealed[f'/certified/{height}']=codec.canonical(seal)
        if not durable:self.report()
    def poll(self,endpoints):
        if self.ledger.height>=self.terminal_height or self.identity in self.ledger.state['retired_validators'] or self.command() is None:
            self.close_round();return
        h=self.ledger.height+1
        for name,port in endpoints.items():
            if name==self.identity:continue
            seal=get_peer_value(port,f'/certified/{h}')
            if seal is not None:
                try:advanced=verify_seal(self.ledger,seal,self.proposals())
                except (ValueError,KeyError,TypeError):continue
                self._install_certified(seal,advanced,'peer-sync');self.close_round();return
        if self.identity not in self.ledger.state['validators']:return
        if self.peer is None:self.begin_height()
        for name in self.peer.roster:
            if name!=self.identity:
                for packet in pull(endpoints[name]):self.peer.receive(packet)
        self.peer.consensus();self.peer.apply()
        if self.peer.completed:self.close_round()
        else:self.peer.publish()

def run_dynamic(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stopped):
    server=_Server(reservation.getsockname(),_Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate()
    server.wire,server.sealed=b'[]',{}
    Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05}).start()
    peer=None
    try:
        peer=DynamicPeer(identity,Path(root)/identity,bound,commands,server)
        ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        while not stopped.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        if peer is not None:peer.close()
        server.shutdown();server.server_close()

class ReplayCohort(_Cohort):
    def wait(self,predicate,condition):
        # Full native archive replay requires more time than the stock four-height
        # fixture's 30s startup timeout. Do not change vote/round or consensus limits.
        if condition!='peer startup':return super().wait(predicate,condition)
        start=time.monotonic();deadline=start+120
        while time.monotonic()<deadline:
            for proc,_ in self.members.values():
                need(proc.exitcode is None,f'{proc.name} exited during startup')
            if predicate():
                print('STARTUP_SECONDS',round(time.monotonic()-start,3),flush=True);return True
            time.sleep(.025)
        raise TimeoutError('native replay startup did not finish in harness observation window')

class DynamicTrial(SustainedTrial,MembershipTrial):
    def __init__(self,root,edition):
        MembershipTrial.__init__(self,root,edition)
        need(not self.links,'DIRECT_QUORUM_NOT_PERMITTED')
        self.seals=[];self.round_events=[];self.commands=root/'intents';self.commands.mkdir(mode=0o700)
        (root/'bound.json').write_bytes(codec.canonical(self.bound))
    def start(self,name):
        # Suppress only the previous harness's direct vote RPC workers, not Peer roles.
        pass
    def submit(self,item,**kw):
        return self.submit_round(item,**kw)

def main(root,source):
    t=DynamicTrial(root,e.manifest(source))
    new=t.new('v5')
    data=dict(outgoing='v4',incoming='v5',policy=new,facts=dict(grounds='voluntary-resignation',outgoingConsent=True,incomingConsent=True,
      qualification='local-replay-and-native-vote-fixture',custody='single-controller-local-fence-fixture',
      funding='existing-disposable-lab-funded-no-compensation',duty='native-certification',
      term='disposable-origin-until-lawful-retirement',exit='read-only-retired-store',renewal='new-ordinary-approval',
      alternates='remaining-native-quorum',notice='exact-proposal-disclosed-to-affected-holders',rights='unchanged-no-payee-or-property-transfer',
      control='common-lab-administration',challenge='no-unresolved-objection-in-fixture',failure='hold-without-predecessor-quorum'))
    t.refuse('founding capacity cannot change validator',lambda:t.ledger.membership_proposal(data,t.utc),'ORDINARY_AUTHORITY_REQUIRED')
    old=tuple(sorted(m.VALIDATORS));successor=('v1','v2','v3','v5')
    with TemporaryDirectory(prefix='r318-dynamic-') as tmp:
      t.path=Path(tmp)
      with ReplayCohort(t.path,t.bound,str(t.commands.resolve()),{n:t.keys[n] for n in (*old,'v5')},'dynamic',runner=run_dynamic) as c:
        t.cohort=c;c.start(old);c.start_rounds.value=1
        t.do('owner',dict(ref='dynamic-fund',recipient='provider',amount=2000000,fee=9))
        for n in ('dynamicvisitor','dynamicagent'):
            pol=t.new(n)
            t.submit_round(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=900000,fee=14,policy=pol)),n))
        for i in range(1,5):e.add(t,i,ready=(i==4))
        need(t.pd['first']==t.pd['retired']==7,'FIRST_G')
        for label,omit in [('Founder','founder'),('Governor','gov1'),('reviewer','review1'),('operator','operator'),('outgoing','v4'),('incoming','incoming')]:
            t.refuse('missing '+label,lambda:t.ledger.prepare_block([t.handoff(data,(omit,))]))
        previous=t.handoff(data)
        t.submit_round(t.add_native(t.ledger.transaction('transfer','dynamicvisitor',dict(to='dynamicagent',amount=888,fee=9))))
        t.refuse('stale handoff',lambda:t.ledger.prepare_block([previous]))
        before=t.ledger.state['accounts'];t.submit_round(t.handoff(data))
        need(t.ledger.height==9 and t.ledger.state['accounts']==before and tuple(sorted(t.ledger.state['validators']))==successor,'HANDOFF_STATE')
        # Retired process's exact durable archive is read-only at predecessor-certified handoff.
        c.stop_role('v4')
        retired=BoundStore(t.path/'v4'/'validated',t.bound,validator='v4',keys=t.keys['v4'])
        try:
            need(retired.keys is None and retired.ledger.height==9,'RETIRED_STORE')
            pay=t.add_native(t.ledger.transaction('transfer','dynamicagent',dict(to='dynamicvisitor',amount=77,fee=9)))
            body=t.ledger.prepare_block([pay])
            try:retired.vote(body)
            except NodeError as ex:
                need('no signing role' in str(ex),'UNEXPECTED_RETIRED_REFUSAL')
                t.failures.append(dict(height=9,test='retired persistent signer',error=str(ex)))
            else:raise ValueError('RETIRED_SIGNER_ACCEPTED')
            sig=wallet.sign_message(t.crypto,t.keys['v4'],t.ledger.finality_message(body))
            t.refuse('old valid key cannot authorize successor block',lambda:t.ledger.validate_vote(body,dict(validator='v4',block_id=L.block_id(body),signatures=sig)))
            (root/'retired-vote.json').write_bytes(codec.canonical(dict(body=body,validator='v4',block_id=L.block_id(body),signatures=sig)))
        finally:retired.close()
        c.start(('v5',));joined=t.wait_height(successor,9)
        incoming=next(x for x in joined if x['identity']=='v5')
        need(incoming['initial_height']==0 and all(s=='peer-sync' for s in incoming['sources'].values()),'ENTRANT_SYNC')
        bootstrap=wallet.read_json(t.path/'v5'/'bootstrap.json')
        need(bootstrap==dict(validator='v5',height=9,tip=t.ledger.tip),'BOOTSTRAP')
        (root/'bootstrap.json').write_bytes(codec.canonical(bootstrap))
        # Force actual successor validator participation: only v1,v2,v5 active.
        oldpid=c.stop_role('v3')
        pay=t.add_native(t.ledger.transaction('transfer','dynamicagent',dict(to='dynamicvisitor',amount=77,fee=9)))
        t.submit_round(pay,expected_view_change=(leader(successor,0,10)=='v3'))
        need('v5' in t.seals[-1]['native_block']['certificate'],'SUCCESSOR_NOT_CERTIFIER')
        c.start(('v3',));t.wait_height(successor,10)
        oldv5,newv5=c.restart('v5')
        recovered=t.wait_height(successor,10)
        need(oldv5!=newv5 and next(x for x in recovered if x['identity']=='v5')['initial_height']==10,'ENTRANT_RESTART')
        t.submit_round(t.add_native(t.ledger.transaction('transfer','dynamicvisitor',dict(to='dynamicagent',amount=99,fee=9))))
        final=t.wait_height(successor,LIMIT)
        need(all(len({row['pids'][n] for row in t.round_events})==1 for n in ('v1','v2')),'INCUMBENT_CONTINUITY')
        report=dict(scope='local native rounds across Class-C replacement; one administration, field independence HOLD',
          origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,events=t.round_events,first_governor=7,membership_height=9,
          retired='v4',incoming='v5',bootstrap=bootstrap,final_statuses=final,
          entrant_restart=dict(old=oldv5,new=newv5),refusals=t.failures,supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
        need(report['supply_atoms']==10**18,'SUPPLY')
        (root/'summary.json').write_bytes(codec.canonical(report))
    replay=BoundLedger(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.tip==t.ledger.tip and replay.state==t.ledger.state,'REPLAY')
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path)
    a=p.parse_args();main(a.root,a.source)
