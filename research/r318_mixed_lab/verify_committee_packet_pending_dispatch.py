"""Real HTTP unchanged-manifest transient fault and explicit pending dispatch.

Uses genuine signed H66 packet bytes, actual native CLI OpenSSL verification.
A deliberate injected CryptoError is explicitly observed at the runner;
generic crypto false is not promoted to retryable. Illustrative signer-free
adapter test only, not actual multi-peer consensus or general tri-state API.
"""
import argparse,base64,json
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
from threading import Thread
from cryptogenesis import codec
from cryptogenesis.crypto import CryptoError
from qualification.distributed_peer import _Server
from committee_framed_transport import need
from committee_packet_channels import Handler,publish
from committee_packet_shared_cache import SharedChannelReceiver,admit_native
from committee_packet_pending_dispatch import PendingDispatch
from verify_committee_packet_shared_cache import packets_from
from committee_record_frames import read_record
from registry_group_native_lab import RegistryBound
from qualification.round_transcript import _Rules
from committee_framed_transport import read_persisted
from committee_packet_structural_rejection import context_token

def token(p):return sha256(codec.canonical(p)).hexdigest()

def trial(server,before,authorize,genuine,altered,context,candidate):
    backend=before.crypto;original=backend._run;faults=0
    need(backend.memory is None,'CLI_BACKEND')
    def failure_once(args,**kwargs):
        nonlocal faults
        if '-verify' in args and faults==0:
            faults+=1;raise CryptoError('OpenSSL operation unavailable or timed out')
        return original(args,**kwargs)
    approved={};receiver=SharedChannelReceiver(approved);pending=PendingDispatch()
    manifest,parts=publish([genuine,altered]);server.channel_snapshot=(manifest,parts)
    observed=[];native_calls=0
    def dispatch(packet):
        nonlocal native_calls
        native_calls+=1;fault_before=faults
        a,b=admit_native(approved,[packet],authorize)
        explicit=faults>fault_before
        if candidate:
            if b and explicit:
                need(pending.retain_retryable(context,packet,explicit_backend_interruption=True),'RETRY_SIGNAL_LOST')
            elif b:
                # Generic crypto refusal does not get a persistent positive or
                # negative verdict; it is not claimed retryable from bool alone.
                need(not pending.retain_retryable(context,packet,explicit_backend_interruption=False),'FALSE_RETRY')
            else:pending.resolved(context,packet)
        observed.append(dict(digest=token(packet),approved=bool(a),rejected=bool(b),explicit_backend_interruption=explicit))
    try:
        backend._run=failure_once
        for i in range(3):
            out=receiver.pull(server.server_port,skip_unchanged=True)
            if i==0:
                need(out==[genuine,altered],'EXACT_FIRST_READ')
                if candidate:pending.bind(context,receiver.last_complete,out)
                for p in out:dispatch(p)
                need(not approved,'INJECTED_REJECTION_NOT_OBSERVED')
            else:
                need(out==[],'UNCHANGED_MANIFEST_WAS_REFETCHED')
                if candidate:
                    for p in pending.retry(context,receiver.last_complete):dispatch(p)
    finally:backend._run=original
    need(faults==1,'EXACT_INJECTION')
    return dict(approved=list(sorted(approved)),native_calls=native_calls,observed=observed,body_bytes=receiver.body_bytes,request_target_bytes=receiver.request_target_bytes,requests=receiver.requests,unchanged_polls=receiver.unchanged_polls,pending_count=len(pending.pending))

def main(root):
    before,after,roster,t,p,pv,pc,apps,authorize,packets=packets_from(root)
    _,seal=read_persisted(root/'framed-seal-66');rules=_Rules.from_certified_parent(before,[seal['native_block']['body']]);ctx=context_token(rules)
    genuine=t[0];raw=codec.canonical(genuine);g=token(genuine)
    altered=deepcopy(genuine);b=bytearray(base64.b64decode(altered['signatures']['ml-dsa-65'],validate=True));b[0]^=1
    altered['signatures']['ml-dsa-65']=base64.b64encode(b).decode('ascii');bad=token(altered)
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        baseline=trial(server,before,authorize,genuine,altered,ctx,False)
        candidate=trial(server,before,authorize,genuine,altered,ctx,True)
        need(baseline['approved']==[] and baseline['native_calls']==2,'BASELINE_DID_NOT_REPRODUCE_SUPPRESSION')
        need(candidate['approved']==[g] and candidate['native_calls']==3 and candidate['pending_count']==0,'GENUINE_NOT_RECOVERED')
        need(sum(x['digest']==bad for x in candidate['observed'])==1,'ALTERED_RETRIED_WITHOUT_SIGNAL')
        for k in ('body_bytes','request_target_bytes','requests','unchanged_polls'):need(baseline[k]==candidate[k],'MATCHED_'+k)
        need(codec.canonical(genuine)==raw,'ORIGINAL_CHANGED')
        # Explicit context/snapshot lifecycle and exact packet membership.
        tracker=PendingDispatch();m0=publish([genuine,altered])[0];tracker.bind(ctx,m0,[genuine,altered])
        need(tracker.retain_retryable(ctx,genuine,explicit_backend_interruption=True),'MEMO')
        need(not tracker.retain_retryable(ctx,t[1],explicit_backend_interruption=True),'UNKNOWN_PACKET')
        need(not tracker.retry(ctx,publish([altered])[0]),'WRONG_SNAPSHOT_RETRY')
        tracker.bind(ctx,publish([altered])[0],[altered]);need(not tracker.pending,'ABSENT_PACKET_RETAINED')
        tracker.bind(ctx,m0,[genuine,altered]);tracker.retain_retryable(ctx,genuine,explicit_backend_interruption=True)
        prior=RegistryBound(read_record(root/'bound.json'))
        for h in range(1,65):prior.commit(read_record(root/str(h))['block'])
        earlier=_Rules.from_certified_parent(prior,[read_record(root/'65')['block']['body']]);ctx2=context_token(earlier)
        need(ctx2!=ctx and not tracker.retry(ctx2,m0),'CROSS_CONTEXT_RETRY')
        tracker.bind(ctx2,m0,[]);need(not tracker.pending,'CONTEXT_NOT_CLEARED')
        print(json.dumps(dict(scope='signer-free exact existing SharedChannelReceiver real HTTP unchanged-manifest behavior under injected observable native OpenSSL CLI transient fault, no actual consensus/field integration',origin=before.chain_id,tip=after.tip,genuine_packet_sha256=g,altered_packet_sha256=bad,baseline=baseline,explicit_pending_candidate=candidate,exact_snapshot_absence_clears_pending=True,exact_context_change_clears_pending=True,unknown_packet_not_queued=True),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
