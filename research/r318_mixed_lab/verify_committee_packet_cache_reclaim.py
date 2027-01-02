"""Matched signer-free real HTTP comparison of reference-based cache pruning.
Constructed schedules from actual authenticated H66 data. No native or
field performance/latency claims. Native checking is identical in each arm.
"""
import argparse,json
from pathlib import Path
from threading import Thread
from hashlib import sha256
from copy import deepcopy
from cryptogenesis import codec
from qualification.distributed_peer import _Server
from committee_framed_transport import need,hashof
from committee_packet_channels import Handler,publish
from committee_packet_shared_cache import SharedChannelReceiver,admit_native
from committee_packet_cache_reclaim import compact_authorized_pool,retained_bytes
from verify_committee_packet_shared_cache import packets_from

def trial(server, sweeps, authorize, reclaim):
    pool={};receivers={};raw_pool={};transcript=sha256();total=0;authrejected=0;rounds=[];aliases=0
    for sweep in sweeps:
        for name,expected in sweep:
            reader=receivers.setdefault(name,SharedChannelReceiver(pool))
            server.channel_snapshot=publish(expected)
            out=reader.pull(server.server_port)
            b=sorted(map(codec.canonical,out));need(b==sorted(map(codec.canonical,expected)),'EXACT_PACKET_READBACK')
            for x in b:transcript.update(x)
            _,rejected=admit_native(pool,out,authorize);authrejected+=rejected;total+=len(out)
            # Exact baseline adapter behavior from the actual shared-cache
            # native controller: deduplicate byte arrays across receivers.
            for channel in reader.channels.values():
                for h,raw in channel.raw.items():channel.raw[h]=raw_pool.setdefault(h,raw)
        live={h for reader in receivers.values() for channel in reader.channels.values() for h in channel.raw}
        raw_pool={h:b for h,b in raw_pool.items() if h in live}
        if reclaim:aliases+=compact_authorized_pool(pool,receivers.values(),raw_pool,reclaim_unreferenced=(reclaim != 'intern'))
        rounds.append(retained_bytes(pool,receivers.values(),raw_pool))
    need(not authrejected,'AUTHENTIC_REFUSAL')
    return dict(transcript=transcript.hexdigest(),packet_readbacks=total,states=rounds,interned_references=aliases,body_bytes=sum(r.body_bytes for r in receivers.values()),request_target_bytes=sum(r.request_target_bytes for r in receivers.values()),requests=sum(r.requests for r in receivers.values()),shared_hits=sum(r.shared_hits for r in receivers.values()))

def main(root):
    before,after,roster,t,p,pv,pc,apps,authorize,packets=packets_from(root)
    # These sequences intentionally exercise alternate lifetime behavior,
    # including disappearance and later return of an exact packet. They are
    # constructed transport snapshots, not an actual native state trajectory.
    late=[(n,t+list(pv.values())+list(pc.values())+[apps[n]]+([p] if n==p['validator'] else [])) for n in roster]
    late_again=list(reversed(late))
    current=[(n,[apps[n]]) for n in roster]
    minimal=[(n,[]) for n in roster]
    early=[(n,[next(x for x in t if x['validator']==n)]) for n in roster]
    tests={'stable_then_terminal': [late,late_again,current,minimal], 'relay_churn_return':[late,current,early,late_again,minimal], 'progress_then_terminal':[early,late,current,minimal]}
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        results={}
        for k,sweeps in tests.items():
            retain=trial(server,sweeps,authorize,False);reclaim=trial(server,sweeps,authorize,True)
            need((retain['transcript'],retain['packet_readbacks'])==(reclaim['transcript'],reclaim['packet_readbacks']),'MATCHED')
            need(reclaim['states'][-1]['approved_objects']==0 and reclaim['states'][-1]['unique_raw_bytes']==0,'TERMINAL_RETAINED_TRANSPORT_OBJECT')
            # Prior cache must not lose native-authorized reference. The
            # candidate may refetch an evicted object but no semantic change.
            need(retain['states'][-1]['approved_objects']==133,'BASELINE')
            results[k]=dict(retain=retain,reclaim=reclaim)
        # Native-invalid rehashed data is transport-readable but must not be
        # added to the native-approved pool; compaction must not promote it.
        genuine=packets[0];bad=deepcopy(genuine);bad['round']=1-bad['round']
        pool={};reader=SharedChannelReceiver(pool);server.channel_snapshot=publish([bad]);out=reader.pull(server.server_port)
        a,b=admit_native(pool,out,authorize);need((a,b)==(0,1) and not pool,'NATIVE_INVALID_ADMISSION')
        compact_authorized_pool(pool,[reader]);need(not pool,'COMPACTION_PROMOTED_INVALID')
        raw=codec.canonical(genuine);h=hashof(raw)
        server.channel_snapshot=publish([genuine]);out=reader.pull(server.server_port);need(out==[genuine],'ORIGINAL')
        a,b=admit_native(pool,out,authorize);need((a,b)==(1,0),'AUTH_VALID')
        compact_authorized_pool(pool,[reader]);need(any(c.raw[h] is pool[h] for c in reader.channels.values() if h in c.raw),'RAW_NOT_INTERNED')
        server.channel_snapshot=publish([]);need(reader.pull(server.server_port)==[],'EMPTY')
        compact_authorized_pool(pool,[reader]);need(not pool,'UNREFERENCED_NOT_REMOVED')
        server.channel_snapshot=publish([genuine]);before_counts=reader.body_bytes;out=reader.pull(server.server_port);need(out==[genuine] and reader.body_bytes-before_counts>len(raw),'EVICTED_NOT_REFETCHED')
        a,b=admit_native(pool,out,authorize);need((a,b)==(1,0),'REFETCH_NOT_AUTHORIZED')
        print(json.dumps(dict(scope='matched real loopback HTTP, constructed lifetime cadences of genuine H66 objects; control includes existing integrated raw-pool interning; no native or field memory, latency or throughput claim',origin=before.chain_id,tip=after.tip,authentic_packet_objects=len(packets),scenarios=results,native_invalid_not_promoted=True,identical_authorized_raw_interned=True,unreferenced_reclaimed=True,evicted_refetched_and_reauthorized=True),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
