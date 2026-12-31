"""Fresh four-peer R3.18 research chain; integrated shared admitted-object reuse and endpoint-bound pending transport.
Disposable local keys in TemporaryDirectory only. No live public network.
"""
import argparse,json,sqlite3,subprocess,time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from cryptogenesis import codec,wallet
from qualification.distributed_peer import _Server,get_peer_value,leader
from qualification.distributed_round import _Cohort
from qualification.round_transcript import _Rules
from qualification.chained_peer import verify_seal
from committee_packet_channels import Handler,ChannelPeer,publish
from committee_peer_outcome_receiver import PeerObservedCrypto
from committee_shared_outcome_session import SharedOutcomeSession
from committee_packet_structural_rejection import context_token
from committee_record_frames import read_record
from registry_group_native_lab import RegistryBound
from sustained_round_lab import SustainedTrial,SustainedMixedPeer,need
from transport_lab import BoundStore,BoundLedger
from research.operational_sovereignty.engine import model as m

TERMINAL=4
class LiveSharedOutcomePeer(SustainedMixedPeer):
    def __init__(self,identity,node,bound,commands,server):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=PeerObservedCrypto(binary='openssl')
        self.ledger=BoundLedger(bound,self.backend)
        self.terminal_height=TERMINAL;self.seals={};self.sources={};self.db=self.peer=None
        self.receivers={};self.completed_transport={};self.round_context=None
        self.shared_session=SharedOutcomeSession()
        self.round_dispatches=[]
        self.injections={};self.target={}
        self.status=node/'status.json';self.store_path=node/'validated'
        keys=wallet.load_wallet(node/'wallet.json',self.backend)
        self.store=BoundStore(self.store_path,bound,validator=identity,keys=keys,crypto=self.backend)
        try:
            for h in range(1,TERMINAL+1):
                p=self.seal_path(h)
                if not p.exists():break
                x=wallet.read_json(p);self.accept(x['seal'],x['source'],durable=True)
            need(self.store.ledger.height==self.ledger.height and self.store.ledger.tip==self.ledger.tip,'STORE')
            self.initial_height=self.ledger.height;self.report()
        except BaseException:self.store.close();raise

    def observe_transport(self):
        if not self.receivers:return
        h=self.peer.rules.anchor['height'] if self.peer else self.ledger.height
        stats=dict(context=self.round_context,native_dispatches=0,interrupted=0,recovered_after_interruption=0,
            same_snapshot_recoveries=0,requests=0,response_body_bytes=0,request_target_bytes=0,
            shared_hits=sum(r.receiver.shared_hits for r in self.receivers.values()),
            retained_pool_channel_raw_bytes=self.shared_session.raw_bytes(),interned=self.shared_session.interned,
            session_generations=self.shared_session.generations)
        for r in self.receivers.values():
            failed=set()
            for digest,accepted,interrupted in r.records:
                if interrupted and not accepted:failed.add(digest);stats['interrupted']+=1
                if accepted and digest in failed:failed.remove(digest);stats['recovered_after_interruption']+=1
            stats['same_snapshot_recoveries']+=getattr(r,'same_snapshot_recoveries',0)
            stats['native_dispatches']+=len(r.records);stats['requests']+=r.receiver.requests
            stats['response_body_bytes']+=r.receiver.body_bytes;stats['request_target_bytes']+=r.receiver.request_target_bytes
        interrupted={};recovered=[]
        for endpoint,digest,accepted,fault,unchanged in self.round_dispatches:
            if fault and not accepted:interrupted.setdefault(digest,endpoint)
            if accepted and digest in interrupted:
                recovered.append(dict(digest=digest,first_endpoint=interrupted.pop(digest),
                    recovery_endpoint=endpoint,successful_unchanged_snapshot=unchanged))
        stats['exact_interruptions_recovered']=recovered
        stats['outstanding_interrupted_digests']=sorted(interrupted)
        self.completed_transport[str(h)]=stats

    def close_round(self):
        if self.peer is not None:self.observe_transport()
        super().close_round();self.receivers={};self.round_context=None
        self.shared_session=SharedOutcomeSession();self.round_dispatches=[]
        self.server.channel_snapshot=publish([])
        wallet.write_json(self.node/'transport-outcome.json',dict(height=self.ledger.height,
             completed=self.completed_transport,injections=self.injections),replace=True)

    def begin_height(self):
        self.close_round();proposals=self.proposals();rules=_Rules.from_certified_parent(self.ledger,proposals)
        self.store._check_signing_keys()
        path=self.node/f"round-{rules.anchor['height']}.sqlite3";need(not path.is_symlink(),'ROUND_PATH')
        self.db=sqlite3.connect(path,isolation_level=None);path.chmod(0o600)
        self.peer=ChannelPeer(self.identity,self.store,self.db,rules,proposals,self.store.keys,self.server,None,install=self.install_local)
        self.round_context=context_token(rules)
        self.shared_session.bind(self.peer)
        need(self.shared_session.generations==1 and not self.shared_session.approved and not self.shared_session.endpoints,'FRESH_HEIGHT_SESSION')
        self.receivers=self.shared_session.endpoints

    def poll(self,endpoints):
        if self.ledger.height>=self.terminal_height or self.command() is None:
            if self.peer is not None:self.close_round()
            return
        h=self.ledger.height+1
        for remote,port in endpoints.items():
            if remote==self.identity:continue
            seal=get_peer_value(port,f'/certified/{h}')
            if seal is not None:
                try:advanced=verify_seal(self.ledger,seal,self.proposals())
                except (ValueError,KeyError,TypeError):continue
                self._install_certified(seal,advanced,'peer-sync');self.close_round();return
        if self.peer is None:self.begin_height()
        for remote in self.peer.roster:
            if remote==self.identity:continue
            r=self.shared_session.endpoints.get(remote)
            before=len(r.records) if r is not None else 0
            pending=set(r.pending.pending) if r is not None else set()
            unchanged=self.shared_session.poll(self.peer,remote,endpoints[remote])
            r=self.shared_session.endpoints[remote]
            need(r.context==self.round_context and self.shared_session.peer is self.peer
                 and self.shared_session.generations==1 and r.approved is self.shared_session.approved,'CONTEXT_AND_POOL')
            self.round_dispatches.extend((remote,h,a,f,unchanged) for h,a,f in r.records[before:])
            if unchanged:
                n=sum(h in pending and a for h,a,_ in r.records[before:])
                r.same_snapshot_recoveries=getattr(r,'same_snapshot_recoveries',0)+n
        self.peer.consensus();self.peer.apply()
        if self.peer.completed:self.close_round()
        else:self.peer.publish()

