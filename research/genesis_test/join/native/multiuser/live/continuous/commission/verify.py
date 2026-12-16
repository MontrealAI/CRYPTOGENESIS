"""Verify a candidate against an independently obtained release lock. Never enables writes."""
import argparse
from pathlib import Path
import hashlib
import json
from build import digest, inventory

HERE = Path(__file__).resolve().parent


def require(ok):
    if not ok:
        raise ValueError('HOLD: unexpected component bytes')


def file(path, pin):
    require(path.is_file() and not path.is_symlink())
    with path.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == pin)


def verify():
    p = argparse.ArgumentParser()
    p.add_argument('lock_sha256')
    p.add_argument('participant', type=Path)
    p.add_argument('node_download', type=Path)
    p.add_argument('--debian', type=Path, help='Directory with all five unmodified assets')
    args = p.parse_args()
    data = (HERE/'candidate.json').read_bytes()
    require(digest(data)==args.lock_sha256)
    lock = json.loads(data)
    for name, pin in lock['integration'].items():
        file(HERE/name, pin)
    require(digest(inventory(args.participant)) == lock['participant']['sha256'])
    file(args.node_download, lock['node']['bundle_sha256'])
    if args.debian:
        for item in lock['debian']['assets']:
            file(args.debian/item['name'], item['sha256'])
    print(json.dumps(dict(candidate=digest(data), participant=True, node_download=True,
          debian_bytes_checked=bool(args.debian), status='HOLD', installed=False)))
    if not args.debian:
        raise SystemExit(2)


if __name__ == '__main__':
    verify()
