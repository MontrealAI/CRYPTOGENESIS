"""Research-only authenticated sparse range state, not native SOV consensus.
Uniform subtrees compress logical state; divergent holders get independent paths.
No wallet keys, external calls, financial authority, or new cryptographic primitive.
"""
from dataclasses import dataclass, replace
from hashlib import sha384
import json
from pathlib import Path
import random
import sys


TAG = b"SOVEREIGN/adaptive-range-research/v1\0"
POPULATIONS = (10**6, 10**9, 10**12, 10**14, 10**20)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")


def integer(value):
    require(type(value) is int and value >= 0, "nonnegative integer required")
    return str(value)


@dataclass(frozen=True, slots=True)
class Head:
    lo: int
    hi: int
    total: int
    digest: str
    uniform: tuple | None

    def wire(self):
        return [integer(self.lo), integer(self.hi), integer(self.total), self.digest,
                None if self.uniform is None else [integer(v) for v in self.uniform]]


@dataclass(frozen=True, slots=True)
class Node:
    head: Head
    left: 'Node | None' = None
    right: 'Node | None' = None


def uniform(lo, hi, balance=1, nonce=0):
    require(type(lo) is int and type(hi) is int and 0 <= lo < hi, "invalid interval")
    values = [integer(lo), integer(hi), integer(balance), integer(nonce)]
    h = sha384(TAG + encode(["uniform", *values])).hexdigest()
    return Node(Head(lo, hi, (hi-lo)*balance, h, (balance, nonce)))


def valid_head(h):
    require(type(h) is Head and type(h.lo) is int and type(h.hi) is int
            and type(h.total) is int and 0 <= h.lo < h.hi and h.total >= 0
            and type(h.digest) is str and len(h.digest) == 96
            and all(c in "0123456789abcdef" for c in h.digest), "malformed proof head")
    if h.uniform is not None:
        require(type(h.uniform) is tuple and len(h.uniform) == 2, "malformed uniform state")
        require(uniform(h.lo, h.hi, *h.uniform).head == h, "invalid uniform commitment")
    else:
        require(h.hi-h.lo > 1, "nonuniform singleton")


