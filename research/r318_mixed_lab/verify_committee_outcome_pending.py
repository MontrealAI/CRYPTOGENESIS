"""Wire detailed observation into the research packet dispatch, with real HTTP.
No real peer merger, signer, new vote, or production modification.
"""
import argparse,base64,json,subprocess
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
from threading import Thread
from unittest.mock import patch
from cryptogenesis import codec
from committee_verifier_outcome import ObservedCrypto,Outcome
from committee_framed_transport import need,read_persisted
from committee_packet_channels import Handler,publish
from committee_packet_shared_cache import SharedChannelReceiver,admit_native
from committee_packet_pending_dispatch import PendingDispatch
from verify_committee_packet_shared_cache import packets_from
from qualification.distributed_peer import _Server
from qualification.round_transcript import _Rules
from committee_packet_structural_rejection import context_token

def token(p):return sha256(codec.canonical(p)).hexdigest()

def run(server,before,authorize,genuine,altered,ctx,mode,memory,use_pending):
    backend=ObservedCrypto(**({'binary':'openssl'} if mode=='cli' else {'memory_library':memory}))
    prev=before.crypto;before.crypto=backend
    observations=[];records=[];faults=0
    # Actual native authorization still consumes exact bool. The local sidecar
    # records only an explicit backend interruption within this dispatch.
    def verify(*args):
        v=backend.verify_detailed(*args)
        observations.append(v.outcome)
        return v.authorized
    backend.verify=verify
    original_run=subprocess.run
    def timeout(command,*args,**kwargs):
        nonlocal faults
        if '-verify' in command and faults==0:
            faults+=1;raise subprocess.TimeoutExpired(command,1)
        return original_run(command,*args,**kwargs)
    sig0=backend.memory.signature if backend.memory is not None else None
    def memsig(*args,**kwargs):
        nonlocal faults
        if kwargs.get('signature') is not None and faults==0:
            faults+=1;raise OSError('injected wrapper I/O interruption')
        return sig0(*args,**kwargs)
    pool={};receiver=SharedChannelReceiver(pool);pending=PendingDispatch()
    server.channel_snapshot=publish([genuine,altered])
    def dispatch(p):
        observations.clear()
        a,b=admit_native(pool,[p],authorize)
        explicit=Outcome.INTERRUPTED in observations
        records.append(dict(packet=token(p),accepted=bool(a),refused=bool(b),
             observations=[x.value for x in observations]))
        if use_pending:
            if a or not explicit:pending.resolved(ctx,p)
            else:need(pending.retain_retryable(ctx,p,explicit_backend_interruption=True),'PENDING')
    try:
        with (patch('subprocess.run',timeout) if mode=='cli' else patch.object(backend.memory,'signature',memsig)):
            for i in range(3):
                out=receiver.pull(server.server_port,skip_unchanged=True)
                if i==0:
                    need(out==[genuine,altered],'EXACT_INITIAL')
                    if use_pending:pending.bind(ctx,receiver.last_complete,out)
                    for packet in out:dispatch(packet)
                    need(not pool,'INJECTED_FAIL_CLOSED')
                else:
                    need(out==[],'UNCHANGED_REFETCH')
                    if use_pending:
                        for packet in pending.retry(ctx,receiver.last_complete):dispatch(packet)
    finally:before.crypto=prev
    need(faults==1,'INJECTION_COUNT')
    return dict(approved=sorted(pool),body_bytes=receiver.body_bytes,
         request_target_bytes=receiver.request_target_bytes,requests=receiver.requests,
         unchanged_polls=receiver.unchanged_polls,records=records,pending=len(pending.pending))

def main(root,memory):
    before,after,roster,t,p,pv,pc,apps,authorize,packets=packets_from(root)
    _,seal=read_persisted(root/'framed-seal-66');ctx=context_token(_Rules.from_certified_parent(before,[seal['native_block']['body']]))
    genuine=t[0];altered=deepcopy(genuine)
    b=bytearray(base64.b64decode(altered['signatures']['ml-dsa-65']));b[0]^=1
    altered['signatures']['ml-dsa-65']=base64.b64encode(b).decode('ascii')
    g,bad=token(genuine),token(altered);server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
    Thread(target=server.serve_forever,daemon=True).start()
    results={}
    try:
        for mode in ('cli','memory'):
            base=run(server,before,authorize,genuine,altered,ctx,mode,memory,False)
            candidate=run(server,before,authorize,genuine,altered,ctx,mode,memory,True)
            need(not base['approved'] and len(base['records'])==2,'BASELINE')
            need(candidate['approved']==[g] and len(candidate['records'])==3 and not candidate['pending'],'RECOVERY')
            need(sum(x['packet']==bad for x in candidate['records'])==1,'OPAQUE_NOT_RETRIED')
            for key in ('body_bytes','request_target_bytes','requests','unchanged_polls'):
                need(base[key]==candidate[key],'MATCHED_'+key)
            results[mode]=dict(baseline=base,outcome_bound_pending=candidate)
        print(json.dumps(dict(scope='Signer-free real HTTP research dispatch using actual native boolean authorization with explicit locally observed backend interruptions; deliberately injected failures; no deployed peer integration',origin=before.chain_id,tip=after.tip,genuine=g,altered=bad,results=results),indent=2))
    finally:server.shutdown();server.server_close()

if __name__=='__main__':
    q=argparse.ArgumentParser();q.add_argument('root',type=Path);q.add_argument('--memory',required=True);a=q.parse_args();main(a.root,a.memory)
