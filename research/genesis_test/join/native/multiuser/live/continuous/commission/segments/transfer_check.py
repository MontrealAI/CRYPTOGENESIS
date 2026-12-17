"""Exercise incremental page transfer, independent validation and exact terminal pin."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
from proof_mirror import local, prefix
from segments import opened, pages, cid, require
from transfer import transfer

base = Path(sys.argv[1])
config = json.loads((base/'h13.json').read_bytes())
pins, root = config['pins'], config['root']
source = lambda k: local(base/'h13',k)
manifest = source(root)
m = json.loads(manifest)
limit = 16<<20
stats = []
with TemporaryDirectory() as a, TemporaryDirectory() as b:
    with opened(Path(a),pins,limit) as sender, opened(Path(b),pins,limit) as receiver:
        for p in pages(manifest,root):
            sender.append(p,source,(13,root))
        for h,n in [(3,10),(7,12),(12,15),(13,3),(13,0)]:
            before = receiver.fetched
            result = transfer(receiver,h,cid(prefix(m,h)),sender.page,sender.get)
            require(receiver.fetched-before == n, 'Unexpected retrieval count')
            stats.append(dict(height=h,proof_reads=n))
        require(result['tip']==sender.node.chain.tip,'Tip changed')
        for h,r in [(12,cid(prefix(m,12))),(13,cid(prefix(m,12)))]:
            try: transfer(receiver,h,r,sender.page,sender.get)
            except ValueError: pass
            else: raise AssertionError('Regression or disagreement accepted')
print(json.dumps(dict(transfers=stats,root=root,refused=['rollback','different root']),indent=2))
