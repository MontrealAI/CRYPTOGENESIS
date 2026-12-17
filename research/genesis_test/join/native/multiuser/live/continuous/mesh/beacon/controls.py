"""Bad checkpoints, bad proofs, interruptions, restarts and bounded storage."""
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile

from follow import Follower, cid, native, raw, require


class Feed:
    def __init__(self, root):
        self.root, self.extra, self.calls = root, {}, 0
        self.interrupt = None

    def put(self, obj):
        data = raw(obj)
        key = cid(data)
        self.extra[key] = data
        return key

    def fetch(self, key):
        if self.interrupt==self.calls:
            raise ValueError('peer stopped')
        self.calls += 1
        return self.extra[key] if key in self.extra else (self.root/key).read_bytes()


def refuse(label, fn, error):
    try:
        fn()
    except Exception as e:
        if error.lower() not in str(e).lower():
            raise
        print(label, 'refused',type(e).__name__)
        return
    raise RuntimeError('Incorrect acceptance '+label)


def checks(root, store):
    feed = Feed(root)
    def read(name):
        return json.loads((root/name).read_bytes())
    pins = read('pins.json')
    first,second = [read('target-%d.json'%h) for h in (1,2)]
    row = read(second['root'])
    with closing(Follower(store,pins,1)) as f:
        refuse('quota',lambda:f.accept(feed,first),'capacity')
        require(not f.marker.exists(), 'Accepted on full disk')
    with closing(Follower(store,pins,16<<20)) as f:
        refuse('simultaneous writer',lambda:Follower(store,pins,16<<20),'unavailable')
        f.accept(feed,first)
        marker = f.marker.read_bytes()
        def reject(name, candidate, error):
            refuse(name, lambda:f.accept(feed,candidate),error)
            require(f.height==1 and f.marker.read_bytes()==marker and f.chain.tip==first['tip']
                    and f.seen.execute('SELECT count(*) FROM seen').fetchone()[0]==1,
                    'Partial or regressed acceptance')
        reject('wrong chain',dict(second, chain='wrong'),'mismatch')
        reject('stale',first,'stale')
        reject('unwitnessed tip',dict(second,tip=first['tip']),'unwitnessed')
        reject('inflated height',dict(second,height=10**11),'malformed')
        def bad(**kw):
            return dict(second, root=feed.put(dict(row,**kw)))
        reject('bad prefix',bad(previous=first['first']),'extension')
        reject('corrupted settlement',bad(receipts=read(first['root'])['receipts']),'settlement')
        valid = feed.fetch(row['receipts'])
        feed.extra[row['receipts']] = b'{}'
        reject('corrupt bytes',second,'transport bytes')
        feed.extra[row['receipts']] = valid
        feed.interrupt=feed.calls
        reject('lost peer',second,'peer stopped')
        feed.interrupt=None
        seal = read(row['seals'])
        cert = seal['native_block']['certificate']
        del cert[sorted(cert)[-1]]
        reject('insufficient authorized votes',bad(seals=feed.put(seal)),'3 distinct validator approvals')
        result = f.accept(feed,second)
        require(result['executed']==1 and f.height==2, 'Did not resume')
        print('recovered at h2, one additional execution')
    with closing(Follower(store,pins,16<<20,floor=dict(first,root=second['root']))) as f:
        refuse('external recovery floor',f.recover,'conflicting')
    with closing(Follower(store,pins,16<<20)) as f:
        require(f.recover()['executed']==2,'Skipped cold replay')
        print('offline cold replay checked')
    (store/row['receipts']).write_bytes(b'{}')
    with closing(Follower(store,pins,16<<20)) as f:
        refuse('damaged retained proof',f.recover,'damaged')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        checks(Path(sys.argv[1]),Path(tmp))
