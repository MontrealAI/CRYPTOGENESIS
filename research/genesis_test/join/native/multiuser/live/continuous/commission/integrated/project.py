"""Project the disposable Debian signer's public output into verified NODE chunks."""
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'archive_trial'))
from installed import bind, check


def project(app, source, dest, anchor):
    bind(app)
    sys.path.insert(0,str(HERE.parent/'quorum'))
    from publisher import Publisher, PARTS, local, native, raw, publish, LIMIT
    pins = native.pinned(source/'pins',anchor)
    first = json.loads(local(source,pins['cid']))
    profile = local(source,first['profile'])
    (dest/'pins.json').write_bytes(raw(pins))
    prefix = []
    with closing(Publisher(dest,pins,profile,64<<20)) as p:
        until = time.monotonic()+480
        while len(prefix)<8:
            if (dest.parent/'done').exists():
                return
            check(time.monotonic()<until,'No new certified activity')
            entries = json.loads(native.bounded(source/'feed',LIMIT))['entries']
            n = len(prefix)
            check([r['cid'] for r in entries[:n]]==prefix and n<=len(entries)<=8,'Changed prefix')
            if len(entries)==n:
                time.sleep(.1)
                continue
            r = entries[n]
            manifest = json.loads(local(source,r['cid']))
            check(r['height']==n+1 and manifest['profile']==first['profile'] and
                  all(len(manifest[k])==n+1 for k in PARTS),'Manifest')
            if n:
                before = dict(manifest, **{k:manifest[k][:-1] for k in PARTS})
                check(raw(before)==local(source,prefix[-1]),'Changed historical proof')
            event,_ = p.append({k:local(source,manifest[k][-1]) for k in PARTS})
            check(not event['writes'] and event['current_balance'] is None and
                  event['target']['height']==n+1,'Independent replay')
            publish(dest.parent/'target.json',raw(event['target']))
            prefix.append(r['cid'])
            until = time.monotonic()+480


if __name__=='__main__':
    os.umask(0o077)
    project(*map(Path,sys.argv[1:4]),sys.argv[4])
