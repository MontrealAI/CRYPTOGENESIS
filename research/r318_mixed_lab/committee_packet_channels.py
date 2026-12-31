"""Derived protocol-phase channels for bounded incremental transport.

A composite publication can contain more than the original 100 logical
packets, but **each channel snapshot** still uses the old 100 limit and each
HTTP body the old codec. Channel count is derived from existing packet kinds
and round limit, not a new population cap. Native Peer.receive remains the
authority. Separate laboratory format; not deployed wire.
"""
from cryptogenesis import codec,ledger as L
from qualification.distributed_peer import ROUND_LIMIT,FIELDS,Peer
from committee_framed_transport import hashof,need,fetch,pack,unpack
from committee_packet_delta import Receiver,snapshot,parse,get_group
from http.server import BaseHTTPRequestHandler
from contextlib import suppress

FORMAT='cryptogenesis.round-packet-channels-research.v1'
KEYS=tuple(sorted([f'{kind}-{i}' for kind in FIELDS if kind!='application' for i in range(ROUND_LIMIT+1)]+['application']))

def channel(packet):
    kind=packet.get('kind')
    if kind=='application':
        need('round' not in packet,'APPLICATION_ROUND');return 'application'
    n=L._integer(packet.get('round'),0,ROUND_LIMIT,'channel round')
    need(kind in FIELDS,'CHANNEL_KIND');return f'{kind}-{n}'

def publish(packets):
    grouped={}
    for p in packets:grouped.setdefault(channel(p),[]).append(p)
    manifest=[];parts={}
    for name,rows in sorted(grouped.items()):
        need(name in KEYS,'CHANNEL')
        wire,items=snapshot(rows)
        manifest.append(dict(channel=name,manifest=codec.loads(wire)))
        parts[name]=items
    return codec.canonical(dict(format=FORMAT,channels=manifest)),parts

def read_index(raw):
    d=codec.loads(raw);need(codec.canonical(d)==raw,'INDEX_CANONICAL')
    L._object(d,{'format','channels'},'channel index')
    need(d['format']==FORMAT,'INDEX_FORMAT');rows=d['channels']
    need(type(rows) is list and len(rows)<=len(KEYS),'CHANNEL_COUNT')
    last=''
    for r in rows:
        L._object(r,{'channel','manifest'},'channel entry')
        n=r['channel'];need(type(n) is str and n in KEYS and n>last,'CHANNEL_ORDER')
        last=n;need(len(parse(codec.canonical(r['manifest'])))>0,'EMPTY_CHANNEL')
    return rows

class ChannelReceiver:
    def __init__(self):
        self.channels={};self.requests=0;self.body_bytes=0;self.request_target_bytes=0;self.last_complete=None;self.unchanged_polls=0
    def read(self,raw,fetcher):
        rows=read_index(raw);staged={};output=[]
        for row in rows:
            name=row['channel'];reader=Receiver()
            if name in self.channels:reader.raw=dict(self.channels[name].raw)
            vals=reader.read(codec.canonical(row['manifest']),lambda path,n:fetcher('/channels/'+name+path,n))
            need(all(channel(p)==name for p in vals),'PACKET_WRONG_CHANNEL')
            staged[name]=reader;output.extend(vals)
        need(publish(output)[0]==raw,'EXACT_CHANNEL_INDEX')
        self.channels=staged
        return output
    def pull(self,port,*,skip_unchanged=False):
        def get(path,n=None):
            self.requests+=1;self.request_target_bytes+=len(path.encode('ascii'))
            b=fetch(port,path,n)
            if b is not None:self.body_bytes+=len(b)
            return b
        raw=get('/channels-index')
        if raw is None:return []
        if skip_unchanged and raw==self.last_complete:
            # Only the live Peer adapter opts in. Prior complete snapshot
            # was already dispatched to the same native inbox; no auth skipped.
            self.unchanged_polls+=1;return []
        try:
            out=self.read(raw,get);self.last_complete=raw;return out
        except (ValueError,KeyError,TypeError):return []

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        snap=self.server.channel_snapshot;wire=None
        if self.path=='/channels-index':wire=snap[0]
        elif self.path.startswith('/channels/'):
            path=self.path.removeprefix('/channels/')
            name,sep,remainder=path.partition('/')
            if sep and name in snap[1]:wire=get_group(snap[1][name],'/'+remainder)
        else:wire=self.server.framed_seals.get(self.path)
        with suppress(BrokenPipeError,ConnectionResetError,TimeoutError):
            self.send_response(404 if wire is None else 200)
            self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(0 if wire is None else len(wire)))
            self.end_headers()
            if wire is not None:self.wfile.write(wire)

class ChannelPeer(Peer):
    def publish(self):
        packets={self.index(item):item for item in self.own.values()}
        for proof in self.timeout_quorums.values():
            for item in proof:packets[self.index(item)]=item
        proof=self.highest_prevote(self.number)
        if proof:
            for item in self.quorum('prevote',proof['round'],proof['proposal']):packets[self.index(item)]=item
        if self.finality:
            commitment=self.finality['proposal']
            for item in self.quorum('precommit',self.finality['round'],commitment):packets[self.index(item)]=item
            for item in self.quorum('application',None,commitment):packets[self.index(item)]=item
        values=list(packets.values())
        if getattr(self,'_published_values',None)==values:return
        new=publish(values);self._published_values=values;self.server.channel_snapshot=new
        self.server.max_packet_count=max(self.server.max_packet_count,len(values))
        self.server.max_channel_count=max(self.server.max_channel_count,len(new[1]))
        self.server.max_packet_bytes=max(self.server.max_packet_bytes,sum(len(b) for group in new[1].values() for b in group.values()))
        if len(values)>100 and not self.server.captured_over100:
            from committee_framed_transport import durable_bytes
            root=self.server.capture_path;root.mkdir(mode=0o700,parents=True,exist_ok=True)
            for name,items in new[1].items():
                for h,data in items.items():durable_bytes(root/(name+'-'+h+'.json'),data)
            durable_bytes(root/'index.json',new[0]);self.server.captured_over100=True
