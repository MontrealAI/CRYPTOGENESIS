"""Fresh TEST: directly certified prefix followed by genuine independent local
process/Store peer rounds with an active 32-seat roster. No field independence.
No deployed or native protocol changes; explicit laboratory pacemaker parameter.
"""
import argparse,secrets,time,sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from contextlib import suppress
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from http.client import HTTPConnection
from threading import Thread
from cryptogenesis import codec,crypto,wallet,ledger as L
from qualification.distributed_round import _Cohort
from qualification.distributed_peer import _Server,_Handler,Peer,leader
from qualification.round_transcript import _Rules
from qualification.chained_peer import verify_seal
from registry_group_native_lab import RegistryTrial,RegistryBound,record_for,commitment,seed_of,pin_for_draw,WITNESSES
from cryptogenesis.node import Store
class RegistryStore(Store):
    _ledger_type=RegistryBound
from dynamic_round_lab import DynamicPeer
from sustained_round_lab import SustainedTrial,need
from research.operational_sovereignty.engine import exercise as e,model as m
from century_lab import utc
import group_counted_committee as grp

class PrefixHandler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        b=self.server.blocks.get(self.path)
        with suppress(BrokenPipeError,ConnectionResetError):
            self.send_response(404 if b is None else 200)
            self.send_header('Content-Length',str(len(b) if b else 0));self.end_headers()
            if b:self.wfile.write(b)

def get_prefix(port,height):
    connection=HTTPConnection('127.0.0.1',port,timeout=15)
    try:
        connection.request('GET',f'/prefix/{height}')
        r=connection.getresponse();need(r.status==200,'PREFIX_MISSING')
        data=r.read(codec.MAX_BYTES+1);x=codec.loads(data);need(codec.canonical(x)==data and x['body']['height']==height,'PREFIX_NONCANONICAL_OR_HEIGHT')
        return x
    finally:connection.close()

class ThirtyTwoPeer(DynamicPeer):
    def __init__(self,identity,node,bound,commands,server,scenario):
        self.identity,self.node,self.genesis,self.commands,self.server=identity,node,bound,Path(commands),server
        self.backend=crypto.OpenSSLCrypto()
        self.terminal_height=scenario['terminal'];self.seals={};self.sources={}
        self.db=self.peer=None;self.status=node/'status.json';self.store_path=node/'validated'
        self.round_wait=scenario['round_wait'];h=scenario['prefix_height']
        self.store=RegistryStore(self.store_path,bound,crypto=self.backend)
        try:
            need(self.store.ledger.height==0,'FRESH_PEER_STORE_REQUIRED')
            keys=wallet.load_wallet(node/'wallet.json',self.backend)
            # Every peer fetches independently and authenticates native data.
            prefix=[get_prefix(scenario['prefix_port'],i) for i in range(1,h+1)]
            if identity in self.store.ledger.genesis['validators']:
                self.store.close()
                self.store=RegistryStore(self.store_path,bound,validator=identity,keys=keys,crypto=self.backend,wallet_resolver=self.resolve_wallet)
                for block in prefix:self.store.commit(block)
            else:
                anchor=self.store.install_member(identity,None,scenario['prefix_tip'],keys,blocks=prefix)
                need(anchor==dict(validator=identity,height=h,tip=scenario['prefix_tip']),'BOOTSTRAP_MISMATCH')
                self.store.close()
                self.store=RegistryStore(self.store_path,bound,validator=identity,crypto=self.backend,wallet_resolver=self.resolve_wallet)
            need(self.store.ledger.height==h and self.store.ledger.tip==scenario['prefix_tip'] and self.store.ledger.validator_count==32,'PREFIX_TIP')
            need(self.store.validator==identity and self.store.keys is not None,'ACTIVE_SIGNER')
            self.ledger=self.store.ledger.fork();self.initial_height=h
            self.bootstrap=dict(validator=identity,received_blocks=h,tip=self.ledger.tip,native_store_height=self.store.ledger.height)
            wallet.write_json(node/'bootstrap.json',self.bootstrap)
            self.report()
        except BaseException:
            self.store.close();raise
    def begin_height(self):
        # Only explicit local lab pacemaker timing changes; actual signed
        # phases, native quorum, journaling, packet and seal rules unchanged.
        self.close_round();proposals=self.proposals();rules=_Rules.from_certified_parent(self.ledger,proposals)
        self.store._check_signing_keys()
        path=self.node/f"round-{rules.anchor['height']}.sqlite3"
        need(not path.is_symlink(),'ROUND_PATH')
        self.db=sqlite3.connect(path,isolation_level=None);path.chmod(0o600)
        self.peer=Peer(self.identity,self.store,self.db,rules,proposals,self.store.keys,self.server,None,install=self.install_local,round_wait=self.round_wait)
