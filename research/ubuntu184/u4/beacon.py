"""Restricted Fulu reader for an equal-weight, no-churn, single-committee-per-slot fixture.

Anchor at a separately pinned pre-service finalized checkpoint. Only accept consecutive
two-thirds signed links. Do not infer Casper finality from a node's finalized flag.
See ethereum/consensus-specs v1.6.0, phase0, Altair, Electra and Fulu.
"""
from collections import defaultdict
from hashlib import sha256

from contract import check
from ethereum import hexdata, bitset, uint, beacon_header_root

ZERO = bytes(32)


def h(data):
    return sha256(data).digest()


def word(x, width=8):
    return uint(x).to_bytes(width,'little').ljust(32,b'\0')


def merkle(parts, limit=None):
    nodes = list(parts)
    limit = limit if limit is not None else len(nodes)
    check(0 < limit and len(nodes)<=limit and all(len(x)==32 for x in nodes), 'SSZ width')
    empty = ZERO
    nodes = nodes or [empty]
    for _ in range((limit-1).bit_length()):
        if len(nodes)%2:
            nodes.append(empty)
        nodes = [h(a+b) for a,b in zip(nodes[::2],nodes[1::2])]
        empty = h(empty+empty)
    return nodes[0]


def sequence(items, limit):
    items = list(items)
    return h(merkle(items,limit)+word(len(items)))


def vector(value, n):
    b = hexdata(value,n)
    return merkle(b[i:i+32].ljust(32,b'\0') for i in range(0,n,32))


