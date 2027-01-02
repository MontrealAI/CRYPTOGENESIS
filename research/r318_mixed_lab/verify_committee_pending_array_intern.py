"""Matched exact real loopback HTTP using actual Peer.receive on historic H65.
Both arms use the same shared approved cache and pending retries; only exact
pending/current raw array interning differs.
Three constructed remote snapshots; no signatures created or new settlement.
"""
import argparse,base64,json,sqlite3,subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from copy import deepcopy
from hashlib import sha256
from cryptogenesis import codec
from committee_framed_transport import need,read_persisted
from committee_record_frames import read_record
from committee_thirtytwo_peer_v2 import RegistryStore
from committee_packet_channels import ChannelPeer,Handler,publish
from committee_peer_outcome_receiver import PeerObservedCrypto
from committee_pending_array_intern import PendingInternSession,retained_session_arrays
from verify_committee_packet_shared_cache import packets_from
from qualification.distributed_peer import _Server
from qualification.round_transcript import _Rules

def token(p):return sha256(codec.canonical(p)).hexdigest()
def setup_server():
    s=_Server(('127.0.0.1',0),Handler)
    s.channel_snapshot=publish([]);s.framed_seals={}
    s.max_packet_count=s.max_channel_count=s.max_packet_bytes=0;s.captured_over100=False
    return s

def trial(root,base,body,timeouts,directory,intern):
    backend=PeerObservedCrypto(binary='openssl')
    verified=base.fork();verified.crypto=backend
    store=RegistryStore(directory/'store',read_record(root/'bound.json'),crypto=backend,certified_base=verified)
    need(store.validator is None and store.keys is None,'OBSERVER_ONLY')
    paths=[directory/'round.sqlite3',directory/'replacement.sqlite3']
    db=sqlite3.connect(paths[0],isolation_level=None)
    server=setup_server();local=setup_server()
    Thread(target=server.serve_forever,daemon=True).start()
    genuine=timeouts[0];g=token(genuine);altered=deepcopy(genuine)
    sig=base64.b64decode(genuine['signatures']['ml-dsa-65'],validate=True)
    m=bytearray(sig);m[0]^=1;altered['signatures']['ml-dsa-65']=base64.b64encode(m).decode('ascii')
    bad=token(altered);faults=0;run0=subprocess.run
    def injected(command,*args,**kwargs):
        nonlocal faults
        if '-verify' in command and '-sigfile' in command and faults<2:
            if Path(command[command.index('-sigfile')+1]).read_bytes()==sig:
                faults+=1;raise subprocess.TimeoutExpired(command,1)
        return run0(command,*args,**kwargs)
    try:
        rules=_Rules.from_certified_parent(store.ledger,[body])
        peer=ChannelPeer(sorted(rules.state['validators'])[0],store,db,rules,[body],None,local,None)
        session=PendingInternSession(intern=intern)
        def poll(endpoint,packets):
            server.channel_snapshot=publish(packets)
            return session.poll(peer,endpoint,server.server_port)
        with patch('subprocess.run',injected):
            need(not poll('a',[genuine,altered]),'FIRST')
            need(len(peer.inbox)==0,'FAIL_CLOSED')
            need(session.endpoints['a'].pending.pending.keys()=={g},'EXACT_PENDING')
            # Unrelated endpoint cannot inherit A's retry state.
            need(not poll('b',timeouts[1:]),'B_FIRST')
            need(len(peer.inbox)==32 and not session.endpoints['b'].pending.pending,'ENDPOINT_ISOLATION')
            need(poll('a',[genuine,altered]),'A_UNCHANGED')
            need(len(peer.inbox)==32 and not peer.quorum('timeout',0),'SECOND_FAIL_CLOSED')
            before=len(session.endpoints['a'].records)
            server.channel_snapshot=(b'{}',{})
            need(not session.poll(peer,'a',server.server_port),'INVALID_INDEX')
            need(len(session.endpoints['a'].records)==before,'STALE_RETRY')
            need(poll('a',[genuine,altered]),'A_RECOVERS')
            need(len(peer.inbox)==33 and peer.inbox.get(peer.index(genuine))==genuine,'RECOVERED_NATIVE')
            # Complete duplicate quorum appears at each endpoint. Every newly
            # observed packet still goes through original Peer.receive.
            need(not poll('c',timeouts+[altered]),'C_FIRST')
            need(not poll('b',timeouts+[altered]),'B_EXPAND')
            need(poll('c',timeouts+[altered]),'C_UNCHANGED')
            # Changed complete snapshot removes invalid raw bytes and later
            # restores them. Transport retention never becomes approval.
            need(not poll('b',timeouts),'B_DROP_ALTERED')
            need(not poll('b',timeouts+[altered]),'B_RETURN_ALTERED')
        need(faults==2,'EXACT_FAULT_COUNT')
        need(all(bad not in r.approved for r in session.endpoints.values()),'ALTERED_ADMISSION')
        need(all(not r.pending.pending for r in session.endpoints.values()),'PENDING_LEFT')
        inbox=sorted(map(token,peer.inbox.values()))
        need(inbox==sorted(map(token,timeouts)),'NATIVE_INBOX')
        peer._pace();need(peer.number==1,'NATIVE_QUORUM')
        proof=codec.loads(db.execute('SELECT proof FROM peer_timeouts WHERE number=0').fetchone()[0])
        need(sorted(map(token,proof))==inbox,'ORIGINAL_JOURNAL')
        need(db.execute('SELECT COUNT(*) FROM peer_outbox').fetchone()[0]==0 and db.execute('SELECT COUNT(*) FROM votes').fetchone()[0]==0,'NO_SIGNING')
        vals=list(session.endpoints.values())
        stats=dict(requests=sum(r.receiver.requests for r in vals),
            body_bytes=sum(r.receiver.body_bytes for r in vals),
            target_bytes=sum(r.receiver.request_target_bytes for r in vals),
            native_dispatches=sum(len(r.records) for r in vals),
            shared_hits=sum(r.receiver.shared_hits for r in vals),
            retained_pool_channel_raw_bytes=session.raw_bytes(),interned=session.interned,
            native_inbox=inbox,round=peer.number,explicit_interruptions=faults,
            extended_retained=retained_session_arrays(session),extended_peak=session.peak_raw_bytes,
            pending_replacements=session.pending_replacements,observations=session.observations,
            same_snapshot_recovery=True,invalid_snapshot_no_retry=True,altered_refused=True)
        # Distinct peer object with equivalent authenticated rules and fresh
        # native journal MUST re-fetch and re-authorize, not inherit the pool.
        old_pool=session.approved;old_ctx=session.context
        db.close();db=sqlite3.connect(paths[1],isolation_level=None)
        peer=ChannelPeer(peer.identity,store,db,rules,[body],None,local,None)
        session.bind(peer)
        need(session.context==old_ctx and session.generations==2 and session.approved is not old_pool
            and not session.endpoints and not session.approved,'ATOMIC_SAME_CONTEXT_REPLACEMENT')
        need(not poll('c',timeouts),'REPLACEMENT_FRESH_FETCH')
        r=session.endpoints['c'];need(r.receiver.shared_hits==0 and len(peer.inbox)==33,'REPLACEMENT_REAUTHORIZED')
        stats['replacement_requests']=r.receiver.requests
        stats['replacement_body_bytes']=r.receiver.body_bytes
        stats['replacement_same_context_fresh']=True
        need(store.ledger.height==base.height and store.ledger.tip==base.tip,'HISTORY_CHANGED')
        return stats
    finally:
        db.close();store.close();server.shutdown();server.server_close();local.server_close()

