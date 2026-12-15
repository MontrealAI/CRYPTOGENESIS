"""Offline, signer-free reference replay. Pin the input separately before drawing trust conclusions."""
import sys,json,hashlib
from pathlib import Path
from port import replay, archive

def read(path):
    raw=Path(path).read_bytes()
    return archive(raw),hashlib.sha256(raw).hexdigest()

if __name__=="__main__":
    for path in sys.argv[1:]:
        data,sha=read(path)
        print(json.dumps(dict(sha256=sha,result=replay(data,False)),sort_keys=True))