def byte_list(x, limit):
    raw = hexdata(x,(len(x)-2)//2)
    check(len(raw)<=limit, 'oversized payload item')
    root = merkle([raw[i:i+32].ljust(32,b'\0') for i in range(0,len(raw),32)],(limit+31)//32)
    return h(root+word(len(raw)))


def root(x):
    return hexdata(x,32)


def attestation_data(d):
    def cp(part):
        return h(word(part['epoch'])+root(part['root']))
    return merkle([word(d['slot']),word(d['index']),root(d['beacon_block_root']),
                   cp(d['source']),cp(d['target'])])


def attestation(a):
    x = a['aggregation_bits']
    raw = hexdata(x,(len(x)-2)//2)
    size = int.from_bytes(raw,'little').bit_length()-1
    check(0<size<=2048 and (size//8+1)==len(raw),'single committee bitlist')
    values = int.from_bytes(raw,'little') ^ (1<<size)
    packed = values.to_bytes((size+7)//8,'little')
    bits = h(merkle([packed[i:i+32].ljust(32,b'\0') for i in range(0,len(packed),32)],512)+word(size))
    return merkle([bits,attestation_data(a['data']),vector(a['signature'],96),vector(a['committee_bits'],8)])


def execution(p):
    def withdrawal(w):
        return merkle([word(w['index']),word(w['validator_index']),vector(w['address'],20),word(w['amount'])])
    return merkle([root(p['parent_hash']),vector(p['fee_recipient'],20),root(p['state_root']),
                   root(p['receipts_root']),vector(p['logs_bloom'],256),root(p['prev_randao']),
                   word(p['block_number']),word(p['gas_limit']),word(p['gas_used']),word(p['timestamp']),
                   byte_list(p['extra_data'],32),word(p['base_fee_per_gas'],32),root(p['block_hash']),
                   sequence((byte_list(tx,1<<30) for tx in p['transactions']),1<<20),
                   sequence(map(withdrawal,p['withdrawals']),16),word(p['blob_gas_used']),word(p['excess_blob_gas'])])


def body_root(b):
    def empty(obj, key, width):
        check(obj[key]==[], 'unsupported fixture event '+key)
        return sequence([],width)
    e,s,r = b['eth1_data'], b['sync_aggregate'], b['execution_requests']
    return merkle([vector(b['randao_reveal'],96),
        merkle([root(e['deposit_root']),word(e['deposit_count']),root(e['block_hash'])]),root(b['graffiti']),
        empty(b,'proposer_slashings',16),empty(b,'attester_slashings',1),
        sequence(map(attestation,b['attestations']),8), empty(b,'deposits',16),
        empty(b,'voluntary_exits',16),
        h(vector(s['sync_committee_bits'],64)+vector(s['sync_committee_signature'],96)),
        execution(b['execution_payload']),empty(b,'bls_to_execution_changes',16),
        empty(b,'blob_kzg_commitments',4096),
        merkle([empty(r,'deposits',8192),empty(r,'withdrawals',16),empty(r,'consolidations',2)])])


def shuffle(i, count, seed):
    for rnd in range(90):
        data = seed+bytes([rnd])
        flip = (int.from_bytes(h(data)[:8],'little')-i)%count
        pos = max(i,flip)
        if h(data+(pos//256).to_bytes(4,'little'))[(pos//8)%32] & (1<<(pos%8)):
            i = flip
    return i


def committee(n, epoch, mix):
    seed = h(bytes([1,0,0,0])+epoch.to_bytes(8,'little')+mix)
    order = [shuffle(i,n,seed) for i in range(n)]
    return {32*epoch+i:order[i*n//32:(i+1)*n//32] for i in range(32)}


def proposer(n, slot, mix):
    seed = h(h(bytes(4)+(slot//32).to_bytes(8,'little')+mix)+slot.to_bytes(8,'little'))
    for i in range(1<<16):
        x = h(seed+(i//16).to_bytes(8,'little'))
        value = int.from_bytes(x[2*(i%16):2*(i%16)+2],'little')
        if value*2048 <= 32*65535:
            return shuffle(i%n,n,seed)
    raise ValueError('proposer selection exhausted')


def genesis_roster(keys):
    # W1 deposits are all effective at genesis with the same fixed withdrawal destination.
    credentials = bytes.fromhex('01'+'00'*11+'ab'*20)
    far = word(2**64-1)
    rows = (merkle([vector(k,48),credentials,word(32_000_000_000),word(0),
                    word(0),word(0),far,far]) for k in keys)
    return '0x'+sequence(rows,1<<40).hex()


def signed(message, domain, genesis):
    # U1 uses Fulu from slot zero, fork version 0x06018418.
    fork = h(bytes.fromhex('06018418').ljust(32,b'\0')+root(genesis))
    return h(message+domain.to_bytes(4,'little')+fork[:28])


def quorum_path(votes, n, start, last):
    q = (2*n+2)//3
    check(last>start,'no new checkpoint')
    for epoch in range(start+1,last+2):
        voters = votes.get((epoch-1,epoch),set())
        check(voters<=set(range(n)) and len(voters)>=q,'missing signed finality link '+str(epoch))
    return q


def verify(bound, records, epochs, required):
    """A strict sufficient direct-link proof, not a general fork choice or state transition client."""
    from py_ecc.bls import G2ProofOfPossession as BLS
    chain = bound['chain']
    pre = chain['pre']
    n = len(bound['members'])
    keys = [hexdata(k,48) for k in bound['members']]
    check(len(set(keys))==n and all(BLS.KeyValidate(k) for k in keys), 'validator keys')
    genesis = chain['identity']['genesis']['genesis_validators_root']
    check(genesis_roster(bound['members'])==genesis,'genesis validator commitment')
    start = pre['epoch']
    check(pre['slot']==32*start and start>0, 'anchor is not at boundary')
    last = max(cp['epoch'] for cp in required)
    header, payload, mixes = {}, {}, {}
    votes, duties = defaultdict(set), defaultdict(set)
    window = set(epochs)
    check(window and max(window)<=last and (last+2)//256==start//256, 'outside proof window')
    sync = chain['sync']
    check(len(sync)==512 and set(sync)<=set(range(n)), 'sync roster')
    committees = {}
    for pos, rec in enumerate(records):
        msg,b = rec['message'],rec['message']['body']
        s = uint(msg['slot'])
        epoch = s//32
        body = body_root(b)
        block = beacon_header_root(dict(slot=s, proposer=msg['proposer_index'], parent=msg['parent_root'],
                      beacon_state=msg['state_root'],body='0x'+body.hex()))
        p = b['execution_payload']
        if pos==0:
            check(s==pre['slot'] and block==pre['root'],'anchor substitution')
        else:
            check(s==prev+1 and msg['parent_root']==header[prev] and
                  p['parent_hash']==payload[prev]['block_hash'] and
                  uint(p['block_number'])==uint(payload[prev]['block_number'])+1,'broken signed ancestry')
        header[s],payload[s] = block,p
        if s%32==0:
            # Execution is processed before this slot’s reveal.
            mixes[epoch-1] = root(p["prev_randao"])
            if epoch>start:
                committees[epoch] = committee(n,epoch,mixes[epoch-2])
        if epoch in window:
            idx = uint(msg['proposer_index'])
            check(idx==proposer(n,s,mixes[epoch-2]) and BLS.Verify(keys[idx],
                  signed(root(block),0,genesis),hexdata(rec['signature'],96)), 'proposal signature or assignment')
            duties['proposals'].add((s,idx))
        if (s-1)//32 in window:
            agg = b['sync_aggregate']
            participants = [sync[i] for i in bitset(agg['sync_committee_bits'],512)]
            check(set(participants)==set(sync) and BLS.FastAggregateVerify([keys[i] for i in participants],
                  signed(root(header[s-1]),7,genesis),hexdata(agg['sync_committee_signature'],96)),
                  'sync duties')
            duties['sync'].update((s-1,i) for i in participants)
        for att in b['attestations']:
            d = att['data']
            a = uint(d['slot'])
            e = a//32
            if not start<e<=last+1:
                continue
            src,tgt = d['source'],d['target']
            check(e==uint(tgt['epoch']) and uint(src['epoch'])==e-1 and a<s<(e+2)*32 and
                  tgt['root']==header[e*32] and src['root']==header[(e-1)*32] and
                  d['beacon_block_root']==header[a] and uint(d['index'])==0 and
                  bitset(att['committee_bits'],64)==[0], 'attestation ancestry')
            group = committees[e][a]
            ids = [group[j] for j in bitset(att['aggregation_bits'],len(group),True)]
            check(ids and BLS.FastAggregateVerify([keys[i] for i in ids],
                  signed(attestation_data(d),1,genesis),hexdata(att['signature'],96)), 'attestation signature')
            votes[e-1,e].update(ids)
            if e in window:
                duties['attestations'].update((a,i) for i in ids)
        prev = s
    check(prev==32*(last+2),'truncated beacon export')
    for cp in [pre,*required]:
        s = cp['slot']
        check(s==32*cp['epoch'] and cp['root']==header[s] and cp['height']==uint(payload[s]['block_number'])
              and all(cp[k]==payload[s][v] for k,v in [('execution_hash','block_hash'),('state_root','state_root'),
              ('receipts_root','receipts_root')]), 'unbound execution checkpoint')
    q = quorum_path(votes,n,start,last)
    check(len(duties['proposals'])==len(window)*32 and len(duties['attestations'])==len(window)*n
          and len(duties['sync'])==len(window)*32*len(set(sync)), 'missing service duty')
    return dict(active=len({i for s,i in duties['attestations']}), quorum=q,
                duties={k:len(v) for k,v in duties.items()}, finalized_epoch=last,
                basis='signed consecutive FFG links from pinned pre-service anchor')
