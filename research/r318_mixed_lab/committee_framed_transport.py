"""Research-only bounded snapshot and seal transport. Native verifier untouched."""
from hashlib import sha256
from http.client import HTTPConnection,HTTPException
from cryptogenesis import codec,ledger as L
from qualification.distributed_peer import Peer,_Handler
from committee_seal_frames import pack,unpack
from pathlib import Path
import os,tempfile

FORMAT='cryptogenesis.round-packet-batches-research.v1'
# Preserve existing pull() logical snapshot bound; each batch uses native codec.
MAX_PACKETS=100

def need(ok,reason):
    if not ok:raise ValueError(reason)

def hashof(x):return sha256(x).hexdigest()

def packet_snapshot(packets):
    need(type(packets) is list and len(packets)<=MAX_PACKETS,'PACKET_COUNT')
    batches=[];batch=[];size=2
    for packet in packets:
        raw=codec.canonical(packet)
        need(len(raw)+2<=codec.MAX_BYTES,'SINGLE_PACKET_SIZE')
        if batch and size+len(raw)+1>codec.MAX_BYTES:
            batches.append(codec.canonical(batch));batch=[];size=2
        size+=len(raw)+bool(batch);batch.append(packet)
    if batch:batches.append(codec.canonical(batch))
    manifest=codec.canonical(dict(format=FORMAT,count=len(packets),batches=[dict(bytes=len(b),sha256=hashof(b)) for b in batches]))
    return manifest,{hashof(b):b for b in batches}

def decode_snapshot(manifest,fetch):
    d=codec.loads(manifest);need(codec.canonical(d)==manifest,'MANIFEST_CANONICAL')
    L._object(d,{'format','count','batches'},'packet manifest')
    need(d['format']==FORMAT,'MANIFEST_FORMAT')
    count=L._integer(d['count'],0,MAX_PACKETS,'packet count')
    rows=d['batches'];need(type(rows) is list and len(rows)<=count,'BATCH_COUNT')
    result=[];seen=set()
    for row in rows:
        L._object(row,{'bytes','sha256'},'packet batch')
        n=L._integer(row['bytes'],2,codec.MAX_BYTES,'batch size')
        h=row['sha256'];need(type(h) is str and len(h)==64 and all(x in '0123456789abcdef' for x in h) and h not in seen,'BATCH_DIGEST')
        seen.add(h);raw=fetch(h,n)
        need(type(raw) is bytes and len(raw)==n and hashof(raw)==h,'BATCH_LENGTH_DIGEST')
        v=codec.loads(raw);need(type(v) is list and len(v)>0 and codec.canonical(v)==raw,'BATCH_CANONICAL')
        result.extend(v);need(len(result)<=count,'COUNT_OVERFLOW')
    need(len(result)==count,'COUNT_MISMATCH')
    # Canonical greedy partition, as well as exact packet order.
    need(packet_snapshot(result)[0]==manifest,'NONCANONICAL_PARTITION')
    return result

def fetch(port,path,expected=None):
    conn=HTTPConnection('127.0.0.1',port,timeout=.75)
    try:
        conn.request('GET',path);response=conn.getresponse()
        if response.status!=200:return None
        n=response.getheader('Content-Length')
        need(type(n) is str and n.isdecimal() and len(n)<=10,'HTTP_LENGTH')
        n=int(n);need(0<n<=codec.MAX_BYTES and (expected is None or expected==n),'HTTP_SIZE')
        raw=response.read(n+1);need(len(raw)==n,'HTTP_BODY')
        return raw
    except (OSError,HTTPException,ValueError):return None
    finally:conn.close()

def pull(port):
    raw=fetch(port,'/packet-manifest')
    if raw is None:return []
    try:return decode_snapshot(raw,lambda h,n:fetch(port,'/packet/'+h,n))
    except (ValueError,TypeError,KeyError):return []

def seal_pull(port,height):
    root=f'/framed-seal/{height}'
    raw=fetch(port,root)
    if raw is None:return None
    try:return unpack(raw,lambda name,n:fetch(port,root+'/'+name,n))
    except (ValueError,TypeError,KeyError):return None

class Handler(_Handler):
    def do_GET(self):
        # Immutable mapping replaced atomically by the owner. A concurrent
        # update can cause an old content-addressed fetch to return 404, never
        # inconsistent data accepted as an authentic packet.
        snap=self.server.packet_snapshot
        if self.path=='/packet-manifest':wire=snap[0]
        elif self.path.startswith('/packet/'):wire=snap[1].get(self.path.removeprefix('/packet/'))
        else:wire=self.server.framed_seals.get(self.path)
        from contextlib import suppress
        with suppress(BrokenPipeError,ConnectionResetError,TimeoutError):
            self.send_response(404 if wire is None else 200)
            self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(0 if wire is None else len(wire)))
            self.end_headers()
            if wire is not None:self.wfile.write(wire)

class FramedPeer(Peer):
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
        new=packet_snapshot(values)
        self._published_values=values
        self.server.packet_snapshot=new
        if len(new[1])>1 and not self.server.captured_multi_batch:
            root=self.server.capture_path
            root.mkdir(mode=0o700,parents=True,exist_ok=True)
            for h,data in new[1].items():durable_bytes(root/(h+'.json'),data)
            durable_bytes(root/'manifest.json',new[0])
            self.server.captured_multi_batch=True
        self.server.max_packet_batches=max(self.server.max_packet_batches,len(new[1]))
        self.server.max_packet_bytes=max(self.server.max_packet_bytes,sum(map(len,new[1].values())))

def durable_bytes(p,data):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    need(not p.is_symlink(),'SYMLINK')
    fd,t=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.link(t,p)
        from cryptogenesis.wallet import sync_directory
        sync_directory(p.parent)
    finally:os.unlink(t)

def path_for(root,name):
    return root/(name.replace('/','-')+'.json')

def persist(root,source,seal):
    # Manifest binds all components; publish source marker LAST before Store commit.
    manifest,parts=pack(seal)
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    def put(p,data):
        if p.exists():need(p.read_bytes()==data,'DURABLE_CONFLICT')
        else:durable_bytes(p,data)
    for name,data in parts.items():put(path_for(root,name),data)
    put(root/'manifest.json',manifest)
    put(root/'source.json',codec.canonical(dict(source=source,manifest_sha256=hashof(manifest))))
    return manifest,parts

def read_persisted(root):
    raw=(root/'manifest.json').read_bytes();binding=codec.loads((root/'source.json').read_bytes())
    L._object(binding,{'source','manifest_sha256'},'durable seal binding')
    need(binding['source'] in ('peer-sync','local-quorum') and binding['manifest_sha256']==hashof(raw),'DURABLE_BINDING')
    def read(name,n):
        with path_for(root,name).open('rb') as f:return f.read(n+1)
    return binding['source'],unpack(raw,read)
