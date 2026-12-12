"""#184 unscored seven-identity calibration only. Parent owns the full process group."""
import argparse
import fcntl
import json
from importlib.metadata import version
import os
from pathlib import Path
from hashlib import sha256
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
W1 = HERE.parent/'workload184'
sys.path[:0] = [str(HERE), str(W1)]

import host
import ladder
from host import check, sha, snapshot

PHASES = ('startup', 'idle', 'service', 'drain', 'readback', 'stopped')
DEADLINE = 1800
PROVIDER = '95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab'


def write(path, value):
    with path.open('xb') as f:
        f.write(ladder.encode(value)+b'\n')


def source_pins():
    path = HERE/'historical/w1-manifest.txt'
    check(sha(path) == '95760ca7911686b72756f0875c45143361480c138d444a2b70e00f06d0178e2b', 'manifest')
    pins = {}
    for line in path.read_text().splitlines():
        digest, rel = line.split('  ', 1)
        if '/' not in rel[2:] and rel.endswith(('.py', '.sol', 'equiv_artifact.json')):
            check(sha(W1/rel) == digest, 'W1 source '+rel)
            pins[rel] = digest
    check(sha(HERE/'matrix.json') == sha256(
        (json.dumps(ladder.manifest(), sort_keys=True, indent=2)+'\n').encode()).hexdigest(), 'plan drift')
    return dict(w1=pins, pilot={p.name: sha(p) for p in sorted(HERE.glob('*.py'))})


def dependencies():
    lock = W1/'requirements.txt'
    check(sha(lock) == 'a1a0f18f36a3af44a93a8b9ecf20499d97b7a98345a697f7f603aad836c0fca7','dependency lock')
    installed = {}
    for line in lock.read_text().splitlines():
        name, expected = line.split('==')
        check(version(name) == expected, 'dependency version '+name)
        installed[name] = expected
    return installed


def pins(system, asset):
    if system == 'sovereign':
        from native_pilot import WHEEL
        check(sha(asset) == WHEEL, 'installed native build')
        provider = Path(os.environ['CRYPTOGENESIS_BUNDLED_LIBCRYPTO'])
        check(provider.is_absolute() and sha(provider) == PROVIDER, 'provider pin')
        return dict(wheel=WHEEL, provider=PROVIDER)
    import ast
    tree = ast.parse((W1/'eth_net.py').read_bytes())
    want, = [ast.literal_eval(x.value) for x in tree.body if isinstance(x, ast.Assign)
             and getattr(x.targets[0], 'id', '') == 'PINS']
    check(want and all(sha(asset/name) == digest for name,digest in want.items()), 'Ethereum binaries')
    return want


def run_child(run, system, kind, asset):
    cg = host.group()
    order = iter(PHASES[1:-1])
    def phase(label):
        check(label == next(order), 'out-of-order phase '+label)
        with (run/'phases.jsonl').open('ab') as record:
            record.write(ladder.encode(dict(phase=label, **snapshot(cg, run)))+b'\n')
    if system == 'ethereum':
        from eth_pilot import run as driver
    else:
        from native_pilot import run as driver
    rows = ladder.schedule(kind, 1, pilot=True)
    result = driver(run/'work', asset, rows, 64*ladder.NS, phase)
    check(next(order, None) is None, 'missing phase')
    write(run/'observed.json', result)


def collect(run, cg, cmd):
    start = snapshot(cg, run)
    write(run/'startup.json', start)
    deadline = time.monotonic()+DEADLINE
    env = dict(os.environ, HOME=str(run), TMPDIR=str(run), NO_PROXY='127.0.0.1,localhost',
               no_proxy='127.0.0.1,localhost', PYTHONDONTWRITEBYTECODE='1')
    with (run/'log').open('xb') as log, (run/'meter.jsonl').open('xb') as meter:
        proc = subprocess.Popen(cmd, cwd=run, stdout=log, stderr=subprocess.STDOUT, env=env,
                                start_new_session=True, stdin=subprocess.DEVNULL)
        try:
            while True:
                now = snapshot(cg, run)
                meter.write(ladder.encode(now)+b'\n')
                meter.flush()
                host.limits(start, now)
                check(time.monotonic() < deadline, 'wall timeout')
                if proc.poll() is not None:
                    check(proc.returncode == 0, 'calibration failed, preserve log')
                    break
                time.sleep(.25)
            check(set((cg/'cgroup.procs').read_text().split()) == {str(os.getpid())}, 'remaining process')
        except BaseException:
            # Only descendants of this fresh private session, never a host PID from a file.
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(proc.pid, sig)
                except ProcessLookupError:
                    break
                if sig == signal.SIGTERM:
                    time.sleep(1)
            proc.wait(timeout=15)
            raise
        finally:
            write(run/'stopped.json', snapshot(cg, run))