def main(root):
    base,after,roster,timeouts,p,pv,pc,apps,authorize,packets=packets_from(root)
    _,seal=read_persisted(root/'framed-seal-66');body=seal['native_block']['body']
    with TemporaryDirectory() as tmp:
        t=Path(tmp);(t/'baseline').mkdir();(t/'candidate').mkdir()
        baseline=trial(root,base,body,timeouts,t/'baseline',False)
        candidate=trial(root,base,body,timeouts,t/'candidate',True)
    for k in ('native_inbox','native_dispatches','round','explicit_interruptions','replacement_requests','replacement_body_bytes','body_bytes','target_bytes','requests','shared_hits','retained_pool_channel_raw_bytes'):
        need(baseline[k]==candidate[k],'MATCHED_'+k)
    need(candidate['extended_peak']<baseline['extended_peak'],'EXTENDED_ARRAY_GAIN')
    need(candidate['extended_retained']['bytes']<baseline['extended_retained']['bytes'],'FINAL_ARRAY_GAIN')
    print(json.dumps(dict(scope='matched shared-cache receiver, three constructed endpoint snapshots; actual native signer-free H65 Peer.receive and local HTTP; only exact pending/current raw array interning differs; no field, CPU, RSS, or signing claims',
        origin=base.chain_id,tip=base.tip,baseline=baseline,candidate=candidate,
        body_byte_savings=baseline['body_bytes']-candidate['body_bytes'],
        extended_peak_array_savings=baseline['extended_peak']-candidate['extended_peak'],
        extended_final_array_savings=baseline['extended_retained']['bytes']-candidate['extended_retained']['bytes']),indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
