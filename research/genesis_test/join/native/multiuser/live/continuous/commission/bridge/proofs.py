"""Two fresh local proof indexes, no signer access. Only for the disposable JOIN rehearsal."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from eternal.archive import Archive, PARTS, cid, raw, check
from eternal.capacity import Capacity
from edge import linked_front as link


class Pair:
    def __init__(self, work, out, pins, *, budget=256 << 20):
        self.out = out
        self.pins = pins
        self.guard = Capacity(out, reserve=256 << 20, sponsor_floor=1000)
        root = self.get(pins['cid'])
        self.profile = self.get(root['profile'])
        work.mkdir(mode=0o700)
        self.a = Archive(work/'first', self.profile, pins, None, budget=budget)
        self.b = Archive(work/'second', self.profile, pins, None, budget=budget)
        self.root = None

    def close(self):
        self.a.close()
        self.b.close()

    def get(self, key):
        check(link.CID.fullmatch(key), 'Invalid proof ID')
        buf = link.read(self.out/key)
        check(cid(buf) == key, 'Changed proof')
        value = json.loads(buf)
        check(raw(value) == buf, 'Encoding')
        return value

    def update(self):
        rows = json.loads(link.read(self.out/'feed'))['entries']
        n = len(rows)
        check(rows[0]['cid'] == self.pins['cid'] and rows[-1]['height'] == n and
              n >= self.a.chain.height >= self.b.chain.height, 'History regression')
        if self.root == rows[-1]['cid'] and self.guard.snapshot:
            return
        self.guard.snapshot = None
        while self.b.chain.height < self.a.chain.height:
            self.replicate()
        for h in range(self.a.chain.height+1, n+1):
            entry = rows[h-1]
            manifest = self.get(entry['cid'])
            check(entry['height'] == h and entry['chain'] == self.pins['chain'] and
                  manifest['schema'] == 'join-native-history-1' and
                  manifest['profile'] == self.a.profile_id and
                  all(len(manifest[k]) == h for k in PARTS), 'Invalid projection')
            if h > 1:
                prior = dict(manifest, **{k: manifest[k][:-1] for k in PARTS})
                check(cid(raw(prior)) == self.root, 'Replaced prefix')
            self.a.append(raw({k: self.get(manifest[k][-1]) for k in PARTS}))
            self.root = entry['cid']
            self.replicate()
        check(self.root == rows[-1]['cid'], 'Conflicting tip')
        self.guard.refresh(self.a, self.b)
        check(self.guard.snapshot[2] == self.root, 'Incorrect root')
        print('REPLICATED', n, self.root, flush=True)

    def replicate(self):
        objects = self.a.objects(self.b.chain.height+1)
        self.b.receive(next(iter(objects)), objects.__getitem__)
