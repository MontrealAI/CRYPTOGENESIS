"""Local adapter to the pinned signer-free Beacon follower. No socket, no keys."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bridge import Bridge, directory, require
from follow import Follower, emit, native


def step(observer, source):
    target = source.target()
    if observer.height >= target['height']:
        require(observer.target == target, 'Observer rollback or conflicting tip')
        return None
    # Only the native follower may produce a verified_history event for the provider.
    return observer.accept(source, target)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser()
    for name in ('public','cache','store'):
        p.add_argument(name,type=Path)
    p.add_argument('pin')
    p.add_argument('room')
    p.add_argument('--index-bytes', type=int, required=True)
    p.add_argument('--quota', type=int, required=True)
    p.add_argument('--receipt')
    p.add_argument('--floor', nargs=2, metavar=('TARGET','SHA256'))
    p.add_argument('--watch', action='store_true')
    a = p.parse_args()
    public, cache, store = map(directory, (a.public,a.cache,a.store))
    for other in (public, cache):
        require(not store.is_relative_to(other) and not other.is_relative_to(store),
                'Dedicated follower store required')
    source = Bridge(public, cache, a.pin, a.room, a.index_bytes)
    floor = native.pinned(Path(a.floor[0]),a.floor[1]) if a.floor else None
    with closing(Follower(store, source.pins, a.quota, a.receipt, floor)) as observer:
        if observer.marker.exists():
            emit(observer.recover())
        while True:
            try:
                event = step(observer, source)
            except Exception:
                # A failed native advance may have modified in-memory execution.
                # Terminate and rebuild under supervision from the last committed marker.
                emit(dict(state='paused', height=observer.height, writes=False))
                raise
            if event:
                emit(event)
            if not a.watch:
                require(not a.receipt or observer.match, 'Requested receipt was not verified')
                return
            time.sleep(2)


if __name__ == '__main__':
    main()
