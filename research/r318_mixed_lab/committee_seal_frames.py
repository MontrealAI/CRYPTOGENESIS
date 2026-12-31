"""Research-only content-addressed carrier for native sealed-round components.

This does not change existing protocol wire, block, quorum or consensus rules.
Each component is encoded under the unchanged native codec, and the complete
semantic seal must still pass its existing native certificate verifier. No
production peer support or over-limit authenticated example is claimed.
"""
from hashlib import sha256
from cryptogenesis import codec,ledger as L
from qualification.chained_peer import SEAL_FORMAT,verify_seal
from qualification.distributed_peer import ROUND_LIMIT

FRAME_FORMAT='cryptogenesis.round-seal-components-research.v1'
FIXED=('format','anchor','proposal','prior_prevotes','prevotes','precommits','native_block')
def fail(ok,msg):
    if not ok:raise ValueError(msg)
def _names(n):
    return list(FIXED)+[f'timeout/{i}' for i in range(n)]
def _hash(data):return sha256(data).hexdigest()
def pack(seal):
    L._object(seal,set(FIXED)|{'timeouts'},'native round seal')
    fail(seal['format']==SEAL_FORMAT,'FORMAT')
    timeouts=seal['timeouts']
    fail(type(timeouts) is list and len(timeouts)<=ROUND_LIMIT,'TIMEOUT_BOUND')
    fields={k:seal[k] for k in FIXED};fields.update({f'timeout/{i}':v for i,v in enumerate(timeouts)})
    frames={k:codec.canonical(v) for k,v in fields.items()}
    descriptor=dict(format=FRAME_FORMAT,timeout_count=len(timeouts),components=[dict(name=k,bytes=len(frames[k]),sha256=_hash(frames[k])) for k in _names(len(timeouts))])
    return codec.canonical(descriptor),frames

def unpack(descriptor,fetch):
    d=codec.loads(descriptor);fail(codec.canonical(d)==descriptor,'MANIFEST_CANONICAL')
    L._object(d,{'format','timeout_count','components'},'component manifest')
    fail(d['format']==FRAME_FORMAT,'MANIFEST_FORMAT')
    n=L._integer(d['timeout_count'],0,ROUND_LIMIT,'timeout count')
    expected=_names(n);rows=d['components']
    fail(type(rows) is list and len(rows)==len(expected),'COMPONENT_COUNT')
    values={}
    for name,row in zip(expected,rows,strict=True):
        L._object(row,{'name','bytes','sha256'},'component descriptor')
        fail(row['name']==name,'COMPONENT_NAME_ORDER')
        size=L._integer(row['bytes'],1,codec.MAX_BYTES,'component byte count')
        digest=row['sha256'];fail(type(digest) is str and len(digest)==64 and all(x in '0123456789abcdef' for x in digest),'COMPONENT_DIGEST')
        # Transport adapters must bound the read to size+1 before calling this API.
        data=fetch(name,size)
        fail(type(data) is bytes and len(data)==size and _hash(data)==digest,'COMPONENT_LENGTH_OR_DIGEST')
        v=codec.loads(data);fail(codec.canonical(v)==data,'COMPONENT_CANONICAL')
        values[name]=v
    seal={k:values[k] for k in FIXED}
    seal['timeouts']=[values[f'timeout/{i}'] for i in range(n)]
    fail(seal['format']==SEAL_FORMAT,'SEAL_FORMAT')
    return seal

def authenticate(parent,descriptor,fetch):
    # Unchanged native verification includes proposal/round/roster/phase and
    # certificate signatures and exact native state transition.
    return verify_seal(parent,unpack(descriptor,fetch))
