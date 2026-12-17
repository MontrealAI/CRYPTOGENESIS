"""Pinned Beacon integration check on the original block-2 receipt, without a peer."""
from contextlib import closing
from hashlib import file_digest
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import ARCHIVE, PIN, ROOM, CAP, Bridge, raw, sha, closed, refuse
from observe import Follower, step
from prefix import recover_link


def run(archive):
    with archive.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == ARCHIVE
    report = json.loads((HERE.parent/'native/evidence/native.json').read_bytes())
    first, grant = report['markers'][:2]
    with TemporaryDirectory() as d, ZipFile(archive) as z:
        out, cache, store = (Path(d).resolve()/p for p in ('public','index','verified'))
        for path in (out, cache, store):
            path.mkdir(mode=0o700)
        (out/'pins').write_bytes(z.read('pins.json'))
        args = out, cache, PIN, ROOM, CAP
        source = Bridge(*args)
        rows = []
        for row in (first, grant):
            c = json.loads(z.read(row['chunk']))
            for k in (row['root'],c['profile'],c['seals'],c['checkpoints'],c['receipts']):
                (out/k).write_bytes(z.read(k))
            tx, = json.loads(z.read(c['seals']))['native_block']['body']['transactions']
            rows.append(dict(height=row['height'],cid=row['root'],chain=report['chain'],
                             ids=[row['tx']], requests=[sha(raw(tx['body']))]))
        def show(n):
            (out/'feed').write_bytes(raw(dict(closed(),entries=rows[:n])))
        def open_client():
            return closing(Follower(store, source.pins, CAP, grant['tx']))
        show(1)
        with open_client() as f:
            first_event = step(f,source)
            assert first_event['executed'] == 1 and first_event['proof'] is None
            assert step(f,source) is None
            show(2)
            event = step(f,source)
            assert event['executed'] == 1 and event['state']=='verified_history'
            assert event['writes'] is False and event['current_balance'] is None
            assert event['proof']['cid'] == grant['receipt'] and event['target']['root'] == grant['chunk']
            print('PASS Beacon accepted only the increment, block-2 grant',grant['tx'])
            print('Receipt',event['proof']['cid'],'votes',','.join(event['proof']['votes']))
        source = Bridge(*args)
        with open_client() as f:
            assert f.recover()['target'] == event['target'] and step(f,source) is None
            assert recover_link(f,grant['root']) == z.read(grant['root'])
            show(1)
            refuse(step,f,source)
        print('PASS retained receipt reconstruction, duplicate suppression, regression refusal')
        print('Historical fixture. No signing, current balance, live publication or remote peers.')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    os.umask(0o077)
    run(Path(sys.argv[1]))
