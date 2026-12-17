"""Bound transient ballot-worker memory without changing signing or journal checks."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from prepare_idle import build as idle
from prepare import change,HERE


def build(base,out):
    hashes=idle(base,out)
    if hashes!=json.loads((HERE.parent/'continuous/evidence/idle.json').read_bytes()):
        raise ValueError('Unknown idle signer')
    worker=out/'worker.js'
    change(worker,"    postMessage({result:JSON.parse(result)})", """    // Private headless qualifier only. Return obsolete journal buffers to V8
    // after a verified save or heartbeat. Missing GC hints cannot skip a check.
    if(guard&&typeof globalThis.gc==='function'){
      if(data[0]==='finish')py.runPython('import gc; gc.collect(); None')
      globalThis.gc()
    }
    postMessage({result:JSON.parse(result)})""")
    hashes[worker.name]=sha256(worker.read_bytes()).hexdigest()
    return hashes


if __name__=='__main__':
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2))
