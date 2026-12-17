"""Observe a private Debian TEST guest without changing it. Never authorize spending."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
KIT = Path('/opt/join-test')
OUT = Path('/var/lib/join-room/out')
STEPS = ('before', 'boot', 'restored-payment', 'next-day', 'return-payment')
HEX = re.compile('[0-9a-f]{64}')
CID = re.compile('bafkrei[a-z2-7]{52}')
AUDIT = 'd1a9b32a22a1f962f564a5992115b912b5c1addb0fc6af6c9e8aa69b6cba2804'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bind(kit, reader):
    # Only reviewed, read-only code and the already installed Debian runtime.
    require(digest(reader.read_bytes()) == AUDIT, 'Unexpected historical reader')
    live = kit/'repo/research/genesis_test/join/native/multiuser/live'
    os.environ['CRYPTOGENESIS_LIBSODIUM'] = str(kit/'lib/libsodium.so.23')
    sys.path[:0] = list(map(str, (kit/'lib', kit/'repo', live, live/'continuous', live/'restart')))
    import importlib.util
    spec = importlib.util.spec_from_file_location('historical', reader)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.audit


def read(path, limit=1048576):
    require(not path.is_symlink() and path.is_file(), 'Expected regular file')
    with path.open('rb') as stream:
        data = stream.read(limit + 1)
    require(len(data) <= limit, 'Unexpected file size')
    return data


def projection(out):
    data = json.loads(read(out/'feed'))
    rows = data['entries']
    require(data['pending'] is None and 1 <= len(rows) <= 12, 'Wait for a stable private trial')
    for h, row in enumerate(rows, 1):
        require(row['height'] == h and CID.fullmatch(row['cid']), 'Unexpected feed')
    return rows


def replay(out, room, audit):
    from gateway import descriptor
    from exercise import cid

    def obj(key):
        require(CID.fullmatch(key), 'Invalid key')
        data = read(out/key)
        require(cid(data) == key, 'Changed proof')
        return json.loads(data)

    pins = json.loads(read(out/'pins', 16384))
    require(digest(descriptor(pins, 'https://localhost:8765')) == room, 'Unexpected room')
    rows = projection(out)
    root = rows[-1]['cid']
    manifest = obj(root)
    require(len(manifest['seals']) == len(rows), 'Wrong height')
    verified = audit(out, pins['cid'], root)
    require(verified['chain'] == pins['chain'], 'Wrong chain')
    events = []
    for row, block, seal in zip(rows, verified['blocks'], manifest['seals'], strict=True):
        require(row['cid'] == block['root'] and row['chain'] == verified['chain']
                and row['ids'] == [block['txid']], 'Feed differs from native history')
        item, = obj(seal)['native_block']['body']['transactions']
        # No claims, actor names or public keys in the exported record.
        events.append((block['root'], block['txid'], block['kind'], item['body']['actor']))
    require(projection(out) == rows, 'History advanced during observation')
    return events


def services(room):
    def run(*cmd):
        return subprocess.check_output(cmd, text=True, timeout=5).strip()

    def mark(value):
        return digest((room + '/' + value).encode())

    require(run('/usr/bin/timedatectl', 'show', '-p', 'NTPSynchronized', '--value') == 'yes',
            'Time synchronization required')
    boot = mark(Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    units = []
    for unit in ('join-room-signer.service', 'join-room.service'):
        data = run('/usr/bin/systemctl', 'show', unit, '--property=ActiveState,SubState,UnitFileState,InvocationID')
        fields = dict(line.split('=', 1) for line in data.splitlines())
        require(fields['ActiveState'] == 'active' and fields['SubState'] == 'running'
                and fields['UnitFileState'] == 'enabled'
                and re.fullmatch('[0-9a-f]{32}', fields['InvocationID'])
                and int(fields['InvocationID'], 16), 'Expected enabled, running services')
        units.append(mark(fields['InvocationID']))
    return boot, units


def observe(room, step, events, identity):
    root, tx, _, _ = events[-1]
    return dict(step=step, room=room, height=len(events), root=root, tx=tx,
                time_ns=time.time_ns(), uptime_ns=time.clock_gettime_ns(time.CLOCK_BOOTTIME),
                boot=identity[0], units=identity[1], spendable=False, commissioned=False)


def check(records, room, original, events):
    require(len(records) == len(STEPS), 'Five ordered records required')
    h = records[0]['height']
    require(type(h) is int and 1 <= h <= 10 and len(events) == h + 2, 'Wrong trial length')
    require(events[h-1][1] == original, 'Original receipt mismatch')
    selected = events[h-1:]
    require(all(e[2] == 'transfer' for e in selected) and len({e[3] for e in selected}) == 1,
            'Expected three payments by the same wallet')
    for i, (record, step, delta) in enumerate(zip(records, STEPS, (0, 0, 1, 1, 2), strict=True)):
        require(record['step'] == step and record['room'] == room
                and record['commissioned'] is False and record['spendable'] is False
                and type(record['height']) is int and record['height'] == h + delta
                and (record['root'], record['tx']) == selected[delta][:2], 'Unexpected checkpoint')
        require(all(type(record[k]) is int and record[k] > 0 for k in ('time_ns', 'uptime_ns'))
                and isinstance(record['units'], list) and len(set(record['units'])) == len(record['units']) == 2
                and all(HEX.fullmatch(key) for key in [record['boot'], *record['units']]), 'Observation format')
        if i == 0:
            continue
        prev = records[i-1]
        require(record['time_ns'] > prev['time_ns'], 'Clock regression')
        if i == 1:
            require(record['boot'] != prev['boot'] and set(record['units']).isdisjoint(prev['units']),
                    'No guest reboot observed')
        else:
            require(record['boot'] == prev['boot'] and record['units'] == prev['units']
                    and record['uptime_ns'] > prev['uptime_ns'], 'Service or machine restarted')
    def day(record):
        return datetime.datetime.fromtimestamp(record['time_ns']//10**9, ZoneInfo('America/Toronto')).date()
    require(day(records[3]) == day(records[2]) + datetime.timedelta(days=1), 'Expected following Montréal day')
    return dict(consistent=True, elapsed_seconds=(records[3]['uptime_ns']-records[2]['uptime_ns'])//10**9,
                payments=[dict(cid=e[0], tx=e[1]) for e in selected], spendable=False,
                commissioned=False, independent_witness=False)


def main():
    if os.geteuid() == 0 or not sys.flags.isolated or not sys.dont_write_bytecode or not __debug__:
        raise SystemExit('Use the unprivileged relay account with /usr/bin/python3 -I -B')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('room')
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('observe').add_argument('step', choices=STEPS)
    commands.add_parser('compare').add_argument('original', help='original payment transaction ID')
    args = parser.parse_args()
    require(HEX.fullmatch(args.room), 'Expected independently retained room digest')
    audit = bind(KIT, HERE/'audit.py')
    if args.action == 'observe':
        first = services(args.room)
        events = replay(OUT, args.room, audit)
        result = observe(args.room, args.step, events, first)
        require(services(args.room) == first, 'Service changed during replay')
    else:
        data = sys.stdin.buffer.read(16385)
        require(len(data) <= 16384, 'Unexpected input size')
        result = check([json.loads(line) for line in data.splitlines()], args.room, args.original,
                       replay(OUT, args.room, audit))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
