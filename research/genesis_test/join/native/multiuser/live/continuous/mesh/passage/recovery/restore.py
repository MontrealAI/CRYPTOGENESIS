"""Populate a fresh signer-free Beacon store from an offline IPFS copy, then verify locally."""
import argparse
import base64
from contextlib import closing
import os
from pathlib import Path
import sys

from follow import Follower, Peer, cid, emit, native, require, LIMIT

HERE = Path(__file__).resolve().parent


class Offline(Peer):
    def fetch(self, key):
        require(native.ref(key), 'Invalid request')
        row = self.ask('get', cid=key)
        require(row['path'] == 'offline-ipfs', 'Wrong path')
        data = base64.b64decode(row['data'], validate=True)
        require(0 < len(data) <= LIMIT and cid(data) == key, 'Wrong proof')
        self.paths['offline-ipfs'] += 1
        self.sizes['offline-ipfs'] += len(data)
        return data


def restore(source, budget, target, target_sha, pins, pin, dest, quota, receipt=None):
    require(__debug__ and all(p.is_absolute() and p == p.resolve() and p.is_dir()
                              for p in (source, dest)), 'Direct absolute directories required')
    require(not source.is_relative_to(dest) and not dest.is_relative_to(source),
            'Separate archive and destination required')
    # An interrupted transfer may have left verified CID objects. No credentials,
    # arbitrary state files or existing checkpoints belong in this destination.
    require(all(native.ref(p.name) and p.is_file() and not p.is_symlink()
                for p in dest.iterdir()), 'Use a new or partial recovery directory')
    approved = native.pinned(pins, pin)
    t = native.pinned(target, target_sha)
    native.validate(t, approved)
    with closing(Follower(dest, approved, quota, receipt, t)) as observer:
        require(not observer.marker.exists(), 'Existing NODE')
        with closing(Offline(HERE/'read.mjs', str(source), str(budget), str(target), target_sha)) as peer:
            result = observer.accept(peer, t)
            require(result['target'] == t and not result['writes'] and
                    result['current_balance'] is None, 'Unexpected result')
            require(not receipt or observer.match, 'Verified history lacks requested receipt')
            return dict(result, transport='offline-ipfs', objects_fetched=peer.paths['offline-ipfs'],
                        payload_bytes=peer.sizes['offline-ipfs'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('budget', type=int)
    parser.add_argument('target', type=Path)
    parser.add_argument('target_sha')
    parser.add_argument('pins', type=Path)
    parser.add_argument('pin')
    parser.add_argument('dest', type=Path)
    parser.add_argument('quota', type=int)
    parser.add_argument('--receipt')
    emit(restore(**vars(parser.parse_args())))


if __name__ == '__main__':
    os.umask(0o077)
    try:
        main()
    except Exception as exc:
        print('HOLD · Incomplete recovery / Reprise incomplète', type(exc).__name__, file=sys.stderr)
        sys.exit(1)
