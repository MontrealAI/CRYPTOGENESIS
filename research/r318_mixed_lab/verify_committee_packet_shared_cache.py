"""Signer-free matched real HTTP transport experiments using actual H66 signatures.

Peer snapshot sequences and per-peer caches are constructed; no observed
field latency, throughput or network deployment is claimed.
"""
import argparse,json
from pathlib import Path
from threading import Thread
from hashlib import sha256
from copy import deepcopy
from cryptogenesis import codec
from qualification.distributed_peer import _Server,check_packet
from qualification.round_transcript import _Rules
from qualification.chained_peer import verify_seal
from committee_record_frames import read_record
from committee_framed_transport import read_persisted,need,hashof
from committee_packet_channels import Handler,ChannelReceiver,publish
from committee_packet_shared_cache import SharedChannelReceiver,admit_native
from registry_group_native_lab import RegistryBound

def packets_from(root):
    ledger=RegistryBound(read_record(root/'bound.json'))
    for h in range(1,66):ledger.commit(read_record(root/str(h))['block'])
    _,seal=read_persisted(root/'framed-seal-66');final=verify_seal(ledger,seal)
    prop=seal['proposal'];body=seal['native_block']['body'];rules=_Rules.from_certified_parent(ledger,[body]);known={rules.proposals[0]:body}
    timeouts=list(seal['timeouts'][0]);by_phase={}
    for k in ('prevotes','precommits'):
        proof=seal[k]
        by_phase[k]={n:dict(kind=proof['phase'],validator=n,round=proof['round'],proposal=proof['proposal'],signatures=b) for n,b in proof['signatures'].items()}
    application={n:dict(kind='application',validator=n,proposal=prop['proposal'],signatures=b) for n,b in seal['native_block']['certificate'].items()}
    roster=sorted(application);need(len(roster)==33 and len(timeouts)==33,'ROSTER')
    packets=timeouts+[prop]+list(by_phase['prevotes'].values())+list(by_phase['precommits'].values())+list(application.values())
    need(len(packets)==133 and len({hashof(codec.canonical(p)) for p in packets})==133,'PACKET_COUNT')
    def authorize(p):check_packet(rules,p,known)
    for p in packets:authorize(p)
    return ledger,final,roster,timeouts,prop,by_phase['prevotes'],by_phase['precommits'],application,authorize,packets

def experiment(server,sequence,authorize,shared):
    pool={};receivers={};digest=sha256();n=0;accepted=0;rejected=0
    for name,packets in sequence:
        if name not in receivers:receivers[name]=SharedChannelReceiver(pool) if shared else ChannelReceiver()
        r=receivers[name];server.channel_snapshot=publish(packets);out=r.pull(server.server_port)
        expected=sorted(map(codec.canonical,packets));actual=sorted(map(codec.canonical,out));need(actual==expected,'EXACT_PACKET_SEQUENCE')
        for b in actual:digest.update(b)
        a,b=admit_native(pool,out,authorize);accepted+=a;rejected+=b;n+=len(out)
    need(not rejected,'AUTHENTIC_PACKET_REFUSAL')
    return dict(polls=len(sequence),packet_readbacks=n,transcript_sha256=digest.hexdigest(),unique_native_packets=accepted,pool_bytes=sum(map(len,pool.values())),
      packet_response_body_bytes=sum(r.body_bytes for r in receivers.values()),packet_request_target_bytes=sum(r.request_target_bytes for r in receivers.values()),requests=sum(r.requests for r in receivers.values()),shared_hits=sum(getattr(r,'shared_hits',0) for r in receivers.values()))

def main(root):
    before,after,roster,timeouts,proposal,prevotes,precommits,apps,authorize,all_packets=packets_from(root)
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={}
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        late=[(name,timeouts+list(prevotes.values())+list(precommits.values())+[apps[name]]+([proposal] if name==proposal['validator'] else [])) for name in roster]
        progressive=[]
        for phase in range(4):
            for name in roster:
                if phase==0:q=[next(x for x in timeouts if x['validator']==name)]
                elif phase==1:q=timeouts+[prevotes[name]]+([proposal] if name==proposal['validator'] else [])
                elif phase==2:q=timeouts+list(prevotes.values())+[precommits[name]]+([proposal] if name==proposal['validator'] else [])
                else:q=next(p for n,p in late if n==name)
                progressive.append((name,q))
        scenarios={'late_snapshots_twice':late+late,'progressive_formation':progressive,'reordered_endpoint_polling':late+list(reversed(late))}
        results={}
        for name,seq in scenarios.items():
            b=experiment(server,seq,authorize,False);d=experiment(server,seq,authorize,True)
            need(b['transcript_sha256']==d['transcript_sha256'] and b['packet_readbacks']==d['packet_readbacks'] and b['unique_native_packets']==d['unique_native_packets'],'MATCHED')
            bb=b['packet_response_body_bytes']+b['packet_request_target_bytes'];db=d['packet_response_body_bytes']+d['packet_request_target_bytes']
            results[name]=dict(prior_per_endpoint=b,shared_authorized_cache=d,body_plus_request_target_bytes_saved=bb-db,body_plus_request_target_baseline=bb)
        # Exact corrupted common content must not be reused. Native-invalid
        # rehashed content cannot be admitted into the shared pool.
        genuine=all_packets[0];raw=codec.canonical(genuine);h=hashof(raw);pool={h:b'!'+raw[1:]}
        server.channel_snapshot=publish([genuine]);r=SharedChannelReceiver(pool);out=r.pull(server.server_port)
        need(out==[genuine] and r.shared_hits==0,'CORRUPTED_SHARED_CACHE_USED')
        a,b=admit_native(pool,out,authorize);need(a==1 and not b and pool[h]==raw,'CORRUPTED_SHARED_CACHE_NOT_REPAIRED')
        altered=deepcopy(genuine);altered['round']=1-altered['round']
        server.channel_snapshot=publish([altered]);q=SharedChannelReceiver(pool).pull(server.server_port)
        need(q==[altered],'TRANSPORT_REHASHED')
        a,b=admit_native(pool,q,authorize);need(a==0 and b==1 and hashof(codec.canonical(altered)) not in pool,'NATIVE_INVALID_SHARED')
        print(json.dumps(dict(scope='signer-free matched real HTTP, constructed 33 endpoint snapshot cadences using 133 genuine H66 signed objects; no measured field traffic or deployment',origin=before.chain_id,tip=after.tip,authenticated_original_packets=len(all_packets),signature_components=2*len(all_packets),scenarios=results,corrupted_shared_cache_refetched=True,correctly_rehashed_native_invalid_packet_refused_from_pool=True),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
