"""Recover from existing v1 public graphs without any signing privilege."""
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile
from prefix import recover_link
from project import Projection, Follower, cid, raw, local, require, PARTS, emit, native


def test(folder, pins, root, h):
    m = json.loads(local(folder,root))
    first = m['receipts'][h-1]
    def prefix(n):
        return cid(raw(dict(m,**{k:m[k][:n] for k in PARTS})))
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        def observer():
            return closing(Follower(dest,pins,512<<20,first))
        mid = len(m['receipts'])//2
        source = Projection(folder)
        with observer() as f:
            a = source.apply(f,prefix(1))
            b = source.apply(f,prefix(mid))
            require(b['executed']==mid-1 and b['proof']['height']==h,'Incremental execution')
        with observer() as f:
            require(f.recover()['target']==b['target'],'Restored root')
            c = Projection(folder).apply(f,root)
            require(c['executed']==len(m['receipts'])-mid and c['proof']==b['proof'],'Receipt')
            require(c['target']['tip']==f.chain.tip,'Different tip')
        with observer() as f:
            final = f.recover()
            require(final['target']==c['target'] and final['proof']==c['proof'],'Offline replay')
            require(recover_link(f,prefix(h))==local(folder,prefix(h)), 'Original receipt link')
            emit(dict(v1_receipt_root=prefix(h),source=folder.name, prefix_heights=[1,mid,f.height],
                      v1_root=root, **final))


if __name__=='__main__':
    folder = Path(sys.argv[1])
    if (folder/'root').exists():
        test(folder,json.loads((folder/'pins').read_bytes()),(folder/'root').read_text().strip(),2)
    else:
        anchor = json.loads(folder.with_suffix('.json').read_bytes())
        test(folder,anchor['pins'],anchor['root'],1)
