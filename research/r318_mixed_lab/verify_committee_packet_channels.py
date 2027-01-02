"""Detached channel-format tests: genuine signed H49 and synthetic >100 envelope."""
import argparse,json
from pathlib import Path
from threading import Thread
from copy import deepcopy
from cryptogenesis import codec
from qualification.distributed_peer import _Server,check_packet
from committee_packet_channels import Handler,ChannelReceiver,publish,read_index,channel
from committee_packet_delta import get_group
from committee_framed_transport import packet_snapshot,need
from verify_committee_packet_delta import packets_from

def main(root):
    _,_,auth,rules,known=packets_from(root)
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish(auth);server.framed_seals={}
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        r=ChannelReceiver();out=r.pull(server.server_port)
        need(sorted(map(codec.canonical,out))==sorted(map(codec.canonical,auth)),'AUTHENTIC_CHANNEL_ROUNDTRIP')
        for p in out:check_packet(rules,p,known)
        before=r.body_bytes;need(r.pull(server.server_port,skip_unchanged=True)==[] and r.unchanged_polls==1,'UNCHANGED')
        repeated_manifest_bytes=r.body_bytes-before
        # Deliberately synthetic records demonstrate the composite envelope,
        # not actual additional signed validators or native votes.
        synthetic=[dict(kind=k,round=1,validator=f'synthetic-{i}',shape='x'*28000) for k in ('prevote','precommit','timeout') for i in range(49)]
        try:packet_snapshot(synthetic)
        except ValueError:pass
        else:raise ValueError('UNEXPECTED_LEGACY_SNAPSHOT_ADMISSION')
        server.channel_snapshot=publish(synthetic);s=ChannelReceiver();out=s.pull(server.server_port)
        need(sorted(map(codec.canonical,out))==sorted(map(codec.canonical,synthetic)),'SYNTHETIC_CHANNEL_ROUNDTRIP')
        index,parts=server.channel_snapshot
        need(max(len(x) for x in parts.values())==49 and len(parts)==3,'SYNTHETIC_GROUP_COUNTS')
        bad=0
        def reader(path,n):
            name,_,p=path.removeprefix('/channels/').partition('/')
            return get_group(parts.get(name,{}),'/'+p)
        d=codec.loads(index)
        for q in (dict(d,channels=list(reversed(d['channels']))),dict(d,channels=d['channels']+[d['channels'][0]]),dict(d,channels=[dict(d['channels'][0],channel='forged-1')]+d['channels'][1:])):
            try:ChannelReceiver().read(codec.canonical(q),reader)
            except ValueError:bad+=1
            else:raise ValueError('INVALID_CHANNEL_ACCEPTED')
        x=deepcopy(d);x['channels'][0]['manifest']=x['channels'][1]['manifest']
        try:ChannelReceiver().read(codec.canonical(x),lambda path,n:get_group(parts[x['channels'][1]['channel']],'/'+path.split('/',3)[3]))
        except ValueError:bad+=1
        else:raise ValueError('WRONG_PHASE_ACCEPTED')
        print(json.dumps(dict(scope='real HTTP exact genuine H49 packet reconstruction; synthetic larger envelope only',authentic_packets=len(auth),authentic_channels=len(publish(auth)[1]),unchanged_manifest_only_bytes=repeated_manifest_bytes,synthetic_packets=len(synthetic),synthetic_channels=len(parts),legacy_snapshot_refused=True,max_synthetic_channel_packets=49,malformed_channel_refusals=bad),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