def run_thirtytwo(identity,reservation,endpoints,bound,commands,root,scenario,ready,start,stopped):
    server=_Server(reservation.getsockname(),_Handler,bind_and_activate=False)
    server.socket.close();server.socket=reservation;server.server_activate();server.wire,server.sealed=b'[]',{}
    thread=Thread(target=server.serve_forever,daemon=True,kwargs={'poll_interval':.05});thread.start()
    peer=None
    try:
        peer=ThirtyTwoPeer(identity,Path(root)/identity,bound,commands,server,scenario);ready.value=1
        while not start.value:
            if stopped.value:return
            time.sleep(.025)
        while not stopped.value:
            peer.poll(endpoints);time.sleep(.035)
    finally:
        if peer:peer.close()
        server.shutdown();server.server_close()

class ThirtyTwoCohort(_Cohort):
    def wait(self,predicate,condition):
        # Harness observation time, not a change to quorum or deadline rules.
        start=time.monotonic()
        while time.monotonic()-start<600:
            for process,_ in self.members.values():need(process.exitcode is None,f'PEER_EXIT {process.name} {condition} {process.exitcode}')
            v=predicate()
            if v:return v
            time.sleep(.1)
        print('OBSERVATION_EXPIRED',condition,flush=True)
        for identity in self.members:
            f=self.root/identity/'status.json'
            if f.exists():print(identity,wallet.read_json(f),flush=True)
        raise TimeoutError(condition)

def prefix(root,source):
    t=RegistryTrial(root,e.manifest(source));t.utc=utc(2027)
    (root/'bound.json').write_bytes(codec.canonical(t.bound))
    t.do('owner',dict(ref='fresh-peer-thirtytwo-fund',recipient='provider',amount=10000000,fee=9))
    for name in ('registryvisitor','registryagent'):
        p=t.new(name);t.submit(t.add_native(t.ledger.transaction('sponsor_account','provider',dict(account=name,amount=1000000,fee=14,policy=p)),name))
    for i in range(1,5):e.add(t,i,ready=i==4)
    t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=888,fee=9))))
    state=grp.build([r['member'] for r in t.pd['registry_control']['rows'].values()])
    for i in range(5,36):
        name='v'+str(i);p=t.new(name);record=record_for(name,p);edit=grp.edit_proof(state,record,True)
        t.submit(t.registry_item('registry_admit',dict(role=name,policy=p,member=record,prior=state[0].summary,proof=edit['global_path'],group_edit=edit)))
        state=grp.apply_edit(state,edit)
    combined=grp.root_of(state);need(combined['global_registry']['count']==35 and combined['group_registry']['count']==32,'REGISTRY_COUNTS')
    for size in (7,32):
        epoch=t.pd['registry_control']['epoch']+1;parent=t.ledger.tip
        reveals={n:secrets.token_hex(32) for n in WITNESSES}
        t.submit(t.registry_item('registry_commit',dict(epoch=epoch,size=size,registry=combined,commitments={n:commitment(t.origin,parent,epoch,n,v) for n,v in reveals.items()},sizing_evidence=codec.digest('peer-thirtytwo-candidate',[size,epoch]))))
        pending=deepcopy(t.pd['registry_control']['pending'])
        t.submit(t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=epoch,fee=9))))
        need(t.pd['registry_control']['pending']==pending,'PENDING_MUTATED')
        withheld={n:t.keys.pop(n) for n in WITNESSES}
        try:t.submit(t.registry_item('registry_reveal',dict(epoch=epoch,reveals=reveals)))
        finally:t.keys.update(withheld)
        seed=seed_of(t.origin,parent,epoch,reveals)
        params=dict(size=size,chain_id=t.origin,parent=parent,policy=pin_for_draw(),epoch=epoch,seed=seed)
        rr,proofs=grp.select(state,**params);need(len(grp.verify(rr,proofs,minimum_domains=size,**params))==size,'GROUP_SELECTION')
        t.submit(t.registry_item('registry_rotate',dict(epoch=epoch,proofs=codec.loads(grp.pack(proofs)))),interrupt=True)
        if size==7:t.submit(t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=7,fee=9))),interrupt=True)
    need(t.ledger.height==48 and t.ledger.validator_count==32,'PREFIX_EXPECTED_HEIGHT')
    t.replay();print('DIRECT_PREFIX_CERTIFIED',t.ledger.height,t.ledger.tip,flush=True)
    return t
