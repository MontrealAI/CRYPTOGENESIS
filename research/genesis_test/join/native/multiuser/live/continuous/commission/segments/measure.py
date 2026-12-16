"""Exercise only retained station1 public fixtures. No peers or signing."""
from pathlib import Path
import json, resource, sqlite3, sys, tempfile, time
from segments import PAGE, pages, opened, cid, raw, require, checked, key
from proof_mirror import local, prefix

base = Path(sys.argv[1])
tag = sys.argv[2]
if tag == "h256":
    from unpack256 import stage
    import os, atexit
    tmp = tempfile.TemporaryDirectory()
    atexit.register(tmp.cleanup)
    base = Path(tmp.name)
    stage(os.environ["JOIN256"],base)
directory = base / tag
doc = json.loads((base / (tag+'.json')).read_bytes())
pins, root = doc['pins'], doc['root']
source = lambda k: local(directory,k)
manifest = source(root)
m = json.loads(manifest)
length = len(m['seals'])
result = dict(scope='Historical TEST only', height=length, root=root, page_size=PAGE)
result.update(flat_bytes=sum(p.stat().st_size for p in directory.glob('bafkrei*')))
limit = (128 if tag=="h256" else 64) << 20
floor = length,root
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    t = time.monotonic()
    with opened(path, pins, limit) as s:
        count = 0
        for page in pages(manifest, root):
            before = s.verified
            n = before + len(json.loads(page)['triples'])
            fetch = s.fetched
            s.append(page, source, floor if n == length else None)
            require(s.page(before+1, n-before) == page, 'Roundtrip')
            require(s.fetched-fetch == 3*(n-before)+(0 if before else 1), 'Unexpected reads')
            count += 1
            print('Verified',s.verified,flush=True,file=sys.stderr)
        result.update(page_count=count, fetched=s.fetched, tip=s.node.chain.tip,
                      moves=s.node.moves, first_import_s=round(time.monotonic()-t,3))
        tail = s.page(max(1,length-1))
    db = path/'archive.sqlite'
    result['archive_bytes'] = db.stat().st_size
    t = time.monotonic()
    with opened(path,pins,limit,floor) as s:
        require(s.node.chain.tip == result['tip'] and s.verified==length, 'Cold discrepancy')
        result.update(cold_replay_s=round(time.monotonic()-t,3))
        for h in range(1,length+1):
            b = b''.join(s.historical(h, cid(prefix(m,h))))
            require(b == source(cid(prefix(m,h))), 'Old CID mismatch')
            for part in ('seals','checkpoints','receipts'):
                k = m[part][h-1]
                require(s.get(k) == source(k), 'Proof mismatch')
        require(s.get(m['profile']) == source(m['profile']), 'Missing profile')
        result.update(identical_objects=4*length+1)
        try: s.append(tail,source)
        except ValueError: pass
        else: raise AssertionError('Reordered page accepted')
result['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
print(json.dumps(result,indent=2))
