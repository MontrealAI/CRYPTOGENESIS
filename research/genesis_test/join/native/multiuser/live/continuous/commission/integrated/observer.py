"""Consume only new public native heads through the installed loopback mesh."""
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'quorum/challenge'))
from propagate import bind, check, receive, QUOTA


def follow(app, source, dest, pin, end):
    bind(app)
    from follow import Follower, Peer, native, raw
    pins = native.pinned(source/'pins.json', pin)
    path = source/'beacon.json'
    with closing(Peer('loop.mjs', str(source), pins['cid'], pins['chain'], 'direct')) as peer, \
         closing(Follower(dest, pins, QUOTA)) as reader:
        deadline = time.monotonic()+450
        while reader.height < end:
            check(time.monotonic()<deadline, 'No certified progress')
            if (dest.parent/'stop').exists():
                return
            marker = json.loads(native.bounded(path))
            check(marker['binding']==pin, 'Changed publication binding')
            target = marker['target']
            if reader.target == target:
                time.sleep(.12)
                continue
            check(target['height']==reader.height+1, 'Missed observation or divergent head')
            t = time.monotonic()
            result = receive(peer, target, reader)
            check(result['target']==target and result['executed']==1 and not result['writes']
                  and result['current_balance'] is None, 'Native replay required')
            print(raw(dict(height=reader.height, root=target['root'], objects=dict(peer.paths),
                           elapsed_ms=round(1000*(time.monotonic()-t)))).decode(), flush=True)
            if reader.height==4:
                peer.ask('replace',mode='relay')
            deadline = time.monotonic()+450
        stats = peer.ask('stop')['stats']
        check(stats['version']==2 and stats['bootstrapUnavailable'] and stats['announcements']>=end and
              stats['direct']==18 and stats['relay']==4*(end-4) and stats['payload']==reader.used,
              'Incomplete path accounting')
        print(raw(stats).decode(),flush=True)


if __name__=='__main__':
    os.umask(0o077)
    follow(*map(Path,sys.argv[1:4]),sys.argv[4],int(sys.argv[5]))
