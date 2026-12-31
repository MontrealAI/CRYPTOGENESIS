"""Separate disposable TEST: actual 49 local peers with first proposer unavailable, durable workspace restart.

Each peer fetches and verifies the complete native certified prefix itself, then
opens native Store with its existing authenticated checkpoint interface. This
is not a direct-controller settlement and uses no production credentials.
The exact H66 command and native per-identity round journals survive a local
executor disconnect if workspace storage survives. A controller and the native
Store both use exclusive local locks. No copying or cross-host signer fencing.
"""
import argparse,fcntl,os,socket,multiprocessing as mp,time,sqlite3,shutil
from pathlib import Path
from contextlib import suppress
from threading import Thread
from http.server import ThreadingHTTPServer
from cryptogenesis import codec,crypto,wallet
from qualification.chained_peer import verify_seal
from qualification.distributed_peer import _Server,_Handler,leader
from committee_thirtytwo_peer_v2 import ThirtyTwoPeer,ThirtyTwoCohort,RegistryStore,PrefixHandler,get_prefix
from committee_fortynine_peer_prefix import prefix
from registry_group_native_lab import RegistryBound
from sustained_round_lab import need
from committee_record_frames import read_record as read,write_record
from research.operational_sovereignty.engine import exercise as e
from hashlib import sha256
from committee_framed_transport import seal_pull,persist,read_persisted
from committee_packet_channels import Handler,ChannelPeer,publish
from committee_packet_shared_cache import SharedChannelReceiver
from committee_packet_cache_reclaim import compact_authorized_pool,retained_bytes
from committee_framed_transport import hashof
from qualification.round_transcript import _Rules
from committee_seal_frames import pack

