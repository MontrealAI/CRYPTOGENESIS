"""Actual native ChannelPeer receive, pacemaker and journal, using key-free H65
checkpoint and H66 authentic timeout packets. No signing or new settlement.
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
from committee_peer_outcome_receiver import OutcomePeerReceiver,PeerObservedCrypto
from verify_committee_packet_shared_cache import packets_from
from qualification.distributed_peer import _Server
from qualification.round_transcript import _Rules

def token(p):return sha256(codec.canonical(p)).hexdigest()

def trial(root,base,body,timeouts,directory,candidate):
    backend=PeerObservedCrypto(binary='openssl')
    verified=base.fork();verified.crypto=backend
    store=RegistryStore(directory/'store',read_record(root/'bound.json'),crypto=backend,certified_base=verified)
    need(store.validator is None and store.keys is None,'OBSERVER_ONLY')
    path=directory/'round.sqlite3';db=sqlite3.connect(path,isolation_level=None)
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
    server.max_packet_count=server.max_channel_count=server.max_packet_bytes=0;server.captured_over100=False
    local_server=_Server(('127.0.0.1',0),Handler);local_server.channel_snapshot=publish([]);local_server.framed_seals={}
    local_server.max_packet_count=local_server.max_channel_count=local_server.max_packet_bytes=0;local_server.captured_over100=False
    Thread(target=server.serve_forever,daemon=True).start()
    original=timeouts[0];g=token(original);altered=deepcopy(original)
    signature=base64.b64decode(original['signatures']['ml-dsa-65'],validate=True)
    m=bytearray(signature);m[0]^=1;altered['signatures']['ml-dsa-65']=base64.b64encode(m).decode('ascii')
    bad=token(altered);faults=0;run0=subprocess.run
    def timeout(command,*args,**kwargs):
        nonlocal faults
        if '-verify' in command and '-sigfile' in command and faults<2:
            p=Path(command[command.index('-sigfile')+1])
            if p.read_bytes()==signature:
                faults+=1;raise subprocess.TimeoutExpired(command,1)
        return run0(command,*args,**kwargs)
    try:
        rules=_Rules.from_certified_parent(store.ledger,[body])
        peer=ChannelPeer(sorted(rules.state['validators'])[0],store,db,rules,[body],None,local_server,None)
        receiver=OutcomePeerReceiver(peer,enable_pending=candidate)
        packets=[original,altered,*timeouts[1:]]
        server.channel_snapshot=publish(packets)
        with patch('subprocess.run',timeout):
            need(not receiver.poll(server.server_port),'FIRST')
            need(len(peer.inbox)==32 and not peer.quorum('timeout',0),'INITIAL_FAIL_CLOSED')
            need(peer.number==0,'NO_PREMATURE_ROUND')
            need(receiver.poll(server.server_port),'EXACT_UNCHANGED')
            need(len(peer.inbox)==32 and not peer.quorum('timeout',0),'REPEATED_FAIL_CLOSED')
            # A completed transport failure (invalid index) never retries the
            # old complete snapshot. Restore the exact authoritative snapshot.
            before=len(receiver.records);server.channel_snapshot=(b'{}',{})
            need(not receiver.poll(server.server_port),'FAILED_TRANSPORT')
            need(len(receiver.records)==before,'STALE_PENDING_RETRIED_ON_BAD_INDEX')
            server.channel_snapshot=publish(packets)
            need(receiver.poll(server.server_port),'RESTORED_SNAPSHOT')
        if candidate:
            need(len(peer.inbox)==33 and len(peer.quorum('timeout',0))==33,'RECOVER_QUORUM')
            need(peer.inbox.get(peer.index(original))==original,'EXACT_NATIVE_INBOX')
            need(not receiver.pending.pending,'PENDING_CLEARED')
        else:need(len(peer.inbox)==32 and not peer.quorum('timeout',0),'BASELINE_SUPPRESSION')
        need(bad not in receiver.approved,'ALTERED_APPROVAL')
        need(sum(h==bad for h,_,_ in receiver.records)==1,'ALTERED_RETRY')
        # Real native pacemaker; no calling consensus/apply/send with keyless
        # observer. A valid native quorum alone advances and persists.
        peer._pace()
        need(peer.number==(1 if candidate else 0),'NATIVE_ROUND')
        need(db.execute('SELECT COUNT(*) FROM peer_outbox').fetchone()[0]==0 and db.execute('SELECT COUNT(*) FROM votes').fetchone()[0]==0,'NO_NEW_SIGNING')
        persisted=db.execute('SELECT proof FROM peer_timeouts WHERE number=0').fetchone()
        if candidate:
            need(persisted is not None,'NATIVE_JOURNAL_MISSING')
            proof=codec.loads(persisted[0])
            need(sorted(map(token,proof))==sorted(map(token,timeouts)),'ORIGINAL_QUORUM_CHANGED')
            # Restore same journal with same authenticated checkpoint and native
            # constructor, reverify complete original signatures without signing.
            db.close();db=sqlite3.connect(path,isolation_level=None)
            reopened=ChannelPeer(peer.identity,store,db,rules,[body],None,local_server,None)
            need(reopened.number==1 and sorted(map(token,reopened.timeout_quorums[0]))==sorted(map(token,timeouts)),'REOPEN')
        else:need(persisted is None,'BASELINE_WRONG_JOURNAL')
        need(store.ledger.height==base.height and store.ledger.tip==base.tip,'HISTORY_CHANGED')
        return dict(inbox=len(peer.inbox),round=peer.number,persisted_native_timeout=bool(persisted),new_votes=0,
            explicit_interruptions=faults,native_dispatches=len(receiver.records),approved=len(receiver.approved),
            requests=receiver.receiver.requests,body_bytes=receiver.receiver.body_bytes,request_target_bytes=receiver.receiver.request_target_bytes,
            unchanged_polls=receiver.receiver.unchanged_polls,altered_refused=True,invalid_snapshot_no_retry=True,
            no_new_block=True,history_tip=base.tip)
    finally:
        db.close();store.close();server.shutdown();server.server_close();local_server.server_close()

def main(root):
    base,after,roster,timeouts,p,pv,pc,apps,authorize,packets=packets_from(root)
    _,seal=read_persisted(root/'framed-seal-66');body=seal['native_block']['body']
    with TemporaryDirectory() as tmp:
        t=Path(tmp);(t/'baseline').mkdir();(t/'candidate').mkdir()
        baseline=trial(root,base,body,timeouts,t/'baseline',False)
        candidate=trial(root,base,body,timeouts,t/'candidate',True)
    for k in ('requests','body_bytes','request_target_bytes','unchanged_polls'):need(baseline[k]==candidate[k],'MATCHED_'+k)
    need(baseline['explicit_interruptions']==1 and candidate['explicit_interruptions']==2,'EXPLICIT_COUNTS')
    print(json.dumps(dict(scope='actual native signer-free Peer.receive and native pacemaker/journal, authenticated historic H65; injected exact CLI timeouts; no live multi-peer consensus, no signing, no field qualification',origin=base.chain_id,original_timeout_packets=len(timeouts),baseline=baseline,candidate=candidate),indent=2))
if __name__=='__main__':
    q=argparse.ArgumentParser();q.add_argument('root',type=Path);a=q.parse_args();main(a.root)
