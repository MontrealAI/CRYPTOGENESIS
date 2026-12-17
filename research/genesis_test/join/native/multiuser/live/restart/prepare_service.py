"""Derive the private idle-renewal fixture from the exact recovery kit."""
import json
import sys
from pathlib import Path
from prepare import HERE, build, sha256


def assemble(base, out):
    original=build(base,out)
    if original!=json.loads((HERE/'evidence/r4/kit.json').read_bytes()):
        raise ValueError('Recovery build mismatch')
    file=out/'fixture_recovery.py'
    with file.open('ab') as f:
        f.write(b'\n'+(HERE/'renew.py').read_bytes())
    original[file.name]=sha256(file.read_bytes()).hexdigest()
    return original


if __name__=='__main__':
    print(json.dumps(assemble(*map(Path,sys.argv[1:])),indent=2))
