"""Recompute parity bytewise and exercise the supplied restoration routine."""
import argparse
from itertools import combinations, zip_longest
import json
from operator import xor
from functools import reduce
from pathlib import Path

from review import ROOT, orders, require, identity, sha

POLICY = '3375217bd178309c66e86ea391da9d6d70c0a64318b3333f83e6ed18eb6b8534'


def altered(blob, i):
    d = bytearray(blob)
    d[i % len(d)] ^= 1
    return bytes(d)


def review(batch, path):
    from pack import restore
    work = orders()
    require(sha((ROOT / 'repair-policy.md').read_bytes()) == POLICY, 'repair policy changed')
    names = work['batches'][batch]
    files = {n: (ROOT / 'public' / n).read_bytes() for n in names}
    require(all(identity(v) == work['files'][k] for k, v in files.items()), 'source mismatch')
    shard = Path(path).read_bytes()
    reference = bytes(reduce(xor, col) for col in zip_longest(*files.values(), fillvalue=0))
    require(shard == reference, 'shard bytes mismatch')

    def check(candidate):
        result = restore(batch, shard, dict(candidate))
        require(result == files and all(type(v) is bytes for v in result.values()), 'restoration mismatch')

    def refused(candidate, parity=shard):
        try:
            restore(batch, parity, dict(candidate))
        except ValueError:
            return 1
        raise ValueError('invalid restoration accepted')

    check(files)
    bad = {n: altered(files[n], 5003 * i) for i, n in enumerate(names)}
    for n in names:
        check({k: v for k, v in files.items() if k != n})
        check({**files, n: bad[n]})
        check({**files, n: files[n][:-1]})
    pairs = 0
    for a, b in combinations(names, 2):
        retained = {n: v for n, v in files.items() if n not in (a, b)}
        for variants in ({}, {a: bad[a]}, {b: bad[b]}, {a: bad[a], b: bad[b]}):
            pairs += refused({**retained, **variants})
    other = refused({**files, 'extra': b'?'})
    for damaged in (shard[:-1], altered(shard, 0), altered(shard, len(shard) - 1)):
        other += refused(files, damaged)
        other += refused({n: v for n, v in files.items() if n != names[-1]}, damaged)
    return dict(batch=batch, bytes=len(shard), sha256=sha(shard), policy_sha256=POLICY,
                recovered=len(files), corrupt_recovered=len(files), truncated_recovered=len(files),
                two_loss_refused=pairs, other_refused=other, status='PASS')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch', choices=['H05', 'H10', 'H15'])
    p.add_argument('path', type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(review(args.batch, args.path), sort_keys=True))
    except (ValueError, KeyError, OSError, TypeError) as error:
        print(json.dumps(dict(status='REJECT', reason=str(error))))
        raise SystemExit(1)