def summary(run, kind):
    start = dict(phase='startup', **json.loads((run/'startup.json').read_bytes()))
    stop = dict(phase='stopped', **json.loads((run/'stopped.json').read_bytes()))
    records = [start, *(json.loads(line) for line in (run/'phases.jsonl').read_bytes().splitlines()), stop]
    check(tuple(r['phase'] for r in records) == PHASES, 'phase sequence')
    deltas = {}
    for a,b in zip(records, records[1:]):
        host.limits(a,b)
        host.limits(start,b)
        deltas[a['phase']] = {k:b[k]-a[k] for k in ('ns','cpu_us','tx','writes')}
        deltas[a['phase']]['volume_growth'] = a['free']-b['free']
        check(b['ns'] >= a['ns'], 'phase order')
    for label in ('idle','service'):
        check(64*ladder.NS <= deltas[label]['ns'] < 65*ladder.NS, 'clock slip '+label)
    check(deltas['drain']['ns'] <= ladder.DRAIN*ladder.NS, 'drain overrun')
    check(stop['io_devices'] > 0 and stop['writes'] > start['writes'], 'disk counters unavailable')
    check(stop['tx'] > start['tx'], 'loopback counters unavailable')
    rows = json.loads((run/'observed.json').read_bytes())
    expected = ladder.schedule(kind, 1, pilot=True)
    cpu = deltas['service']['cpu_us']+deltas['drain']['cpu_us']
    result = ladder.metrics(expected, rows, 64, cpu)
    check(result['backlog_drain'] == 0 and cpu > 0, 'incomplete calibration')
    return dict(status='UNSCORED_CALIBRATION', phases=deltas, whole_scope_memory_peak=stop['memory_peak'],
                observations=result, offers_sha256=ladder.pin(expected))


def pilot(args):
    root = args.directory
    check(root.is_absolute(), 'use an explicitly approved absolute path')
    report = host.screen(root)
    check(not report['holds'], 'HOLD '+','.join(report['holds']))
    cg, cores = host.check_scope()
    # One calibration at a time in the sole designated root. No persistent lock file.
    lock = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(args.asset.is_absolute(), 'absolute path to the installed input')
        report.update(cpus=cores, source=source_pins(), inputs=pins(args.system,args.asset),
                      dependencies=dependencies(),
                      system=args.system, workload=args.kind, interpreter=sys.version,
                      schedule=ladder.pin(ladder.schedule(args.kind, 1, pilot=True)), identities=7,
                      scope='unscored TEST only', noise=host.quiet(cores))
        check(host.volume(root) >= host.LIMITS['initial_free'], 'space changed')
        run = root/f'pilot-{args.system}-{args.kind}-{time.time_ns()}'
        run.mkdir(mode=0o700)
        (run/'work').mkdir(mode=0o700)
        write(run/'plan.json', report)
        print(run, flush=True)
        try:
            collect(run, cg, [sys.executable, '-I', '-B', str(HERE/'pilot.py'),
                              args.system, args.kind, str(root), str(args.asset), '--child', str(run)])
            write(run/'summary.json', summary(run,args.kind))
            from replay import inventory
            write(run/'keyless.json', inventory(run,args.system))
            print('Keyless inventory SHA-256', sha(run/'keyless.json'), flush=True)
        except BaseException as exc:
            write(run/'incomplete.json', dict(scored=False, reason=str(exc)))
            raise
    finally:
        os.close(lock)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('system', choices=ladder.SYSTEMS)
    p.add_argument('kind', choices=('payment','job','refund'))
    p.add_argument('directory', type=Path, help='approved separate SSD root')
    p.add_argument('asset', type=Path, help='installed W1 stock wheel file or W1 Ethereum bin directory')
    p.add_argument('--child', type=Path, help=argparse.SUPPRESS)
    args = p.parse_args()
    if args.child:
        check(not host.screen(args.directory)['holds'] and args.child.parent == args.directory,
              'private scope or work path')
        check(os.getsid(0) == os.getpid() and str(os.getppid()) in
              (host.group()/'cgroup.procs').read_text().split(), 'missing supervisor')
        run_child(args.child,args.system,args.kind,args.asset)
    else:
        try:
            pilot(args)
        except (OSError, ValueError, KeyError, ImportError) as exc:
            print(json.dumps(dict(status='HOLD', reason=str(exc), scored=False)), file=sys.stderr)
            raise SystemExit(2)


if __name__ == '__main__':
    main()
