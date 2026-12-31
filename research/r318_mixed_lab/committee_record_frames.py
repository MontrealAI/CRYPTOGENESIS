"""Content-bound research archive records: native block, receipt, state separately.

A native block retains its unchanged 2 MiB codec. The research record is
not itself a native wire object. Individually bounded canonical components
and an exact manifest avoid losing a committed in-memory block because
a combined archival wrapper exceeds the native envelope.
"""
from pathlib import Path
from cryptogenesis import codec,ledger as L
from committee_framed_transport import durable_bytes,hashof,need
KINDS=('block','receipt','state')
FORMAT='cryptogenesis.research-block-record-components.v1'

def write_record(path,record):
    L._object(record,set(KINDS),'research record')
    raw={k:codec.canonical(record[k]) for k in KINDS}
    manifest=codec.canonical(dict(format=FORMAT,components=[dict(name=k,bytes=len(raw[k]),sha256=hashof(raw[k])) for k in KINDS]))
    path.mkdir(mode=0o700)
    for k in KINDS:durable_bytes(path/(k+'.json'),raw[k])
    durable_bytes(path/'manifest.json',manifest)
    need(read_record(path)==record,'EXACT_RECORD_READBACK')

def bounded_read(path,size):
    with path.open('rb') as f:return f.read(size+1)

def read_record(path):
    path=Path(path)
    if not path.is_dir():
        b=bounded_read(path,codec.MAX_BYTES);x=codec.loads(b)
        need(codec.canonical(x)==b,'NONCANONICAL');return x
    raw=bounded_read(path/'manifest.json',codec.MAX_BYTES);m=codec.loads(raw)
    L._object(m,{'format','components'},'research record manifest')
    need(codec.canonical(m)==raw and m['format']==FORMAT,'RECORD_FORMAT')
    rows=m['components'];need(type(rows) is list and len(rows)==len(KINDS),'RECORD_COMPONENTS')
    result={}
    for k,row in zip(KINDS,rows,strict=True):
        L._object(row,{'name','bytes','sha256'},'component')
        need(row['name']==k,'RECORD_ORDER')
        n=L._integer(row['bytes'],1,codec.MAX_BYTES,'component size')
        b=bounded_read(path/(k+'.json'),n);need(len(b)==n and hashof(b)==row['sha256'],'RECORD_HASH_OR_SIZE')
        x=codec.loads(b);need(codec.canonical(x)==b,'RECORD_CANONICAL');result[k]=x
    return result
