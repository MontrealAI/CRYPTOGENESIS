"""Check a returning, signer-free observer over real loopback transport, on closed TEST proofs."""
import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

BASE = Path(__file__).resolve().parents[1]
CHALLENGE = BASE / 'quorum/challenge'
sys.path[:0] = list(map(str, (CHALLENGE, BASE/'node_access', BASE/'integrated')))
from propagate import bind, check, QUOTA, receive
from mirror import Mirror
from verify_history import PACKED, DATA
from helia_receipt import replay


def advance(reader, peer, target):
    """Handle a coalesced notice. Only durable, natively replayed progress counts."""
    before = reader.height
    delta = target['height'] - before
    check(delta > 0, 'Non-advancing hint')
    event = receive(peer, target, reader)
    check(event['target'] == target and event['executed'] == delta and
          reader.height == target['height'] and event['writes'] is False and
          event['current_balance'] is None, 'Incomplete native replay')
    return delta


async def exercise(app, root):
    source = root/'public'
    ledger = subprocess.check_output([sys.executable, '-I', '-B', CHALLENGE/'audit.py',
        app, DATA/'history.json.xz', '--sha256', PACKED, '--export', source])
    check(ledger == (DATA/'ledger.json').read_bytes(), 'Unexpected input ledger')
    bind(app)
    from follow import Follower, Peer, local, raw
    pins = json.loads((source/'pins.json').read_bytes())
    final = json.loads((source/'target.json').read_bytes())
    entries = json.loads(ledger)['events']
    payment = entries[6]
    stored = root/'verified'
    stored.mkdir(mode=0o700)
    (root/'helia').mkdir(mode=0o700)
    mirror = await Mirror.open(root, app, pins['cid'])
    observations = []
    try:
        with closing(Peer('loop.mjs', str(source), pins['cid'], pins['chain'], 'direct')) as peer:
            previous = None
            for h in (1, 4, 8, 11):
                entry = entries[h-1]
                part = json.loads(local(source, entry['chunk']))
                checkpoint = json.loads(local(source, part['checkpoints']))
                target = dict(final, height=h, root=entry['chunk'], tip=checkpoint['statement']['block_id'])
                if h == 8:
                    peer.ask('replace', mode='relay')
                with closing(Follower(stored, pins, QUOTA, payment['receipt'], floor=previous)) as reader:
                    paths = peer.paths.copy()
                    if previous:
                        state = reader.recover()
                        check(state['target'] == previous and state['current_balance'] is None and
                              state['writes'] is False, 'Recovery failed')
                    start = time.monotonic()
                    delta = advance(reader, peer, target)
                    elapsed = round(1000*(time.monotonic()-start))
                    fetched = dict(peer.paths - paths)
                    check(fetched == {'direct' if h <= 4 else 'relay': delta*4 + (2 if h == 1 else 0)},
                          'Missing or repeated object transfer')
                    check(await mirror.read('audit') == target, 'Mirror head mismatch')
                    if previous:
                        try:
                            reader.accept(None, previous)
                        except ValueError as e:
                            check(str(e) == 'Stale head', 'Wrong rejection')
                        else:
                            raise ValueError('Accepted a rollback')
                        check((stored/'beacon.json').read_bytes() ==
                              raw(dict(binding=reader.binding, target=target)), 'Changed floor')
                    observations.append(dict(height=h, executed=delta, fetched=fetched, catch_up_ms=elapsed))
                    previous = target
            stats = peer.ask('stop')['stats']
            check(previous == final and stats['announcements'] >= 4 and stats['bootstrapUnavailable']
                  and stats['direct'] == 18 and stats['relay'] == 28 and stats['payload'] == 7249097,
                  'Transport reconciliation')
    finally:
        await mirror.close()

    # No source, publisher, observer or signing process supplied to this cold read.
    proof = replay(app, root/'helia', QUOTA, pins, final, payment['receipt'], payment['tx'])
    check(proof['proof']['height'] == 7 and proof['proof']['ids'] == [payment['tx']], 'Wrong receipt')
    return dict(input_sha256=PACKED, notices=observations, stale_rejections=3, transport=stats,
                cold=proof, field_verified=False, network='private loopback', history='closed TEST')


if __name__ == '__main__':
    os.umask(0o077)
    check(len(sys.argv) == 2 and os.geteuid() != 0, 'Use python -I -B catch_up.py APP as a normal user')
    with TemporaryDirectory() as temp:
        print(json.dumps(asyncio.run(exercise(Path(sys.argv[1]).resolve(), Path(temp))), indent=2))
