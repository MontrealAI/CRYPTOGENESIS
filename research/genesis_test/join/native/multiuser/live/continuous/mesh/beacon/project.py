"""Follow a read-only TEST projection. Only emit a head after independent native replay."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import time

from follow import Follower, LIMIT, PARTS, cid, emit, local, native, raw, require


class Projection:
    """Translate bounded v1 manifests. Only the tip and incremental proof rows are fetched."""
    def __init__(self, source):
        self.source = source
        self.chunks = {}


    def fetch(self, key):
        if key in self.chunks:
            return self.chunks[key]
        return local(self.source,key)

    def apply(self, observer, root):
        self.chunks.clear()
        data = local(self.source,root)
        m = json.loads(data)
        require(raw(m)==data and set(m)=={'profile','schema',*PARTS}
                and m['schema']=='join-native-history-1' and native.ref(m['profile'])
                and all(type(m[k]) is list for k in PARTS),'Unrecognized input')
        n = len(m['receipts'])
        require(n>observer.height and all(len(m[k])==n and all(map(native.ref,m[k]))
                for k in PARTS),'Stale or inconsistent v1 history')
        def prefix(h):
            return cid(raw(dict(m,**{k:m[k][:h] for k in PARTS})))
        require(prefix(1)==observer.pins['cid'],'First root differs')
        if observer.height and hasattr(self,'previous'):
            require(prefix(observer.height)==self.previous,'Rewritten v1 prefix')
            cursor = observer.target['root']
            start = observer.height
        else:
            # On restart no v1 cursor is trusted. Bind the complete prefix to the recovered root.
            cursor = None
            start = 0
        for i in range(start,n):
            row = raw(dict(schema='node-native-chunk-1',profile=m['profile'],height=i+1,
                           previous=cursor,**{k:m[k][i] for k in PARTS}))
            cursor = cid(row)
            if i+1==observer.height:
                require(cursor==observer.target['root'],'Rewritten retained root')
            if i+1>observer.height:
                self.chunks[cursor] = row
        cp = json.loads(local(self.source,m['checkpoints'][-1]))
        target = dict(schema='node-native-target-1', first=observer.pins['cid'],
                      chain=observer.pins['chain'],height=n,root=cursor,tip=cp['statement']['block_id'])
        result = observer.accept(self,target)
        self.previous = root
        self.chunks.clear()
        return dict(result, v1_root=root)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('store',type=Path)
    p.add_argument('pins',type=Path)
    p.add_argument('pin')
    p.add_argument('--receipt')
    p.add_argument('--quota',type=int,required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--watch',action='store_true')
    mode.add_argument('--root')
    a = p.parse_args()
    pins = native.pinned(a.pins,a.pin)
    require(a.source.resolve()!=a.store.resolve() and a.source.is_dir(),'Separate public source')
    source = Projection(a.source)
    with closing(Follower(a.store,pins,a.quota,a.receipt)) as f:
        if f.marker.exists():
            emit(f.recover())
        if a.root:
            result = source.apply(f,a.root)
            require(not a.receipt or f.match,'Unknown receipt')
            emit(result)
            return
        while True:
            try:
                rows = json.loads(native.bounded(a.source/'feed',LIMIT))['entries']
                require(rows[0]['cid']==pins['cid'] and rows[-1]['chain']==pins['chain']
                        and rows[-1]['height']==len(rows)>=f.height, 'Wrong input or regression')
                if len(rows)>f.height:
                    emit(source.apply(f,rows[-1]['cid']))
                elif hasattr(source,'previous'):
                    require(rows[-1]['cid']==source.previous,'Changed v1 head')
            except (FileNotFoundError, ValueError, KeyError, TypeError, IndexError, RecursionError) as exc:
                emit(dict(state='paused',reason=type(exc).__name__,height=f.height,writes=False))
            time.sleep(2)


if __name__=='__main__':
    main()
