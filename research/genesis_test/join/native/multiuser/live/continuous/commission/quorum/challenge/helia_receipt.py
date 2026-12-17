"""Replay a stopped mirror2 TEST store offline against separately pinned native state."""
import argparse
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'archive_trial'))
from installed import bind
from release import check


def replay(app, store, quota, pins, target, receipt, tx):
    from follow import Follower, LIMIT, native, raw, cid
    native.validate(target, pins)
    check(native.ref(receipt) and type(quota) is int and quota > 0, 'CID and quota required')
    native.engine.private(store)
    check((store/'custody.sqlite').is_file() and (store/'blocks').is_dir() and
          (store/'pins').is_dir(), 'Use an existing, stopped Helia archive')
    start = time.monotonic()

    class Offline(Follower):
        # Use the installed native transition checks. Resolve one bounded public
        # object at a time without materializing a second proof store.
        def get(self, peer, key, limit=LIMIT):
            check(peer is None and native.ref(key), 'Offline CID required')
            service.stdin.write(key.encode('ascii')+b'\n')
            service.stdin.flush()
            line = service.stdout.readline(4*((limit+2)//3)+2)
            check(line.endswith(b'\n'), 'Missing or oversized IPFS reply')
            data = base64.b64decode(line[:-1],validate=True)
            check(0 < len(data) <= limit and cid(data)==key, 'CID mismatch')
            value = json.loads(data)
            check(raw(value)==data, 'Noncanonical proof')
            return value

    with tempfile.TemporaryDirectory() as work, closing(
            Offline(Path(work).resolve(),pins,1,receipt,floor=target)) as reader:
        cmd = ['node',HERE/'helia_read.mjs',app,store,str(quota),target['root']]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as service:
            try:
                result = reader.accept(None,target)
            finally:
                service.stdin.close()
                try:
                    service.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    service.kill()
                    raise
            check(service.returncode==0, 'IPFS reader failed')
        proof = result['proof']
        check(proof and proof['cid']==receipt and tx in proof['ids'] and
              result['executed']==target['height'] and result['target']==target and
              result['current_balance'] is None and not result['writes'], 'Receipt not established')
        return dict(state='verified_history', height=reader.height, root=target['root'],
                    proof=proof, current_balance=None, writes=False,
                    elapsed_ms=round(1000*(time.monotonic()-start)))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('app','store','pins','target'):
        p.add_argument(name, type=Path)
    for name in ('pins_sha256','target_sha256','receipt','tx'):
        p.add_argument(name)
    p.add_argument('--quota', required=True, type=int)
    a = p.parse_args()
    bind(a.app.resolve())
    from follow import native
    result = replay(a.app.resolve(), a.store, a.quota, native.pinned(a.pins,a.pins_sha256),
                    native.pinned(a.target,a.target_sha256), a.receipt, a.tx)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
