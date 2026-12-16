"""Reconstruct a known v1 receipt link from a verified chunk store, without its provider."""
import argparse
from contextlib import closing
from pathlib import Path
import tempfile

from follow import Follower, LIMIT, PARTS, native, raw, require, cid, emit, publish


def recover_link(f, expected):
    require(f.match is not None and native.ref(expected),'Unknown receipt or invalid root')
    height = f.match['height']
    key = f.target['root']
    with tempfile.TemporaryFile(dir=f.directory) as offsets:
        for h in range(f.height,0,-1):
            row = f.get(None,key,4096)
            native.check_chunk(row,h,f.profile_id)
            if h <= height:
                offsets.write(key.encode('ascii'))
            key = row['previous']
        # A legacy raw object must fit the original per-object admission limit.
        require(height*3*59<=LIMIT,'Use the native chunk receipt for this height')
        m = dict(schema='join-native-history-1',profile=f.profile_id,**{k:[] for k in PARTS})
        for i in range(1,height+1):
            offsets.seek(-i*59,2)
            row = f.get(None,offsets.read(59).decode('ascii'),4096)
            for k in PARTS:
                m[k].append(row[k])
        data = raw(m)
        require(len(data)<=LIMIT and cid(data)==expected and
                m['receipts'][-1]==f.match['cid'],'Original receipt link differs')
        return data


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('store',type=Path)
    p.add_argument('pins',type=Path)
    p.add_argument('pin')
    p.add_argument('tx_or_cid')
    p.add_argument('v1_root')
    p.add_argument('--quota',type=int,required=True)
    p.add_argument('--export',type=Path)
    a = p.parse_args()
    with closing(Follower(a.store,native.pinned(a.pins,a.pin),a.quota,a.tx_or_cid)) as client:
        result = client.recover()
        data = recover_link(client,a.v1_root)
        if a.export:
            native.engine.private(a.export)
            path = a.export/a.v1_root
            require(not path.exists() and a.export!=a.store,'Use a fresh external export')
            publish(path,data)
        emit(dict(result, v1_root=a.v1_root))
