"""Private, keyless, TEST-only local pipe. No signing profiles or network listeners."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'archive_trial'))
from installed import bind
from release import check


def rows(stream):
    from publisher import LIMIT, PARTS, raw
    bound = len(PARTS)*LIMIT + 128
    while data := stream.readline(bound+1):
        check(len(data) <= bound and data.endswith(b'\n'), 'Truncated or oversized row')
        row = json.loads(data)
        check(type(row) is dict and set(row) == set(PARTS) and raw(row)+b'\n' == data,
              'Expected canonical public proofs')
        yield {k:raw(row[k]) for k in PARTS}


def forward(store, pins, profile, quota, floor, stream, emit):
    from publisher import Publisher
    # A restart requires an external lower bound. Never let the server provide
    # a replacement trust root or turn an empty directory into a resume.
    with closing(Publisher(store,pins,profile,quota,floor=floor)) as p:
        check((p.reader.target is not None) == (floor is not None), 'Recovery floor mismatch')
        if p.reader.target:
            emit(dict(state='verified_history', current_balance=None, writes=False,
                      target=dict(p.reader.target), executed=p.reader.height))
        for row in rows(stream):
            event, _ = p.append(row)
            emit(event)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('app','store','pins','profile'):
        p.add_argument(arg,type=Path)
    p.add_argument('pins_sha256')
    p.add_argument('--quota', type=int, required=True)
    p.add_argument('--floor', nargs=2, metavar=('EXTERNAL_TARGET','SHA256'))
    a = p.parse_args()
    bind(a.app.resolve())
    sys.path.insert(0, str(HERE))
    from follow import emit, native, LIMIT
    pins = native.pinned(a.pins, a.pins_sha256)
    floor = native.pinned(Path(a.floor[0]), a.floor[1]) if a.floor else None
    forward(a.store, pins, native.bounded(a.profile,LIMIT), a.quota, floor, sys.stdin.buffer, emit)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        sys.exit('Publication paused. Recheck the last authenticated head. / Publication suspendue. Vérifiez le dernier bloc authentifié.')
