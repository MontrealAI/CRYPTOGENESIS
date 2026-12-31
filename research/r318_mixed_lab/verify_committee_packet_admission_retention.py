"""Matched real-loopback HTTP on genuine H66 objects plus rehashed alterations.

No signing or secret keys; no field performance, actual controlled adversary,
native node RSS, or production claims. Existing full snapshot integrity and
the same native authorization callback are mandatory in both arms.
"""
import argparse,json,base64
from copy import deepcopy
from pathlib import Path
from threading import Thread
from hashlib import sha256
from cryptogenesis import codec
from qualification.distributed_peer import _Server
from committee_framed_transport import need,hashof
from committee_packet_channels import Handler,publish
from committee_packet_shared_cache import SharedChannelReceiver,admit_native
from committee_packet_cache_reclaim import compact_authorized_pool,retained_bytes
from committee_packet_admission_retention import retain_exact_admitted,nonadmitted_retained_bytes
from verify_committee_packet_shared_cache import packets_from

def altered(packet,slot):
    p=deepcopy(packet)
    signature=bytearray(base64.b64decode(p['signatures']['ml-dsa-65'],validate=True));index=slot%len(signature)
    signature[index]^=1;p['signatures']['ml-dsa-65']=base64.b64encode(signature).decode('ascii')
    return p

def run(server,sweeps,authorize,candidate):
    pool={};raw_pool={};receivers={};digest=sha256();states=[]
    accepted=rejected=readbacks=removed=removed_bytes=0
    for sweep in sweeps:
        for name,expected in sweep:
            receiver=receivers.setdefault(name,SharedChannelReceiver(pool))
            manifest,parts=publish(expected);unchanged=manifest==receiver.last_complete
            server.channel_snapshot=(manifest,parts)
            out=receiver.pull(server.server_port,skip_unchanged=True)
            observed=sorted(codec.canonical(p) for p in out)
            need(observed==([] if unchanged else sorted(codec.canonical(p) for p in expected)),'EXACT_READBACK')
            for b in observed:digest.update(len(b).to_bytes(8,'big')+b)
            a,b=admit_native(pool,out,authorize);accepted+=a;rejected+=b;readbacks+=len(out)
            for c in receiver.channels.values():
                for h,raw in c.raw.items(): c.raw[h]=raw_pool.setdefault(h,raw)
        live={h for receiver in receivers.values() for c in receiver.channels.values() for h in c.raw}
        raw_pool={h:b for h,b in raw_pool.items() if h in live}
        if candidate:
            s=retain_exact_admitted(pool,receivers.values(),raw_pool);removed+=s['removed_references'];removed_bytes+=s['removed_reference_bytes']
        else:
            compact_authorized_pool(pool,receivers.values(),raw_pool,reclaim_unreferenced=False)
        state=retained_bytes(pool,receivers.values(),raw_pool)
        state['nonadmitted_distinct_raw_bytes']=nonadmitted_retained_bytes(pool,receivers.values(),raw_pool)
        states.append(state)
    return dict(transcript_sha256=digest.hexdigest(),readbacks=readbacks,accepted=accepted,rejected=rejected,approved_sha256=sha256(b''.join(bytes.fromhex(h) for h in sorted(pool))).hexdigest(),states=states,removed_references=removed,removed_reference_bytes=removed_bytes,body_bytes=sum(r.body_bytes for r in receivers.values()),request_target_bytes=sum(r.request_target_bytes for r in receivers.values()),requests=sum(r.requests for r in receivers.values()),unchanged_polls=sum(r.unchanged_polls for r in receivers.values()))

def main(root):
    before,after,roster,t,p,pv,pc,apps,authorize,packets=packets_from(root)
    # Each phase has 33 valid packets and 33 distinct single-bit-altered
    # packets, all within existing per-channel bounds, rehashed normally.
    bad=[altered(x,0) for x in t+list(pv.values())+list(pc.values())]
    fresh=[altered(x,2) for x in t+list(pv.values())+list(pc.values())]
    need(len(bad)==99 and len(fresh)==99,'CORPUS')
    for x in bad+fresh:
        try:authorize(x)
        except (ValueError,TypeError,KeyError):pass
        else:raise ValueError('ALTERED_NATIVE_ACCEPTED')
    names=roster[:6]
    # Six constructed endpoint identities sharing the same concrete objects;
    # not six actual adversaries. Changed order forces a new manifest without
    # changing the object set; changed contents force exact new refetch.
    pure=[(n,packets) for n in names]
    mixed=[(n,packets+bad) for n in names]
    rotated=[(n,list(reversed(packets+bad))) for n in names]
    changed=[(n,packets+fresh) for n in names]
    tests={'genuine_only':[pure,pure,pure], 'stable_invalid':[mixed,mixed,mixed], 'invalid_reappearance_churn':[mixed,rotated,changed,mixed,pure]}
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        results={}
        for name,sweeps in tests.items():
            b=run(server,sweeps,authorize,False);d=run(server,sweeps,authorize,True)
            for k in ('transcript_sha256','readbacks','accepted','rejected','approved_sha256','unchanged_polls'):need(b[k]==d[k],'MATCHED_'+k)
            need(b['accepted']==d['accepted']==133 and all(x['approved_objects']==133 for x in d['states']),'EXACT_AUTHORIZED_POOL')
            need(all(x['nonadmitted_distinct_raw_bytes']==0 for x in d['states']),'INVALID_RETENTION')
            if name=='genuine_only':need((b['body_bytes'],b['request_target_bytes'],b['requests'])==(d['body_bytes'],d['request_target_bytes'],d['requests']),'GENUINE_REGRESSION')
            if name=='stable_invalid':need((b['body_bytes'],b['request_target_bytes'],b['requests'])==(d['body_bytes'],d['request_target_bytes'],d['requests']),'STABLE_REGRESSION')
            results[name]=dict(retain_all_transport=b,retain_exact_admitted=d)
        print(json.dumps(dict(scope='real loopback HTTP constructed six-endpoint cadences; actual signer-free H66 signed corpus, altered signatures and exact native verification, no actual adversary/field, RSS or throughput claim',origin=before.chain_id,tip=after.tip,source_genuine_packets=len(packets),altered_packets_checked=198,scenarios=results),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
