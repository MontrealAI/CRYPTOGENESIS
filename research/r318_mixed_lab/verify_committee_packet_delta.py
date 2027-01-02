"""Matched signer-free HTTP replay of genuine signed H49 packets.
Snapshot sequences are deliberately constructed from verified phase material,
not measurements of original peer traffic or real network performance.
"""
import argparse,json,time
from pathlib import Path
from copy import deepcopy
from threading import Thread
from hashlib import sha256
from cryptogenesis import codec
from qualification.distributed_peer import _Server,check_packet
from qualification.round_transcript import _Rules
from qualification.chained_peer import verify_seal
from committee_framed_transport import Handler as BaselineHandler,packet_snapshot,decode_snapshot,fetch,read_persisted,need,hashof
from committee_packet_delta import Handler,Receiver,snapshot,parse,get_group,groups,group_bytes,path_for
from registry_group_native_lab import RegistryBound
from verify_registry_group_native import read

def packets_from(root):
    ledger=RegistryBound(read(root/'bound.json'))
    for h in range(1,49):ledger.commit(read(root/str(h))['block'])
    _,seal=read_persisted(root/'framed-seal-49');final=verify_seal(ledger,seal)
    prop=seal['proposal'];body=seal['native_block']['body'];rules=_Rules.from_certified_parent(ledger,[body]);known={rules.proposals[0]:body}
    packets=list(seal['timeouts'][0])+[prop]
    for phase in ('prevotes','precommits'):
        proof=seal[phase]
        packets.extend(dict(kind=proof['phase'],validator=n,round=proof['round'],proposal=proof['proposal'],signatures=b) for n,b in sorted(proof['signatures'].items()))
    packets.extend(dict(kind='application',validator=n,proposal=prop['proposal'],signatures=b) for n,b in sorted(seal['native_block']['certificate'].items()))
    need(len(packets)==89 and len({hashof(codec.canonical(p)) for p in packets})==89,'ORIGINAL_PACKET_COUNT')
    for p in packets:check_packet(rules,p,known)
    return ledger,final,packets,rules,known

class Baseline:
    def __init__(self):self.requests=self.body_bytes=self.path_bytes=0
    def pull(self,port):
        def get(path,n=None):
            self.requests+=1;self.path_bytes+=len(path.encode('ascii'))
            b=fetch(port,path,n);need(type(b) is bytes,'BASELINE_HTTP')
            self.body_bytes+=len(b);return b
        return decode_snapshot(get('/packet-manifest'),lambda h,n:get('/packet/'+h,n))

def measure(old,new,packets,sequence):
    a=Baseline();b=Receiver();transcript=sha256();n=0
    for ids in sequence:
        p=[packets[i] for i in ids]
        old.packet_snapshot=packet_snapshot(p);new.delta_snapshot=snapshot(p)
        x=a.pull(old.server_port);y=b.pull(new.server_port)
        need(x==y==p,'MATCHED_EXACT_SNAPSHOT')
        for packet in y:
            transcript.update(codec.canonical(packet))
        n+=len(y)
    return dict(polls=len(sequence),packet_readbacks=n,packet_sequence_sha256=transcript.hexdigest(),baseline_body_bytes=a.body_bytes,delta_body_bytes=b.body_bytes,body_bytes_saved=a.body_bytes-b.body_bytes,baseline_requests=a.requests,delta_requests=b.requests,baseline_request_target_bytes=a.path_bytes,delta_request_target_bytes=b.request_path_bytes,body_plus_request_target_reduction_numerator=a.body_bytes+a.path_bytes-b.body_bytes-b.request_path_bytes,body_plus_request_target_reduction_denominator=a.body_bytes+a.path_bytes)

