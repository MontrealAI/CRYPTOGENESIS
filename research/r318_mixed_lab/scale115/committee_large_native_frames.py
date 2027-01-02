"""Isolated fixed-roster valueless framing research. Stock size, admission and wire defaults unchanged.
An actual 115-seat roster is a test parameter, not a production cap or new authority.
Local SQLite records are roster-bounded; every transport frame remains <= MAX_BYTES.
"""
import hashlib,json,re
from cryptogenesis import codec,crypto,ledger as L
from cryptogenesis.node import Store
from qualification.distributed_peer import ROUND_LIMIT
from qualification.chained_peer import verify_seal,SEAL_FORMAT
from committee_packet_channels import ChannelPeer
PREFIX='SOVEREIGN-FRAMED-TEST-'
FORMAT='sovereign.framed-round-seal-research.v2'
FIXED=('format','anchor','proposal','prior_prevotes','prevotes','precommits','native_block','timeouts')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def signer_bound(roster):
    # Exact maximum native signature-map encoding under registered suites.
    dummy={n:{alg:'A'*(4*((crypto.ALGORITHMS[alg].signature_bytes+2)//3))
             for alg in p['keys']} for n,p in sorted(roster.items())}
    # Raw encoding without wire budget, only for a proven local roster.
    return len(json.dumps(dummy,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii'))
def derived_bounds(ledger):
    roster=ledger.genesis['validators'];sig=signer_bound(roster)
    # For one packet-list membership, reserve metadata derived from the fixed
    # signed context and max validator/commitment lengths. Each signer map is bounded.
    per=1024
    packet=sig+len(roster)*per
    return {'proof':packet,'block':codec.MAX_BYTES+sig+1024,
            'seal':codec.MAX_BYTES+(ROUND_LIMIT+5)*packet+8*1024}
class FramedLedger(L.Ledger):
    def __init__(self,genesis,crypto=None):
        p=genesis
        expected=PREFIX+sha(codec.canonical(p['validators']))
        need(p['name']==expected and p['native_asset']=={'symbol':'TEST','decimals':0}
             and p['validator_capacity']==L.COMPONENT_TEST_PROFILE and p['launch_profile']==L.PQ_ONLY_LAUNCH_PROFILE
             and p['round_protocol']==L.SUSTAINED_ROUND_PROFILE and 'financial_authority' not in p,'FRAMED_TEST_SCOPE')
        super().__init__(genesis,crypto)
    def _component_genesis_limit(self,genesis):
        return len(genesis['validators'])
    @property
    def validator_roster_limit(self):
        return len(self._genesis['validators'])
    def _certified_wire(self,block):
        L._object(block,{'body','certificate'},'framed certified block')
        L._wire(block['body'])
        c=L._object(block['certificate'],label='framed certificate')
        need(set(c)<=set(self._state['validators']),'FRAMED_ROSTER')
        for name,sigs in c.items():
            codec.canonical({name:sigs})
            need(set(sigs)==set(L.PQ_ONLY_ALGORITHMS),'FRAMED_DUAL_FAMILY')
        codec.canonical(block,max_bytes=derived_bounds(self)['block'])
class FramedStore(Store):
    _ledger_type=FramedLedger
    def _encode_block(self,block):
        self.ledger._certified_wire(block)
        return codec.canonical(block,max_bytes=derived_bounds(self.ledger)['block']).decode()
    def _decode_block(self,data):
        block=codec.loads(data,max_bytes=derived_bounds(self.ledger)['block'])
        need(self._encode_block(block)==data,'DURABLE_BLOCK_CANONICAL')
        return block
class FramedPeer(ChannelPeer):
    def _encode_proof(self,proof):
        return codec.canonical(proof,max_bytes=derived_bounds(self.rules.ledger)['proof'])
    def _decode_proof(self,raw):
        x=codec.loads(raw,max_bytes=derived_bounds(self.rules.ledger)['proof'])
        need(self._encode_proof(x)==raw,'DURABLE_PROOF_CANONICAL')
        return x
def pack(parent,seal):
    L._object(seal,set(FIXED),'large seal')
    need(seal['format']==SEAL_FORMAT,'FORMAT')
    bounds=derived_bounds(parent)
    # Canonical aggregate is allocated only within a roster-derived budget.
    # The network never receives that aggregate: it receives individually
    # bounded raw canonical byte spans, with exact length and SHA on every span.
    raw=codec.canonical(seal,max_bytes=bounds['seal'])
    parts=[raw[i:i+codec.MAX_BYTES] for i in range(0,len(raw),codec.MAX_BYTES)]
    manifest=codec.canonical(dict(format=FORMAT,chain=parent.chain_id,parent=parent.tip,height=parent.height+1,total=len(raw),sha256=sha(raw),frames=[dict(index=i,bytes=len(b),sha256=sha(b)) for i,b in enumerate(parts)]))
    return manifest,parts
def unpack(parent,manifest,fetch):
    d=codec.loads(manifest);need(codec.canonical(d)==manifest,'MANIFEST_CANONICAL')
    L._object(d,{'format','chain','parent','height','total','sha256','frames'},'large seal manifest')
    need(d['format']==FORMAT and d['chain']==parent.chain_id and d['parent']==parent.tip and type(d['height']) is int and d['height']==parent.height+1,'EXACT_CONTEXT')
    limit=derived_bounds(parent)['seal'];total=L._integer(d['total'],1,limit,'aggregate bytes')
    count=(total+codec.MAX_BYTES-1)//codec.MAX_BYTES
    rows=d['frames'];need(type(rows) is list and len(rows)==count,'FRAME_COUNT')
    parts=[]
    for i,row in enumerate(rows):
        L._object(row,{'index','bytes','sha256'},'frame row')
        size=min(codec.MAX_BYTES,total-i*codec.MAX_BYTES)
        need(type(row['index']) is int and row['index']==i and type(row['bytes']) is int and row['bytes']==size,'FRAME_ORDER_OR_SIZE')
        h=row['sha256'];need(type(h) is str and re.fullmatch('[a-f0-9]{64}',h),'FRAME_DIGEST')
        b=fetch(i,size)
        need(type(b) is bytes and len(b)==size and sha(b)==h,'FRAME_HASH_OR_SIZE')
        parts.append(b)
    raw=b''.join(parts)
    need(len(raw)==total and sha(raw)==d['sha256'],'AGGREGATE_DIGEST')
    seal=codec.loads(raw,max_bytes=limit)
    need(codec.canonical(seal,max_bytes=limit)==raw,'AGGREGATE_CANONICAL')
    return seal
def authenticate(parent,manifest,fetch):
    return verify_seal(parent,unpack(parent,manifest,fetch))