def main(root,source):
    t=prefix(root,source);prefix_height=t.ledger.height;prefix_tip=t.ledger.tip
    roster=tuple(sorted(t.ledger.state['validators']));need(len(roster)==32 and t.ledger.quorum==22,'ROSTER')
    # Existing direct prefix is explicitly labeled. Only new H49+ rounds are peer-produced.
    server=ThreadingHTTPServer(('127.0.0.1',0),PrefixHandler)
    server.blocks={f'/prefix/{h}':codec.canonical(e.read(root/str(h))['block']) for h in range(1,prefix_height+1)}
    th=Thread(target=server.serve_forever,daemon=True);th.start()
    t.seals=[];t.round_events=[];t.commands=root/'intents';t.commands.mkdir(mode=0o700)
    # Attach existing controller methods without signing native round certificates.
    t.read_status=SustainedTrial.read_status.__get__(t);t.wait_height=SustainedTrial.wait_height.__get__(t)
    t.submit_round=SustainedTrial.submit_round.__get__(t)
    scenario=dict(prefix_port=server.server_port,prefix_height=prefix_height,prefix_tip=prefix_tip,terminal=50,round_wait=75)
    print('START_PEER_BOOTSTRAP',len(roster),flush=True)
    try:
        with TemporaryDirectory(prefix='fresh-native-thirtytwo-local-peers-') as tmp:
            t.path=Path(tmp)
            with ThirtyTwoCohort(t.path,t.bound,str(t.commands.resolve()),{n:t.keys[n] for n in roster},scenario,runner=run_thirtytwo) as c:
                t.cohort=c;started=time.monotonic();c.start(roster)
                statuses=t.wait_height(roster,prefix_height)
                for n in roster:
                    b=wallet.read_json(t.path/n/'bootstrap.json');need(b['received_blocks']==prefix_height and b['tip']==prefix_tip,'INDEPENDENT_BOOTSTRAP')
                    (root/f'bootstrap-{n}.json').write_bytes(codec.canonical(b))
                bootstrap_ms=round((time.monotonic()-started)*1000);print('PEER_BOOTSTRAP_COMPLETE_MS',len(statuses),bootstrap_ms,flush=True)
                snapshots=root/'peer-round-evidence';snapshots.mkdir(mode=0o700)
                (snapshots/'bootstrap-status.json').write_bytes(codec.canonical(statuses))
                def preserve(h,names):
                    observed=t.wait_height(names,h)
                    (snapshots/f'status-{h}.json').write_bytes(codec.canonical(observed))
                    for n in names:
                        f=t.path/n/'certificates'/f'{h}.json';payload=f.read_bytes()
                        need(codec.canonical(codec.loads(payload))+b'\n'==payload,'PEER_SEAL_WRITER_CANONICAL_NEWLINE')
                        (snapshots/f'{h}-{n}.json').write_bytes(payload)
                    return observed
                c.start_rounds.value=1
                p=t.add_native(t.ledger.transaction('transfer','registryagent',dict(to='registryvisitor',amount=20,fee=9)))
                t.submit_round(p,interrupt=True)
                preserve(49,roster)
                # Ten non-proposer processes unavailable; exactly quorum remains.
                proposer=leader(roster,0,50);offline=tuple(n for n in roster if n!=proposer)[:10]
                for n in offline:c.stop_role(n)
                online=tuple(n for n in roster if n not in offline);need(len(online)==22,'QUORUM_ONLINE')
                p=t.add_native(t.ledger.transaction('transfer','registryvisitor',dict(to='registryagent',amount=21,fee=9)))
                t.submit_round(p,interrupt=True)
                need(set(t.seals[-1]['native_block']['certificate'])==set(online),'EXACT_AVAILABLE_QUORUM')
                final=preserve(50,online)
                result=dict(scope='fresh direct native prefix H1-H48, actual local multiprocess peer rounds H49-H50; common admin; not field independence or distributed deployment',height=t.ledger.height,origin=t.origin,tip=t.ledger.tip,prefix_height=prefix_height,prefix_tip=prefix_tip,bootstrap_peer_count=len(statuses),bootstrap_milliseconds=bootstrap_ms,round_wait_seconds=75,rounds=t.round_events,offline=list(offline),active_peer_count=len(online),final=final,refusals=t.failures,supply_atoms=sum(x['balance'] for x in t.ledger.state['accounts'].values()))
                need(result['supply_atoms']==10**18,'SUPPLY')
                (root/'summary.json').write_bytes(codec.canonical(result))
    finally:server.shutdown();server.server_close()
    print('THIRTYTWO_PEER_NATIVE_PASS',t.ledger.height,flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('source',type=Path);a=p.parse_args();main(a.root,a.source)