def refusal_tests(packets,rules,known):
    raw,parts=snapshot(packets);cache=Receiver();calls=[]
    def good(path,n):calls.append(path);b=get_group(parts,path);need(len(b)==n,'GROUP_SIZE');return b
    result=cache.read(raw,good);need(result==packets,'BASE_READ')
    need(cache.read(raw,lambda *_:(_ for _ in ()).throw(ValueError('CACHE_MISS')))==packets,'NO_REPEAT_FETCH')
    old=dict(cache.raw);rejected=0
    def rejects(man,reader):
        nonlocal rejected
        c=Receiver()
        try:c.read(man,reader)
        except (ValueError,KeyError,TypeError):rejected+=1
        else:raise ValueError('FORGED_TRANSPORT_ACCEPTED')
        need(not c.raw,'PARTIAL_CACHE')
    d=codec.loads(raw)
    # Wrong count, duplicate, wrong digest and over-bound byte count.
    for q in [dict(d,count=88),dict(d,packets=d['packets'][:-1]+[d['packets'][0]]),dict(d,packets=[dict(d['packets'][0],sha256='z'*64)]+d['packets'][1:]),dict(d,packets=[dict(d['packets'][0],bytes=codec.MAX_BYTES)]+d['packets'][1:])]:
        rejects(codec.canonical(q),lambda p,n:get_group(parts,p))
    rejects(raw,lambda p,n:get_group(parts,p)[:-1])
    rejects(raw,lambda p,n:b'!'+get_group(parts,p)[1:])
    rejects(raw,lambda p,n:None)
    # Same-length modified packet within correctly formed aggregate, but old manifest.
    def altered(path,n):
        b=get_group(parts,path);v=codec.loads(b);v[0]['round']=1-v[0]['round'];return codec.canonical(v)
    rejects(raw,altered)
    # Same encoded packets in wrong order: differing positions must be refused.
    rejects(raw,lambda p,n:codec.canonical(list(reversed(codec.loads(get_group(parts,p))))))
    need(cache.raw==old,'INDEPENDENT_CACHE')
    # Valid rehash of altered signed packet is only transport-valid; native check must fail.
    forged=deepcopy(packets[0]);forged['round']=1-forged['round']
    fm,fp=snapshot([forged]);native_forgery=Receiver().read(fm,lambda p,n:get_group(fp,p))[0]
    try:check_packet(rules,native_forgery,known)
    except ValueError:native_refusals=1
    else:raise ValueError('NATIVE_FORGERY_ACCEPTED')
    # A valid stale manifest is not an authentication failure; exact replay of
    # prior signed packets is possible, but the unchanged Peer inbox index
    # makes duplicates inert. Do not advertise anti-replay from transport.
    prior,parts2=snapshot(packets[:23]);need(cache.read(prior,lambda p,n:get_group(parts2,p))==packets[:23],'STALE_VALID_READ')
    need(len(cache.raw)==23,'CACHE_EVICTION')
    need(cache.read(raw,good)==packets and len(cache.raw)==89,'RECOVER_FULL_SNAPSHOT')
    # Failures in a changed snapshot must not poison the last complete cache.
    prev=dict(cache.raw);q,ps=snapshot(packets[1:]+[forged])
    try:cache.read(q,lambda p,n:None)
    except ValueError:rejected+=1
    else:raise ValueError('MISSING_CHANGED_PACKET_ACCEPTED')
    need(cache.raw==prev,'PRIOR_CACHE_POISONED')
    # Reused cache is validated by digest even when local bytes change.
    h=next(iter(cache.raw));cache.raw[h]=b'!'+cache.raw[h][1:]
    need(cache.read(raw,good)==packets and cache.raw==prev,'CORRUPTED_CACHE_NOT_REPAIRED')
    return dict(transport_refusals=rejected,native_refusals_after_valid_rehash=native_refusals,valid_stale_read=True,changed_snapshot_failure_preserves_prior=True,cache_eviction_and_recovery=True,corrupted_local_cache_repaired_by_exact_refetch=True)

def main(root):
    before,after,p,rules,known=packets_from(root)
    old=_Server(('127.0.0.1',0),BaselineHandler);old.packet_snapshot=packet_snapshot([]);old.framed_seals={}
    new=_Server(('127.0.0.1',0),Handler);new.delta_snapshot=snapshot([])
    Thread(target=old.serve_forever,daemon=True).start();Thread(target=new.serve_forever,daemon=True).start()
    try:
        # Every scenario uses the same actual signed packet material; only
        # snapshot arrival/repetition is constructed for this measurement.
        quiet=[list(range(89))]*30
        progressive=[list(range(k)) for k in (1,8,16,22,23,31,45,54,67,75,89) for _ in range(3)]
        churn=[list(range(0,67)),list(range(22,89)),list(range(0,89)),list(range(0,23)),list(range(0,89))]*4
        results={k:measure(old,new,p,v) for k,v in [('quiet',quiet),('progressive',progressive),('churn',churn)]}
        print(json.dumps(dict(scope='matched real loopback HTTP retrieval, constructed snapshot cadence with 89 authenticated packet objects from genuine H49; no live traffic measurement or deployment',origin=before.chain_id,tip=after.tip,authenticated_original_packets=len(p),signature_components=2*len(p),scenarios=results,refusals=refusal_tests(p,rules,known),native_codec_bytes=codec.MAX_BYTES,existing_logical_packet_bound=100),indent=2))
    finally:
        old.shutdown();new.shutdown();old.server_close();new.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