class DurablePeer(ThirtyTwoPeer):
    def __init__(self,identity,node,bound,commands,server,scenario):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=crypto.OpenSSLCrypto()
        self.terminal_height=66;self.seals={};self.sources={};self.db=self.peer=None
        self.intern_sweeps=0;self.interned_references=0;self.max_before=0;self.max_after=0;self.max_single_sweep_saved=0;self.approved_unchanged_checks=0
        self.status=node/'status.json';self.store_path=node/'validated';self.round_wait=scenario['round_wait']
        base=RegistryBound(bound,self.backend);h=scenario['prefix_height']
        for i in range(1,h+1):base.commit(get_prefix(scenario['prefix_port'],i))
        need(h==65 and base.height==h and base.tip==scenario['prefix_tip'] and base.validator_count==49 and base.quorum==33 and identity in base.state['validators'],'AUTHENTICATED_PREFIX')
        self.ledger=base.fork();self.initial_height=h
        keys=wallet.load_wallet(node/'wallet.json',self.backend)
        need({a:k.public_key for a,k in keys.items()}==base.state['validators'][identity]['keys'],'PINNED_DISPOSABLE_IDENTITY')
        # Existing native Store certified_base entry point retains verified base
        # identity and authenticates every subsequent native block and vote lock.
        self.store=RegistryStore(self.store_path,bound,validator=identity,keys=keys,crypto=self.backend,wallet_resolver=self.resolve_wallet,certified_base=base)
        try:
            need(self.store.validator==identity and self.store.keys is not None,'ACTIVE_SIGNER')
            p=self.framed_path(66)
            if (p/'source.json').exists():
                source,seal=read_persisted(p)
                # Existing signed command is exactly the one accepted by the
                # original process. Verify before touching durable Store.
                self.accept(seal,source,durable=True)
            need(self.store.ledger.height==self.ledger.height and self.store.ledger.tip==self.ledger.tip and self.store.ledger.state==self.ledger.state,'DURABLE_STORE_DIVERGENCE')
            self.bootstrap=dict(validator=identity,received_blocks=h,tip=base.tip,native_store_height=h)
            bp=node/'bootstrap.json'
            if bp.exists():need(wallet.read_json(bp)==self.bootstrap,'BOOTSTRAP_REWRITE')
            else:wallet.write_json(bp,self.bootstrap)
            self.report()
        except BaseException:self.store.close();raise

    def framed_path(self,h):return self.node/'framed-certificates'/str(h)
    def _install_certified(self,seal,advanced,source,*,durable=False):
        height=advanced.height;native=seal['native_block']
        need(height==66 and self.store.validator is not None,'FIXTURE_SCOPE')
        root=self.framed_path(height)
        if not durable:
            manifest,parts=persist(root,source,seal)
        else:
            manifest,parts=pack(seal)
        # Verify durable bytes again before committing; no oversized native codec call.
        saved_source,saved=read_persisted(root)
        need(saved_source==source and saved==seal,'DURABLE_READBACK')
        self.seals[height]=seal
        if self.store.ledger.height<height:self.store.commit(native)
        need(self.store.block(height)==native,'DURABLE_NATIVE_MISMATCH')
        self.ledger=advanced;self.sources[height]=source
        path=f'/framed-seal/{height}'
        self.server.framed_seals={path:manifest,**{path+'/'+k:v for k,v in parts.items()}}
        if not durable:self.report()
    def report(self):
        super().report()
        wallet.write_json(self.node/'transport.json',dict(max_packet_count=self.server.max_packet_count,max_channel_count=self.server.max_channel_count,max_packet_bytes=self.server.max_packet_bytes,packet_body_bytes=sum(c.body_bytes for c in getattr(self,'receivers',{}).values()),packet_requests=sum(c.requests for c in getattr(self,'receivers',{}).values()),unchanged_manifest_polls=sum(c.unchanged_polls for c in getattr(self,'receivers',{}).values()),unique_cached_packet_bytes=sum(map(len,getattr(self,'packet_pool',{}).values())),shared_hits=sum(c.shared_hits for c in getattr(self,'receivers',{}).values()),native_authorized_cache_bytes=sum(map(len,getattr(self,'approved_pool',{}).values())),intern_sweeps=self.intern_sweeps,interned_references=self.interned_references,peak_unique_raw_bytes_before_sweep=self.max_before,peak_unique_raw_bytes_after_sweep=self.max_after,max_single_sweep_saved_raw_bytes=self.max_single_sweep_saved,approved_unchanged_checks=self.approved_unchanged_checks),replace=True)
    def close_round(self):
        super().close_round()
        self.server.channel_snapshot=publish([])
        self.receivers={};self.packet_pool={};self.approved_pool={}
    def begin_height(self):
        self.close_round();proposals=self.proposals();rules=_Rules.from_certified_parent(self.ledger,proposals)
        self.store._check_signing_keys()
        path=self.node/f"round-{rules.anchor['height']}.sqlite3";need(not path.is_symlink(),'ROUND_PATH')
        self.db=sqlite3.connect(path,isolation_level=None);path.chmod(0o600)
        self.peer=ChannelPeer(self.identity,self.store,self.db,rules,proposals,self.store.keys,self.server,None,install=self.install_local,round_wait=self.round_wait)
    def poll(self,endpoints):
        if self.ledger.height>=self.terminal_height or self.command() is None:
            self.close_round();return
        h=self.ledger.height+1
        for name,port in endpoints.items():
            if name==self.identity:continue
            seal=seal_pull(port,h)
            if seal is not None:
                try:advanced=verify_seal(self.ledger,seal,self.proposals())
                except (ValueError,KeyError,TypeError):continue
                self._install_certified(seal,advanced,'peer-sync');self.close_round();return
        if self.peer is None:self.begin_height()
        for name in self.peer.roster:
            if name!=self.identity:
                receiver=self.receivers.setdefault(name,SharedChannelReceiver(self.approved_pool))
                for packet in receiver.pull(endpoints[name],skip_unchanged=True):
                    self.peer.receive(packet)
                    # Only an exact native-inbox entry can seed another receiver.
                    # Existing native receive checks every newly observed packet.
                    try:accepted=self.peer.inbox.get(self.peer.index(packet))==packet
                    except (TypeError,KeyError,ValueError):accepted=False
                    if accepted:
                        b=codec.canonical(packet);self.approved_pool.setdefault(hashof(b),b)
                # Deduplicate identical raw bytes across same-round peers.
                for c in receiver.channels.values():
                    for h,b in c.raw.items():
                        c.raw[h]=self.packet_pool.setdefault(h,b)
        live={h for receiver in self.receivers.values() for c in receiver.channels.values() for h in c.raw}
        self.packet_pool={h:b for h,b in self.packet_pool.items() if h in live}
        # Intern-only selected after matched comparison. Never prune approved
        # objects during the native height; raw-pool/channel bytes remain
        # exact. Before/after are observed within a sweep, not a matched
        # independent baseline execution or total process memory.
        before=retained_bytes(self.approved_pool,self.receivers.values(),self.packet_pool)
        approved_before=set(self.approved_pool)
        self.interned_references+=compact_authorized_pool(self.approved_pool,self.receivers.values(),self.packet_pool,reclaim_unreferenced=False)
        after=retained_bytes(self.approved_pool,self.receivers.values(),self.packet_pool)
        need(set(self.approved_pool)==approved_before and before['approved_bytes']==after['approved_bytes'] and after['unique_raw_bytes']<=before['unique_raw_bytes'],'INTERN_ONLY_NO_PRUNING_OR_GROWTH')
        self.intern_sweeps+=1;self.approved_unchanged_checks+=1
        self.max_before=max(self.max_before,before['unique_raw_bytes']);self.max_after=max(self.max_after,after['unique_raw_bytes'])
        self.max_single_sweep_saved=max(self.max_single_sweep_saved,before['unique_raw_bytes']-after['unique_raw_bytes'])
        self.peer.consensus();self.peer.apply()
        if self.peer.completed:self.close_round()
        else:self.peer.publish()

