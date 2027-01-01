"""Restore the frozen public inputs from extracted v1, leaving the source immutable."""
from pathlib import Path
import argparse, json, hashlib
D=Path(__file__).resolve().parent
def setup(root):
    t=json.loads((D/'terms.json').read_bytes())
    for label,group in t['batches'].items():
        for name,meta in group.items():
            f=root/meta['origin']
            if f.is_symlink() or not f.is_file():raise ValueError('missing '+name)
            b=f.read_bytes()
            if hashlib.sha256(b).hexdigest()!=meta['sha256']:raise ValueError('unexpected '+name)
            dst=D/'inputs'/label/name
            dst.parent.mkdir(parents=True,exist_ok=True)
            if dst.exists():
                if dst.is_symlink() or dst.read_bytes()!=b:raise ValueError('occupied '+name)
            else:
                with dst.open('xb') as w:w.write(b)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('v1',type=Path)
    setup(p.parse_args().v1)
