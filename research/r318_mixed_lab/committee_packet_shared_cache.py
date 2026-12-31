"""Per-height receiver-side authenticated-content reuse across peer endpoints.

The shared pool is maintained by the caller only for native-authorized
packets in the same ledger/round context. Transport hashes never authorize a
vote. The ordinary ChannelReceiver and native Peer.receive remain mandatory.
Research-only; no protocol, quota or signature-rule changes.
"""
from cryptogenesis import codec
from committee_framed_transport import hashof,need
from committee_packet_delta import Receiver,parse
from committee_packet_channels import ChannelReceiver,read_index,channel,publish

class SharedChannelReceiver(ChannelReceiver):
    def __init__(self,approved_pool):
        super().__init__();self.approved_pool=approved_pool;self.shared_hits=0
    def read(self,raw,fetcher):
        rows=read_index(raw);staged={};output=[];hits=0
        for row in rows:
            name=row['channel'];reader=Receiver()
            if name in self.channels:reader.raw=dict(self.channels[name].raw)
            manifest=codec.canonical(row['manifest'])
            for d in parse(manifest):
                h=d['sha256'];b=self.approved_pool.get(h)
                if h not in reader.raw and type(b) is bytes and len(b)==d['bytes'] and hashof(b)==h:
                    reader.raw[h]=b;hits+=1
            vals=reader.read(manifest,lambda path,n:fetcher('/channels/'+name+path,n))
            need(all(channel(p)==name for p in vals),'PACKET_WRONG_CHANNEL')
            staged[name]=reader;output.extend(vals)
        need(publish(output)[0]==raw,'EXACT_CHANNEL_INDEX')
        self.channels=staged;self.shared_hits+=hits
        return output

def admit_native(pool,packets,authorize):
    # The same parent/roster must be bound into authorize. Only exact,
    # verified packets are added. A rejected packet cannot seed other peers.
    accepted=0;rejected=0
    for packet in packets:
        b=codec.canonical(packet);h=hashof(b)
        if pool.get(h)==b:continue
        try:authorize(packet)
        except (ValueError,TypeError,KeyError):rejected+=1;continue
        pool[h]=b;accepted+=1
    return accepted,rejected