def run_peer(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stop):
    server=_Server(reservation.getsockname(),Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate();server.wire=b'[]';server.channel_snapshot=publish([]);server.framed_seals={};server.max_packet_count=server.max_channel_count=server.max_packet_bytes=0;server.capture_path=Path(root)/identity/'packet-snapshot';server.captured_over100=(server.capture_path/'index.json').exists()
    thread=Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05});thread.start()
    peer=None
    try:
        peer=DurablePeer(identity,Path(root)/identity,bound,commands,server,scenario);ready.value=1
        while not start.value:
            if stop.value:return
            time.sleep(.025)
        while not stop.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        if peer:peer.close()
        server.shutdown();server.server_close()

class DurableCohort(ThirtyTwoCohort):
    def wait(self,predicate,condition):
        # Observation budget scales with actual work; native protocol unchanged.
        start=time.monotonic()
        while time.monotonic()-start<1500:
            for process,_ in self.members.values():need(process.exitcode is None,f'PEER_EXIT {process.name} {condition} {process.exitcode}')
            result=predicate()
            if result:return result
            time.sleep(.1)
        raise TimeoutError(condition)

    def __init__(self,root,bound,commands,roster,scenario):
        self.root,self.genesis,self.proposals=root,bound,commands
        self.roster=tuple(sorted(roster));self.scenario=scenario;self.runner=run_peer
        self.context=mp.get_context('spawn')
        self.start_rounds=self.context.Value('b',0,lock=False);self.stop=self.context.Value('b',0,lock=False)
        self.members={};self.reservations={};self.endpoints={}
        for identity in self.roster:
            # Never copy/rewrite the existing unique process wallet on restart.
            p=root/identity/'wallet.json';need(p.is_file() and not p.is_symlink(),'WALLET_PATH')
            reserved=socket.socket(socket.AF_INET,socket.SOCK_STREAM);reserved.bind(('127.0.0.1',0))
            self.reservations[identity]=reserved;self.endpoints[identity]=reserved.getsockname()[1]

def prepare(root,source):
    t=prefix(root,source);need(t.ledger.height==65,'DIRECT_PREFIX')
    roster=t.ledger.state['validators'];work=root/'peer-work';work.mkdir(mode=0o700)
    for n in sorted(roster):
        wallet.save_wallet(work/n/'wallet.json',t.keys[n])
        need((work/n).stat().st_mode&0o077==0,'PRIVATE_WALLET_DIRECTORY')
    commands=root/'intents';commands.mkdir(mode=0o700)
    p=t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=20,fee=9)))
    proposal=t.ledger.prepare_block([p]);command=dict(parent=t.ledger.tip,height=66,intent=p,timestamp=proposal.get('timestamp'))
    wallet.write_json(commands/'66.json',command)
    # Key-free durable prepare marker binds exact command and certified origin.
    ids=tuple(sorted(roster));first=leader(ids,0,66);second=leader(ids,1,66)
    need(first!=second,'DISTINCT_LEADERS');offline=[first]+[n for n in ids if n not in (first,second)][:15]
    marker=dict(origin=t.origin,prefix_tip=t.ledger.tip,height=65,roster=sorted(roster),offline=offline,initial_proposer=first,successor_proposer=second,command_sha256=sha256((commands/'66.json').read_bytes()).hexdigest(),scope='disposable locally retained TEST keys only')
    wallet.write_json(root/'prepared.json',marker)
    print('DURABLE_PREPARE_COMPLETE',t.ledger.tip,flush=True)

