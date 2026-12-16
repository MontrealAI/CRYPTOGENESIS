"""Only the public content store crosses into the Helia process."""
from pathlib import Path
import json, subprocess, sys, time, hashlib
from exercise import cid,raw
def retain(source,store,module):
    pinned=0
    reference=Path(__file__).resolve().parent.parent/'inherit/retain.mjs'
    if hashlib.sha256(module.read_bytes()).digest()!=hashlib.sha256(reference.read_bytes()).digest():
        raise ValueError('unexpected importer')
    while True:
        path=source/'entries.json'
        if not path.exists():
            time.sleep(2)
            continue
        try:entries=json.loads(path.read_bytes())
        except json.JSONDecodeError:
            time.sleep(1)
            continue
        for i,row in enumerate(entries[pinned:],pinned+1):
            root=row['cid']
            assert i==row['height'] and len(root)==59
            if cid((source/'blocks'/root).read_bytes())!=root:raise ValueError('CID mismatch')
            subprocess.run(['node',module,'pin',store,source/'blocks',root],check=True)
            subprocess.run(['node',module,'check',store,root],check=True)
            print('cold check',root,flush=True)
            pinned=i
        if (source/'STOP').exists() or pinned>=40:break
        time.sleep(5)
if __name__=='__main__':retain(*map(Path,sys.argv[1:]))
