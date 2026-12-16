"""Private installed TEST service. Never commissions, signs or mutates a checkpoint."""
import json
import sys
import time
from pathlib import Path


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def wait_offer(spool, seconds=300):
    # The relay has exited, so no later writer can race this last slot.
    offer = spool / 'in/offer'
    deadline = time.monotonic() + seconds
    while offer.exists() or offer.is_symlink():
        require(time.monotonic() < deadline, 'Unresolved TEST offer. Keep stopped for review')
        time.sleep(.2)
    print('INTAKE-CLOSED offer=empty', flush=True)


def reconcile(saved, tip, feed, response):
    seats = saved['authority']['seats']
    require(set(seats) == {'seat-a','seat-b','seat-c'}, 'Incomplete signer set')
    for name, state in seats.items():
        boundary = state['boundary']
        require((boundary['member'],boundary['height'],boundary['chain'],boundary['tip']) ==
                (name,tip['height'],tip['pins']['chain'],tip['tip']), 'Stale journal boundary')
    require(feed['closed'] is True and feed['online'] == 0 and feed['pending'] is None,
            'Relay projection is still writable or pending')
    rows = feed['entries']
    require(len(rows) == tip['height'] and rows[-1]['cid'] == tip['cid'] and
            rows[-1]['chain'] == tip['pins']['chain'], 'Unmatched certified head')
    if response is not None:
        require(response['status'] in ('verified','refused','invalid'), 'Outstanding response')
        if response['status'] == 'verified':
            from intake import match
            require(match(saved['doc'],response['id']) ==
                    {k:response[k] for k in ('status','tx','height')}, 'Unmatched payment')


def sealed(store, spool):
    import fcntl
    from service import authenticate, rebuild
    with (store/'lock').open('rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path in (store/'inbox', spool/'in/offer'):
            require(not path.exists() and not path.is_symlink(), 'Unresolved mailbox')
        saved, tip, _ = rebuild(authenticate(store)['saved'])
        response = store/'response'
        reconcile(saved, tip, json.loads((spool/'out/feed').read_bytes()),
                  json.loads(response.read_bytes()) if response.exists() else None)
        print('CHECKPOINT-VERIFIED', tip['height'], tip['cid'], 'journals=3 pending=0', flush=True)


if __name__ == '__main__':
    if sys.argv[1] == 'wait':
        wait_offer(Path(sys.argv[2]))
    elif sys.argv[1] == 'sealed':
        sealed(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit(2)
