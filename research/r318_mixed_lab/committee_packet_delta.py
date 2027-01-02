"""Research-only content-addressed incremental packet retrieval.

Existing 100-logical-packet snapshot and native codec bounds are retained.
No consensus, signature, quorum, or replay rule changes. Each receiver has
a per-peer/session cache, only the immediately verified transport snapshot.
The cache is not an authorization cache: caller must use native receive.
"""
from cryptogenesis import codec,ledger as L
from committee_framed_transport import hashof,need,MAX_PACKETS,fetch
from contextlib import suppress
from http.server import BaseHTTPRequestHandler

FORMAT='cryptogenesis.round-packet-delta-research.v1'

def digest(h):
    return type(h) is str and len(h)==64 and all(c in '0123456789abcdef' for c in h)

def snapshot(packets):
    need(type(packets) is list and len(packets)<=MAX_PACKETS,'PACKET_COUNT')
    raw=[codec.canonical(x) for x in packets];rows=[dict(sha256=hashof(b),bytes=len(b)) for b in raw]
    need(all(0<r['bytes']<=codec.MAX_BYTES-2 for r in rows),'PACKET_LIMIT')
    need(len({r['sha256'] for r in rows})==len(rows),'DUPLICATE_PACKET')
    return codec.canonical(dict(format=FORMAT,count=len(rows),packets=rows)),{r['sha256']:b for r,b in zip(rows,raw,strict=True)}

def parse(manifest):
    d=codec.loads(manifest);need(codec.canonical(d)==manifest,'NONCANONICAL_MANIFEST')
    L._object(d,{'format','count','packets'},'packet delta manifest')
    need(d['format']==FORMAT,'FORMAT')
    n=L._integer(d['count'],0,MAX_PACKETS,'count')
    rows=d['packets'];need(type(rows) is list and len(rows)==n,'COUNT')
    seen=set()
    for r in rows:
        L._object(r,{'bytes','sha256'},'packet delta row')
        need(digest(r['sha256']) and r['sha256'] not in seen,'DUPLICATE_OR_DIGEST')
        seen.add(r['sha256']);L._integer(r['bytes'],1,codec.MAX_BYTES-2,'size')
    return rows

def groups(rows):
    # Greedy native codec byte budget, not an artificial count target.
    result=[];current=[];n=2
    for r in rows:
        if current and n+r['bytes']+1>codec.MAX_BYTES:
            result.append(current);current=[];n=2
        n+=r['bytes']+bool(current);current.append(r)
    if current:result.append(current)
    return result

def group_bytes(rows):return 2+sum(r['bytes'] for r in rows)+max(0,len(rows)-1)

def path_for(rows):return '/packet-delta/'+','.join(r['sha256'] for r in rows)

def get_group(parts,path):
    if not path.startswith('/packet-delta/'):return None
    # Strict maximum URL length derives from 100 permitted digests.
    requested=path.removeprefix('/packet-delta/')
    if not requested or len(requested)>MAX_PACKETS*65-1:return None
    hs=requested.split(',')
    if len(hs)>MAX_PACKETS or len(set(hs))!=len(hs) or not all(digest(h) and h in parts for h in hs):return None
    data=[parts[h] for h in hs]
    if 2+sum(map(len,data))+len(data)-1>codec.MAX_BYTES:return None
    return b'['+b','.join(data)+b']'

class Receiver:
    def __init__(self):
        self.raw={};self.requests=0;self.body_bytes=0;self.request_path_bytes=0
    def read(self,manifest,read_group):
        rows=parse(manifest)
        missing=[r for r in rows if r['sha256'] not in self.raw or len(self.raw[r['sha256']])!=r['bytes'] or hashof(self.raw[r['sha256']])!=r['sha256']]
        staged={}
        for group in groups(missing):
            raw=read_group(path_for(group),group_bytes(group))
            need(type(raw) is bytes and len(raw)==group_bytes(group),'GROUP_LENGTH')
            entries=codec.loads(raw)
            need(type(entries) is list and len(entries)==len(group) and codec.canonical(entries)==raw,'GROUP_CANONICAL')
            for r,x in zip(group,entries,strict=True):
                b=codec.canonical(x);need(len(b)==r['bytes'] and hashof(b)==r['sha256'],'PACKET_DIGEST')
                staged[r['sha256']]=b
        final={}
        for r in rows:
            h=r['sha256'];b=staged.get(h,self.raw.get(h))
            need(type(b) is bytes and len(b)==r['bytes'] and hashof(b)==h,'CACHE_DIGEST')
            final[h]=b
        vals=[codec.loads(final[r['sha256']]) for r in rows]
        need(snapshot(vals)[0]==manifest,'EXACT_MANIFEST')
        # Replace only after all checks; retain only the current snapshot.
        self.raw=final
        return vals
    def pull(self,port):
        def get(path,n=None):
            self.requests+=1;self.request_path_bytes+=len(path.encode('ascii'))
            b=fetch(port,path,n)
            if b is not None:self.body_bytes+=len(b)
            return b
        manifest=get('/packet-delta-manifest')
        need(manifest is not None,'MANIFEST_MISSING')
        return self.read(manifest,get)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        snap=self.server.delta_snapshot
        if self.path=='/packet-delta-manifest':wire=snap[0]
        else:wire=get_group(snap[1],self.path)
        with suppress(BrokenPipeError,ConnectionResetError,TimeoutError):
            self.send_response(404 if wire is None else 200)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(0 if wire is None else len(wire)))
            self.end_headers()
            if wire is not None:self.wfile.write(wire)
