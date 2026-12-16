"""Pin a separate loopback TEST kit with read-only quorum observations."""
from pathlib import Path
from hashlib import sha256
import json
import sys
from prepare_service import assemble
from prepare import HERE,change

def build(base,out):
    prior=assemble(base,out)
    if prior!=json.loads((HERE/'evidence/r4/service-kit.json').read_bytes()):
        raise ValueError('Wrong starting kit')
    worker=out/'worker.js'
    # Every call still checks the retained journal before touching the seat.
    # ping_seat reads the current certified tip and cannot advance the journal.
    change(worker,'    if(guard)await guard.save(py)',"    if(guard&&data[0]!=='ping_seat')await guard.save(py)")
    prior[worker.name]=sha256(worker.read_bytes()).hexdigest()
    return prior

if __name__=='__main__':
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2))