def combine(a, b):
    """Combine two canonical child commitments. Child totals are authenticated."""
    require(a.hi == b.lo and a.hi == (a.lo+b.hi)//2, "noncanonical or overlapping children")
    if a.uniform is not None and a.uniform == b.uniform:
        return uniform(a.lo, b.hi, *a.uniform).head
    total = a.total+b.total
    h = sha384(TAG + encode(["branch", a.wire(), b.wire()])).hexdigest()
    return Head(a.lo, b.hi, total, h, None)


def join(a, b):
    h = combine(a.head, b.head)
    return Node(h) if h.uniform is not None else Node(h, a, b)


def split(node):
    h = node.head
    require(h.hi-h.lo > 1, "cannot split singleton")
    if h.uniform is None:
        require(node.left is not None and node.right is not None, "missing branch data")
        return node.left, node.right
    mid = (h.lo+h.hi)//2
    return uniform(h.lo, mid, *h.uniform), uniform(mid, h.hi, *h.uniform)


def get(node, ident):
    require(type(ident) is int and node.head.lo <= ident < node.head.hi, "ID outside domain")
    while node.head.uniform is None:
        a,b = split(node)
        node = a if ident < a.head.hi else b
    return node.head.uniform


def update(node, ident, value):
    require(node.head.lo <= ident < node.head.hi, "ID outside domain")
    if node.head.uniform == value:
        return node
    if node.head.hi-node.head.lo == 1:
        return uniform(node.head.lo,node.head.hi,*value)
    a,b = split(node)
    return join(update(a,ident,value),b) if ident < a.head.hi else join(a,update(b,ident,value))


def transfer(node, src, dst, amount, nonce, *, authorized):
    require(authorized is True, "authority absent (abstract test flag)")
    require(type(amount) is int and amount > 0 and src != dst, "invalid amount or self transfer")
    a,n = get(node,src)
    b,m = get(node,dst)
    require(type(nonce) is int and nonce == n and a >= amount, "stale nonce or insufficient balance")
    successor = update(update(node,src,(a-amount,n+1)),dst,(b+amount,m))
    require(successor.head.total == node.head.total, "conservation failure")
    return successor


def prove(node, ident):
    require(type(ident) is int and node.head.lo <= ident < node.head.hi, "ID outside domain")
    path = []
    while node.head.uniform is None:
        a,b = split(node)
        if ident < a.head.hi:
            path.append(("right", b.head)); node = a
        else:
            path.append(("left", a.head)); node = b
    return node.head, tuple(reversed(path))


def verify(pin, ident, proof):
    """Authenticate one logical state against a separately trusted root."""
    valid_head(pin)
    leaf,path = proof
    valid_head(leaf)
    require(type(ident) is int and leaf.lo <= ident < leaf.hi and leaf.uniform is not None,
            "proof not for requested ID")
    require(len(path) <= (pin.hi-pin.lo).bit_length(), "path exceeds interval depth")
    cur = leaf
    for side,sibling in path:
        valid_head(sibling)
        require(side in ("left","right"), "invalid direction")
        cur = combine(sibling,cur) if side == "left" else combine(cur,sibling)
    require(cur == pin, "proof differs from trusted root")
    return leaf.uniform


def size(node):
    # Reachable nodes and compact descriptor payload, not Python heap/RSS or storage engine bytes.
    pending = [node]; nodes = payload = 0
    while pending:
        item = pending.pop(); nodes += 1; payload += len(encode(item.head.wire()))
        if item.left is not None:
            pending.extend((item.left,item.right))
    return nodes,payload


def checkpoint(node):
    """Serialize only divergent uniform intervals; authenticate reconstructed root externally."""
    stack = [node]; exceptions = []
    while stack:
        item = stack.pop(); h = item.head
        if h.uniform is None:
            a,b = split(item); stack.extend((b,a))
        elif h.uniform != (1,0):
            exceptions.append([integer(h.lo),integer(h.hi),*map(integer,h.uniform)])
    return {"version":1,"lo":integer(node.head.lo),"hi":integer(node.head.hi),
            "default":["1","0"],"exceptions":exceptions}


def decimal(value):
    require(type(value) is str and 0 < len(value) <= 128 and value.isascii()
            and value.isdigit() and (value == "0" or value[0] != "0"),"noncanonical integer")
    return int(value)


def patch_range(node, lo, hi, value):
    h=node.head
    require(h.lo<=lo<hi<=h.hi,"range outside state")
    if (lo,hi)==(h.lo,h.hi):return uniform(lo,hi,*value)
    a,b=split(node); mid=a.head.hi
    if lo<mid:a=patch_range(a,lo,min(hi,mid),value)
    if hi>mid:b=patch_range(b,max(lo,mid),hi,value)
    return join(a,b)


def restore(pin, packet):
    valid_head(pin)
    require(type(packet) is dict and set(packet)=={"version","lo","hi","default","exceptions"}
            and type(packet["version"]) is int and packet["version"]==1
            and packet["default"]==["1","0"] and type(packet["exceptions"]) is list,
            "malformed checkpoint")
    require(len(packet["exceptions"])<=4096 and len(encode(packet))<=1024*1024,
            "local research checkpoint budget exceeded")
    lo,hi=decimal(packet["lo"]),decimal(packet["hi"])
    require((lo,hi)==(pin.lo,pin.hi),"checkpoint interval mismatch")
    root=uniform(lo,hi); end=lo
    for row in packet["exceptions"]:
        require(type(row) is list and len(row)==4,"malformed exception")
        a,b,v,n=map(decimal,row)
        require(end<=a<b<=hi and (v,n)!=(1,0),"overlap or redundant exception")
        root=patch_range(root,a,b,(v,n)); end=b
    require(root.head==pin and checkpoint(root)==packet,"checkpoint not canonical or root differs")
    return root


def refused(fn):
    try:
        fn()
    except ValueError:
        return 1
    raise AssertionError("negative control accepted")


def dense_oracle():
    """Independent explicit 257-holder balances and nonces, including invalid requests."""
    rng = random.Random(20261204); n = 257; root = uniform(0,n)
    balances = [1]*n; nonces = [0]*n; accepted = rejected = compared = 0
    for i in range(1500):
        a,b = rng.sample(range(n),2); amount = rng.randrange(1,4)
        auth = i%7 != 0; nonce = nonces[a]+(i%11 == 0)
        expected = auth and nonce == nonces[a] and balances[a] >= amount
        old = root
        try:
            root = transfer(root,a,b,amount,nonce,authorized=auth)
        except ValueError:
            require(not expected and root is old, "oracle disagrees with refusal"); rejected += 1
        else:
            require(expected, "oracle disagrees with acceptance"); accepted += 1
            balances[a]-=amount; balances[b]+=amount; nonces[a]+=1
        for j in range(n):
            require(get(root,j) == (balances[j],nonces[j]), "dense state mismatch"); compared+=1
        require(root.head.total == sum(balances) == n, "dense total mismatch")
    require(accepted > 100 and rejected > 100, "vacuous oracle")
    return {"holders":n,"attempts":1500,"accepted":accepted,"refused":rejected,"individual_comparisons":compared}


def campaign(pop):
    rng = random.Random(20261204); root = uniform(0,pop); initial = root.head
    # Distinct senders and recipients on this fixture. 512 genuine sparse state transitions.
    ids = rng.sample(range(pop),1024) if pop <= sys.maxsize else sorted({rng.randrange(pop) for _ in range(2048)})[:1024]
    require(len(ids)==len(set(ids))==1024,"fixture identities not unique")
    for a,b in zip(ids[::2],ids[1::2],strict=True):
        root = transfer(root,a,b,1,0,authorized=True)
    require(root.head.total == initial.total == pop,"population conservation")
    proof_sizes=[]
    for i in ids[:64]+[0,pop-1]:
        proof=prove(root,i)
        require(verify(root.head,i,proof)==get(root,i),"membership proof mismatch")
        leaf,path=proof
        proof_sizes.append(len(encode([leaf.wire(),[[side,h.wire()] for side,h in path]])))
    a,b=split(root); merged=join(a,b)
    require(merged.head==root.head and a.head.total+b.head.total==pop,"split/recombine mismatch")
    # Refine each child separately, reconstruct same authenticated root.
    children=[*split(a),*split(b)]
    require(join(join(*children[:2]),join(*children[2:])).head==root.head,"four-domain recombination")
    ident=ids[0]; proof=prove(root,ident); leaf,path=proof
    negatives=0
    negatives+=refused(lambda:verify(initial,ident,proof))
    negatives+=refused(lambda:verify(root.head,pop,proof))
    negatives+=refused(lambda:verify(root.head,ident,(replace(leaf,total=leaf.total+1),path)))
    side,sib=path[0]
    negatives+=refused(lambda:verify(root.head,ident,(leaf,((side,replace(sib,digest="0"*96)),*path[1:]))))
    negatives+=refused(lambda:transfer(root,ident,ids[1],1,0,authorized=True))
    negatives+=refused(lambda:transfer(root,ids[1],ident,1,0,authorized=False))
    negatives+=refused(lambda:combine(a.head,a.head))
    nodes,payload=size(root)
    packet=checkpoint(root); checkpoint_bytes=len(encode(packet))
    restored=restore(root.head,packet)
    require(restored.head==root.head,"checkpoint reconstruction failed")
    del restored
    altered={**packet,"exceptions":[list(row) for row in packet["exceptions"]]}
    altered["exceptions"][0][2]=str(int(altered["exceptions"][0][2])+1)
    negatives+=refused(lambda:restore(root.head,altered))
    overlap={**packet,"exceptions":[packet["exceptions"][0],*packet["exceptions"]]}
    negatives+=refused(lambda:restore(root.head,overlap))
    negatives+=refused(lambda:restore(initial,packet))
    # Simulate disjoint local writes after a canonical split. This is state composition,
    # not a proof of distributed finality, membership authority or atomic remote spending.
    def unused(node,start):
        while start < node.head.hi:
            if get(node,start)==(1,0):return start
            start+=1
        raise ValueError("no unchanged holder in fixture")
    x=unused(a,a.head.lo); y=unused(a,x+1)
    z=unused(b,b.head.lo); w=unused(b,z+1)
    local=join(transfer(a,x,y,1,0,authorized=True),transfer(b,z,w,1,0,authorized=True))
    global_result=transfer(transfer(root,x,y,1,0,authorized=True),z,w,1,0,authorized=True)
    require(local.head==global_result.head and local.head.total==pop,"disjoint local writes differ")
    negatives+=refused(lambda:transfer(a,x,z,1,0,authorized=True))
    negatives+=refused(lambda:verify(local.head,x,prove(root,x)))
    return {"logical_population":str(pop),"toy_supply":str(root.head.total),"sparse_transfers":512,
            "changed_holders":1024,"reachable_nodes":nodes,"descriptor_payload_bytes":payload,
            "checkpoint_bytes":checkpoint_bytes,"checkpoint_exceptions":len(packet["exceptions"]),
            "checkpoint_reconstruction":True,"max_sample_proof_bytes":max(proof_sizes),"proofs_checked":len(proof_sizes),
            "canonical_split_recombine":True,"four_way_recombine":True,
            "disjoint_local_writes_recombine":True,"negative_controls":negatives,
            "root":root.head.digest}


def main():
    result={"schema":"sovereign.adaptive-range-research.v1","status":"PASS_MODEL_ONLY",
            "scope":"Synthetic uniform toy balances, actual SHA-384 commitments and sparse updates; no native consensus, signatures or production state.",
            "dense_oracle":dense_oracle(),"cohorts":[campaign(n) for n in POPULATIONS]}
    data=json.dumps(result,indent=2,sort_keys=True)+"\n"
    require(len(data.encode())<=16384,"research report budget exceeded")
    if len(sys.argv)==3 and sys.argv[1]=="--verify":
        require(Path(sys.argv[2]).read_bytes()==data.encode(),"report differs")
        print("PASS_MODEL_ONLY: exact report reproduced")
    elif len(sys.argv)==3 and sys.argv[1]=="--output":
        with Path(sys.argv[2]).open("x",encoding="utf-8") as f:f.write(data)
    elif len(sys.argv)==1:print(data,end="")
    else:raise ValueError("usage: adaptive_ranges.py [--verify FILE | --output NEWFILE]")


if __name__=="__main__":main()