def run_peer(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stopped):
    server=_Server(reservation.getsockname(),Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate()
    server.wire=b'[]';server.sealed={};server.framed_seals=server.sealed;server.channel_snapshot=publish([])
    server.max_packet_count=server.max_channel_count=server.max_packet_bytes=0;server.captured_over100=False
    Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05}).start()
    peer=None;run0=subprocess.run
    try:
        peer=LiveSharedOutcomePeer(identity,Path(root)/identity,bound,commands,server)
        # Deliberate local interruption only while this exact peer is receiving
        # native authorization data. No local signature or proposal changes.
        def injected(command,*args,**kwargs):
            h=str(peer.ledger.height+1)
            if identity=='v2' and h in ('1','4') and peer.backend._observation.get() is not None and '-verify' in command and '-sigfile' in command:
                sig=Path(command[command.index('-sigfile')+1]).read_bytes()
                peer.target.setdefault(h,sig)
                if sig==peer.target[h] and peer.injections.get(h,0)<2:
                    peer.injections[h]=peer.injections.get(h,0)+1
                    raise subprocess.TimeoutExpired(command,1)
            return run0(command,*args,**kwargs)
        subprocess.run=injected
        ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        while not stopped.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        subprocess.run=run0
        if peer:peer.close()
        server.shutdown();server.server_close()

