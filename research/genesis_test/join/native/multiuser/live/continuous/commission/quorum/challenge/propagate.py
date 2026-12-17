"""Run the disposable four-seat browser challenge with a concurrent keyless NODE."""
import argparse
from contextlib import closing, contextmanager
from hashlib import file_digest
import json
import os
from pathlib import Path
import resource
import selectors
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'archive_trial'))
from installed import bind
from release import check

QUOTA = 64 << 20


def marker(path, height, producer):
    """No backpressure on consensus. A missed live observation fails this test."""
    from follow import native
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        check(producer.poll() is None, 'Browser trial exited before observation')
        if path.exists():
            target = json.loads(native.bounded(path))
            if target['height'] >= height:
                check(target['height'] == height, 'Missed a live height')
                return target
        time.sleep(.05)
    raise TimeoutError('No new verified head')


def receive(peer, target, client):
    # The publisher supplies the hint. Only the subscriber result enters replay.
    peer.ask('announce', target=target)
    hint = peer.ask('next', after=client.height, wait=5000)['target']
    check(hint == target, 'Missing or different GossipSub hint')
    return client.accept(peer, hint)


@contextmanager
def retention(app, folder, client):
    folder.mkdir(mode=0o700)
    cmd = ['node', HERE/'preserve.mjs', app, folder, str(QUOTA), client.binding]
    with subprocess.Popen([*cmd,client.directory], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as service:
        def retain(target):
            service.stdin.write(json.dumps(dict(target=target)).encode()+b'\n')
            service.stdin.flush()
            with selectors.DefaultSelector() as poll:
                poll.register(service.stdout,selectors.EVENT_READ)
                check(poll.select(60), 'Local mirror timed out')
            reply = json.loads(service.stdout.readline(4096))
            check(reply == dict(height=client.height, bytes=client.used), 'Helia intake mismatch')
        try:
            yield retain, cmd
        finally:
            service.stdin.close()
            try:
                check(service.wait(timeout=30)==0, 'Mirror failed')
            except subprocess.TimeoutExpired:
                service.kill()
                raise


def observe(root, producer, app):
    from follow import Peer, Follower, native, local
    start = time.monotonic()
    source, dest = root/'verified', root/'observer'
    path = root/'target.json'
    first = marker(path, 1, producer)
    # Trust comes from the new local fixture, outside the loopback peer protocol.
    pins = json.loads(native.bounded(source/'pins.json'))
    dest.mkdir(mode=0o700)
    events = []
    with closing(Peer('loop.mjs', str(source), pins['cid'], pins['chain'], 'direct')) as peer, \
            closing(Follower(dest, pins, QUOTA)) as client, \
            retention(app, root/'helia', client) as (retain, audit):
        for height in range(1,12):
            target = first if height == 1 else marker(path, height, producer)
            tick = time.monotonic()
            if height == 2:
                # A signed, well-formed hint does not certify a mismatched tip.
                prior = client.marker.read_bytes()
                try:
                    receive(peer, dict(target, tip=first['tip']), client)
                except ValueError as exc:
                    check(str(exc) == 'Unwitnessed target', 'Unexpected refusal')
                else:
                    raise ValueError('False hint advanced the observer')
                check(client.height == 1 and client.marker.read_bytes() == prior, 'Head changed')
            event = receive(peer, target, client)
            check(event['executed'] == 1 and event['target'] == target and
                  event['state'] == 'verified_history' and event['current_balance'] is None and
                  event['writes'] is False, 'Wrong native result')
            retain(target)
            expected = {'direct': min(height,4)*4+2}
            if height > 4:
                expected['relay'] = (height-4)*4
            check(dict(peer.paths) == expected, 'Unexpected transport or repeated proof download')
            chunk = json.loads(local(dest,target['root']))
            record = dict(height=height, root=target['root'], tip=target['tip'],
                          receipt=chunk['receipts'], objects=dict(peer.paths),
                          elapsed_ms=round(1000*(time.monotonic()-tick)))
            events.append(record)
            print('Observed', height, expected, flush=True)
            if height == 4:
                # Stop both original peer roles. Only the replacement circuit is listed
                # alongside the dead direct route. Keep following the same native pins.
                peer.ask('replace',mode='relay')
        stats = peer.ask('stop')['stats']
        check(stats['announcements'] >= 12 and stats['version'] == 2 and
              stats['bootstrapUnavailable'] and stats['direct'] == 18 and
              stats['relay'] == 28 and stats['payload'] == client.used, 'Transport accounting')
    check(producer.wait(timeout=180) == 0, 'Browser trial failed')
    browser = json.loads(native.bounded(root/'observations.json'))
    check(browser['target'] == target and browser['below_quorum']['height'] == 8 and
          browser['below_quorum']['pending_id'] ==
          json.loads(local(dest, events[8]['receipt']))[0]['packet']['id'],
          'Pending reconciliation')
    # No peer or source argument is available to recover(). Check the first grant.
    with closing(Follower(dest, pins, QUOTA, events[1]['receipt'], floor=target)) as cold:
        restored = cold.recover()
        check(restored['target'] == target and restored['proof']['height'] == 2 and
              restored['proof']['cid'] == events[1]['receipt'], 'Cold grant verification')
    request = json.dumps(dict(target=target, receipt=events[1]['receipt'])).encode()+b'\n'
    retained = json.loads(subprocess.check_output(audit, input=request, timeout=60))
    check(retained['audit']['objects']==46 and retained['audit']['bytes']==stats['payload'] and
          [retained['tx']]==restored['proof']['ids'], 'Cold IPFS readback mismatch')
    return dict(retained=retained,field_verified=False, pins=pins, events=events, transport=stats,
                wrong_tip_refused=True, cold_grant=restored['proof'], browser=browser,
                observer_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                observer_cpu_s=round(time.process_time(),3),
                elapsed_s=round(time.monotonic()-start,3))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fresh-lab', action='store_true', required=True)
    for name in ('run','fronts','web','app','chromium'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    check(os.geteuid() != 0 and not a.run.exists() and not a.run.is_symlink() and
          all(p.is_absolute() and p.resolve() == p for p in
              (a.run,a.fronts,a.web,a.app,a.chromium)), 'Use a new isolated lab and absolute paths')
    check(not any(os.path.lexists(path) for path in
                  ('/opt/join-test','/var/lib/join-test','/var/lib/join-room')),
          'Use a disposable laboratory without an installed room')
    with a.chromium.open('rb') as binary:
        check(file_digest(binary,'sha256').hexdigest() ==
              '78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121',
              'Expected the pinned Chromium from the Debian TEST kit')
    bind(a.app)
    producer = subprocess.Popen([sys.executable, '-I', '-B', '-u', HERE/'browser.py',
                                 a.run, a.fronts, a.web, a.app, a.chromium])
    try:
        report = observe(a.run, producer, a.app)
    finally:
        # Preserve the browser harness's orderly stop even if observation failed.
        if producer.poll() is None:
            producer.wait(timeout=720)
    with (a.run/'propagation.json').open('x') as out:
        print(json.dumps(report,indent=2),file=out)
    print('PASS live loopback TEST only / Essai local uniquement')


if __name__ == '__main__':
    main()
