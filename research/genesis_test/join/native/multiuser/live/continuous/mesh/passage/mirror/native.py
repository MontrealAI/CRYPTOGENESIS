"""Native child of the read-only TEST proof mirror. No peer may select executable inputs."""
import json
import os
from contextlib import closing
from pathlib import Path
import sys
from follow import Follower
import reader as native
from proof_mirror import LIMIT, cid, raw, require

def send(**row):
    print(json.dumps(row, separators=(',', ':')), flush=True)

def receive(limit):
    data = sys.stdin.buffer.readline(limit + 1)
    require(data.endswith(b'\n') and len(data) <= limit, 'Invalid proof framing')
    return json.loads(data)

class Replay(Follower):
    """Resolve public CIDs through the parent. Recheck every byte before execution."""
    def get(self, peer, key, limit=LIMIT):
        import base64
        require(native.ref(key), 'Wrong CID')
        send(read=key, limit=limit)
        data = base64.b64decode(receive(2*LIMIT)['bytes'], validate=True)
        require(0 < len(data) <= limit and cid(data) == key, 'Proof bytes')
        obj = json.loads(data)
        require(raw(obj) == data, 'Noncanonical proof')
        return obj

def main():
    os.umask(0o077)
    folder, anchor, digest = sys.argv[1:]
    pins = native.pinned(Path(anchor), digest)
    with closing(Replay(Path(folder), pins, 1)) as client:
        # Always replay into a fresh process on boot. The marker in this scratch
        # directory never gives a caller authority to skip certificate checks.
        while True:
            line = sys.stdin.buffer.readline(4097)
            if not line:
                return
            require(len(line) <= 4096 and line.endswith(b'\n'), 'Target bound')
            target = json.loads(line)
            result = client.accept(None, target)
            require(result['state'] == 'verified_history' and not result['writes']
                    and result['current_balance'] is None, 'Native result')
            send(verified=result['target'], executed=result['executed'])

if __name__ == '__main__':
    main()