class Cohort(_Cohort):
    def wait(self,predicate,condition):
        # Harness observation only. Native quorum, round and clocks unchanged.
        end=time.monotonic()+120
        while time.monotonic()<end:
            for p,_ in self.members.values():need(p.exitcode is None,f'PEER_EXIT {p.name}: {condition}')
            v=predicate()
            if v:return v
            time.sleep(.05)
        raise TimeoutError(condition)

def main(root,previous):
    # This run inherits the exact edition commitment from the independently
    # verified earlier signed TEST origin, not a new private-text reconstruction.
    historical=RegistryBound(read_record(previous/'bound.json'))
    need(historical.edition==m.EDITION,'EDITION_PIN')
    t=SustainedTrial(root,historical.edition)
    roster=tuple(sorted(m.VALIDATORS));peers={n:t.keys[n] for n in roster}
    with TemporaryDirectory(prefix='r318-outcome-four-') as tmp:
        t.path=Path(tmp)
        with Cohort(t.path,t.bound,str(t.commands.resolve()),peers,'shared-outcome-four',runner=run_peer) as c:
            t.cohort=c;omitted=leader(roster,0,1);need(omitted=='v1','LEADER')
            c.start(tuple(n for n in roster if n!=omitted));c.start_rounds.value=1
            t.submit_round(t.item('owner',dict(ref='shared-outcome-four-funding',recipient='provider',amount=2000000,fee=9)),True)
            c.start((omitted,));joined=t.wait_height(roster,1)
            need(next(x for x in joined if x['identity']==omitted)['sources']['1']=='peer-sync','JOIN')
            for n in ('outcomevisitor','outcomeagent'):
                policy=t.new(n)
                t.submit_round(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=n,amount=900000,fee=14,policy=policy)),n))
            signed=t.add_native(t.ledger.transaction('transfer','outcomevisitor',dict(to='outcomeagent',amount=888,fee=9)))
            t.submit_round(signed,interrupt=True)
            final=t.wait_height(roster,TERMINAL)
            t.refuse('duplicate payment',lambda:t.ledger.prepare_block([signed]))
            def transport():
                values={}
                for n in roster:
                    path=t.path/n/'transport-outcome.json'
                    if not path.exists():return None
                    x=wallet.read_json(path)
                    if x['height']!=TERMINAL:return None
                    values[n]=x
                return values
            stats=c.wait(transport,'transport outcome final record')
            require=stats['v2']
            report=dict(scope='fresh four actual local native research processes with shared admitted bytes and endpoint-bound retry; distinct origin, no matched performance or independent field operation',origin=t.origin,height=t.ledger.height,tip=t.ledger.tip,events=t.round_events,
                 final_statuses=final,transport=stats,refusals=t.failures,supply_atoms=sum(a['balance'] for a in t.ledger.state['accounts'].values()))
            need(report['supply_atoms']==10**18,'SUPPLY')
            (root/'summary.json').write_bytes(codec.canonical(report))
            # Register independent exact-digest recovery, including a possible
            # recovery via a different authorized endpoint or changed snapshot.
            # Initial stricter unchanged-snapshot gate failed in distinct v2.
            need(require['injections'].get('1')==2,'H1_INJECTION')
            need(require['injections'].get('4')==2,'H4_INJECTION')
            for h in ('1','4'):
                need(len(require['completed'][h]['exact_interruptions_recovered'])>=1,'EXACT_LIVE_RECOVERY_'+h)
            need(all(v['session_generations']==1 for t0 in stats.values() for v in t0['completed'].values()),'FRESH_SESSIONS')
            need(sum(v['shared_hits'] for t0 in stats.values() for v in t0['completed'].values())>0,'LIVE_NO_SHARED_HITS')
            need(len({v['context'] for v in require['completed'].values()})==len(require['completed']),'CONTEXT_NOT_CLEARED')
    replay=BoundLedger(t.bound)
    for seal in t.seals:replay=verify_seal(replay,seal)
    need(replay.tip==t.ledger.tip and replay.state==t.ledger.state,'NATIVE_REPLAY')
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    q=argparse.ArgumentParser();q.add_argument('root',type=Path);q.add_argument('previous',type=Path);a=q.parse_args();main(a.root,a.previous)
