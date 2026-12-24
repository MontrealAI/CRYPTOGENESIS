import sys,hashlib,json
from pathlib import Path
sys.path[:0]=sys.argv[1:4]+sys.argv[5:]
from recover_h5 import recover
from cryptogenesis.codec import canonical
from cryptogenesis import ledger
p,rows=recover(Path("Community-00001-H5-Proof.tgz"))
h=lambda x:hashlib.sha256(canonical(x,max_bytes=3<<20)).hexdigest()
b=[[ledger.block_id(s["native_block"]["body"]),h(s["native_block"])] for s,c in rows]
assert [c["statement"]["block_id"] for s,c in rows]==[x[0] for x in b]
print(json.dumps(dict(genesis=h(p["genesis"]),chain=p["chain"],blocks=b,floor=h(rows[-1][1]))))