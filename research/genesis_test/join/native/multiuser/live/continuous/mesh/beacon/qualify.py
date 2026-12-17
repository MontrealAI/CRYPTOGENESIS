"""One-machine transport measurements only. No network or ownership claim."""
from contextlib import closing
from pathlib import Path
import resource
import sys
import time

from follow import Follower, Peer, emit, native, require

PIN = '22803ac456573e856e67c2cffeebca398b234c8f957c3cefd2f3b98bef84bbfa'
TARGET = 'c239bc0a0c920a12ac406e657322828a3cc5e631de28ed90708fdab12f37abca'
TX = 'fc5983d7eea7dedf34077fbe6fb22d7bff114f805ea3a80e64b2e159ecfc69d2'
EARLY = 'bafkreia5cjdrcibbexai2b6r4qngvbmm46v5syaizxf5snjzvfjkmdt6ki'


def cpu(child=False):
    r = resource.getrusage(resource.RUSAGE_CHILDREN if child else resource.RUSAGE_SELF)
    return round(r.ru_utime+r.ru_stime,3)


def run(source,store,mode):
    store.mkdir(mode=0o700)
    pins = native.pinned(source/'pins.json',PIN)
    # Only the provider receives a target. The consumer receives starting anchors.
    target = native.pinned(source/'target-515.json',TARGET)
    start = time.monotonic()
    before = cpu()
    with closing(Follower(store,pins,512<<20,TX)) as client, closing(
            Peer('loop.mjs',str(source),pins['cid'],pins['chain'],mode)) as peer:
        require(peer.ask('announce',target=target)['target']==target, 'No GossipSub')
        hint = peer.ask('next',after=0,wait=5000)['target']
        require(hint==target, 'Hint mismatch')
        emit(dict(event='observed', height=hint['height'],mode=mode))
        result = client.accept(peer,hint)
        require(result['proof']['cid']==EARLY and result['proof']['height']==1 and
                result['target']==target and result['executed']==515, 'Receipt mismatch')
        stats = peer.ask('stop')['stats']
        require(stats['bootstrapUnavailable']>=1 and stats['announcements']>=1 and
                peer.paths=={mode:2062} and peer.sizes=={mode:284551591} and
                stats[mode]==2062 and stats['payload']==284551591,'Path or coverage mismatch')
    emit(dict(event='historical_only', elapsed=round(time.monotonic()-start,3),
              native_cpu_s=round(cpu()-before,3), transport_cpu_s=cpu(True),
              native_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              allocated_bytes=sum(p.stat().st_blocks*512 for p in store.iterdir()),
              transport=stats, result=result))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
