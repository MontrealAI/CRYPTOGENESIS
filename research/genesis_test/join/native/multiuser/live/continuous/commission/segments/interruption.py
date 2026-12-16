"""Content faults, independent floors and page recovery on the station1 archive."""
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from proof_mirror import local, prefix
from segments import cid, opened, pages, raw, require

base = Path(sys.argv[1])
pins = json.loads((base / 'h13.json').read_bytes())['pins']
root = json.loads((base / 'h13.json').read_bytes())['root']
read = lambda k: local(base/'h13',k)
m = json.loads(read(root))
refs = lambda h: (h,cid(prefix(m,h)))
part = lambda start,end: next(pages(prefix(m,end), refs(end)[1],start))
limit = 16<<20
refused = []


def deny(label, action, error=ValueError):
    try:
        action()
    except error:
        refused.append(label)
    else:
        raise AssertionError(label)


def reopen(path, floor):
    with opened(path,pins,limit,floor):
        pass


with TemporaryDirectory() as tmp:
    path = Path(tmp)
    first,following = part(0,1),part(1,3)
    with opened(path,pins,limit) as s:
        s.append(first,read,refs(1))
        deny('exclusive directory',lambda:reopen(path,refs(1)),BlockingIOError)
        deny('unverified object',lambda:s.get(root))
        deny('wrong historical CID',lambda:list(s.historical(1,root)))
        calls = []
        def interrupted(k):
            calls.append(k)
            if len(calls)==5:
                raise InterruptedError
            return read(k)
        deny('interrupted page',lambda:s.append(following,interrupted),InterruptedError)
        deny('dirty in-memory state',lambda:s.get(m['profile']))
    deny('missing floor',lambda:reopen(path,None))
    deny('external floor ahead of disk',lambda:reopen(path,refs(3)))
    deny('external root mismatch',lambda:reopen(path,(1,root)))
    with opened(path,pins,limit,refs(1)) as s:
        require(s.verified == 1,'Partial page committed')
        deny('bad bytes',lambda:s.append(following,lambda k:b'wrong'))
    with opened(path,pins,limit,refs(1)) as s:
        altered = json.loads(following)
        altered['triples'][0][1] = m['receipts'][2]
        deny('valid CID but wrong settlement',lambda:s.append(raw(altered),read))
    with opened(path,pins,limit,refs(1)) as s:
        deny('wrong terminal root',lambda:s.append(following,read,(3,root)))
    with opened(path,pins,limit,refs(1)) as s:
        require(s.verified == 1,'Uncommitted state returned')
        s.append(following,read,refs(3))
        require(s.fetched == 6,'Redundant cold retrieval')
        emitted = s.page(2,2)
        require(emitted == following,'Export divergence')
        with TemporaryDirectory() as replica:
            with opened(Path(replica),pins,limit) as r:
                r.append(s.page(1,1),s.get,refs(1))
                r.append(emitted,s.get,refs(3))
                require(r.node.chain.tip == s.node.chain.tip,'Independent replica mismatch')
        deny('repeated page',lambda:s.append(following,read))
    db = sqlite3.connect(path/'archive.sqlite')
    with db:
        db.execute('UPDATE objects SET data=zeroblob(32) WHERE id=?',(m['receipts'][0],))
    db.close()
    import zlib
    deny('damaged archived body',lambda:reopen(path,refs(3)),(ValueError,zlib.error))

with TemporaryDirectory() as tmp:
    path = Path(tmp)
    with opened(path,pins,64<<10) as s:
        deny('database budget',lambda:s.append(first,read),sqlite3.OperationalError)
    with opened(path,pins,limit) as s:
        require(s.verified == 0,'Partial page after disk limit')
print(json.dumps(dict(refused=refused,recovered_height=3,retrieved_after_reopen=6,replica=True),indent=2))