def execute(root,source,bootstrap_only=False):
    marker=wallet.read_json(root/'prepared.json');bound=read(root/'bound.json');base=RegistryBound(bound)
    need(e.manifest(source)==bound['edition'],'EXACT_SOURCE')
    for h in range(1,66):base.commit(read(root/str(h))['block'])
    roster=tuple(sorted(base.state['validators']));commands=root/'intents';work=root/'peer-work'
    raw=(commands/'66.json').read_bytes();command=codec.loads(raw)
    need(marker['origin']==base.chain_id and marker['prefix_tip']==base.tip and marker['roster']==list(roster) and marker['command_sha256']==sha256(raw).hexdigest() and command['parent']==base.tip and command['height']==66 and len(roster)==49,'PREPARED_BINDING')
    offline=tuple(marker['offline']);online=tuple(n for n in roster if n not in offline)
    need(len(offline)==16 and len(set(offline))==16 and set(offline)<=set(roster) and len(online)==33 and leader(roster,0,66)==marker['initial_proposer'] in offline and leader(roster,1,66)==marker['successor_proposer'] in online,'EXACT_PROPOSER_LOSS_BINDING')
    proposal=base.prepare_block([command['intent']],timestamp=command['timestamp'])
    # Single declared run sequence; snapshots retained key-free separately.
    evidence=root/'peer-round-evidence';evidence.mkdir(mode=0o700,exist_ok=True)
    run=1
    while (evidence/f'run-{run}-start.json').exists():run+=1
    wallet.write_json(evidence/f'run-{run}-start.json',dict(run=run,command_sha256=marker['command_sha256'],prefix_tip=base.tip,bootstrap_only=bootstrap_only))
    server=ThreadingHTTPServer(('127.0.0.1',0),PrefixHandler)
    server.blocks={f'/prefix/{h}':codec.canonical(read(root/str(h))['block']) for h in range(1,66)}
    Thread(target=server.serve_forever,daemon=True).start()
    scenario=dict(prefix_port=server.server_port,prefix_height=65,prefix_tip=base.tip,terminal=66,round_wait=240)
    try:
      with DurableCohort(work,bound,str(commands.resolve()),roster,scenario) as c:
        started=time.monotonic();c.start(roster)
        def statuses(names=roster):
            out=[]
            for n in names:
                p=work/n/'status.json'
                if not p.exists():return None
                v=wallet.read_json(p)
                if v['pid']!=c.members[n][0].pid:return None
                out.append(v)
            return out
        boot=c.wait(statuses,'durable bootstraps')
        for v in boot:
            n=v['identity'];b=wallet.read_json(work/n/'bootstrap.json')
            need(b==dict(validator=n,received_blocks=65,tip=base.tip,native_store_height=65),'EXACT_BOOTSTRAP')
            if v['height']==65:need(v['store_height']==65 and v['tip']==base.tip and v['state_root']==base.state_commitment(),'PREFIX_STATUS')
            elif v['height']==66:
                _,seal=read_persisted(work/n/'framed-certificates/66');adv=verify_seal(base,seal,[proposal])
                need(v['store_height']==66 and v['tip']==adv.tip and v['state_root']==adv.state_commitment(),'RESTORED_NATIVE_CERTIFICATE')
            else:raise ValueError('UNEXPECTED_STORE_HEIGHT')
        wallet.write_json(evidence/f'run-{run}-boot.json',dict(milliseconds=round((time.monotonic()-started)*1000),statuses=boot))
        print('DURABLE_BOOTSTRAPS',run,len(boot),flush=True)
        if bootstrap_only:
            # All 49 peers must be shut down before the next controller starts.
            need(all(v['height']==65 for v in boot),'UNEXPECTED_ALREADY_CERTIFIED')
            return
        stopped={n:c.stop_role(n) for n in offline}
        wallet.write_json(evidence/f'run-{run}-offline.json',dict(stopped_pids=stopped,online=list(online),initial_proposer=marker['initial_proposer'],successor_proposer=marker['successor_proposer'],command_sha256=marker['command_sha256']))
        need(set(c.members)==set(online),'EXACT_AVAILABLE_QUORUM')
        print('FIRST_PROPOSER_AND_FIFTEEN_OTHERS_STOPPED',run,marker['initial_proposer'],flush=True)
        c.start_rounds.value=1
        def done():
            out=statuses(online)
            if out and all(v['height']==v['store_height']==66 for v in out):return out
        final=c.wait(done,'remaining 33 native Stores certify same H66')
        seals=[]
        for v in final:
            n=v['identity'];p=work/n/'framed-certificates/66';source,seal=read_persisted(p)
            need(source==v['sources']['66'],'ACTUAL_PEER_SEAL')
            adv=verify_seal(base,seal,[proposal]);need(adv.tip==v['tip'] and adv.state_commitment()==v['state_root'],'EXACT_PEER_STATE')
            seals.append(seal)
            dest=evidence/f'66-{n}'
            shutil.copytree(p,dest)
            shutil.copyfile(work/n/'transport.json',dest/'transport.json')
            if (work/n/'packet-snapshot/index.json').exists():shutil.copytree(work/n/'packet-snapshot',dest/'packets')
        need(all(z['proposal']['round']==1 and z['proposal']['validator']==marker['successor_proposer'] and z['proposal']['prior']==-1 and len(z['timeouts'])==1 and {p['validator'] for p in z['timeouts'][0]}==set(online) and set(z['native_block']['certificate'])==set(online) for z in seals),'EXACT_FIRST_VIEW_CHANGE_AND_QUORUM')
        state=verify_seal(base,seals[0],[proposal]);need(all(verify_seal(base,z,[proposal]).state==state.state for z in seals),'FINAL_DIVERGENCE')
        receipt=base.commit(seals[0]['native_block']);need(base.state==state.state,'CONTROLLER_REPLAY')
        write_record(root/'66',dict(block=seals[0]['native_block'],receipt=receipt,state=base.state))
        persist(root/'framed-seal-66',final[0]['sources']['66'],seals[0])
        wallet.write_json(evidence/f'run-{run}-final.json',final)
        try:codec.canonical(seals[0])
        except codec.CodecError as exc:need('byte limit' in str(exc),'UNEXPECTED_NATIVE_REFUSAL');legacy_refusal=str(exc)
        else:raise ValueError('EXPECTED_OVER_LIMIT_SEAL')
        manifest,parts=pack(seals[0])
        wallet.write_json(root/'summary.json',dict(legacy_refusal=legacy_refusal,framed_bytes=len(manifest)+sum(map(len,parts.values())),component_count=len(parts),max_component_bytes=max(map(len,parts.values())),scope='distinct 49-peer native-authorized cache identity interning first-proposer-loss fixture; no eviction or field independence',origin=base.chain_id,tip=base.tip,height=66,prefix_height=65,round=seals[0]['precommits']['round'],native_quorum=len(seals[0]['native_block']['certificate']),run=run,offline=list(offline),initial_proposer=marker['initial_proposer'],successor_proposer=marker['successor_proposer'],command_sha256=marker['command_sha256'],supply_atoms=sum(v['balance'] for v in base.state['accounts'].values())))
        print('DURABLE_49_PEER_VIEW_CHANGE_CERTIFIED',base.height,base.tip,flush=True)
    finally:server.shutdown();server.server_close()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);p.add_argument('--prepare',action='store_true');p.add_argument('--bootstrap-only',action='store_true');a=p.parse_args()
    root=a.root.resolve();lock=root.parent/(root.name+'.controller.lock')
    fd=os.open(lock,os.O_RDWR|os.O_CREAT|getattr(os,'O_NOFOLLOW',0),0o600)
    with os.fdopen(fd,'a+b') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.prepare:prepare(root,a.source)
        else:execute(root,a.source,a.bootstrap_only)
