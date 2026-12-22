"""Inactive, boot-volume-only H4 source staging; never starts a guest or signer.

Requires the existing approved, measured privileged delivery channel. The
provider controller must obtain its separate field authority and supply the
independently pinned short-lived seat case. Neither is created by this tool.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import time
import types

FENCE_SHA = '4ae07bc59b7f6ac053e6439c2d7b7cbaa3a15ae2b6886f16e7a0ba80186c4bbd'
SOURCE_SHA = 'a84960f60de7f2156c7837c1129e3b17ef35ce7df6dd81031a6cec0b182c021a'
BOOTSTRAP_SHA = 'b09df1b4969fc5e51d5cfa9b52b6654997c841be51cde82c9d1e859a4b680c55'
BASE = Path('/opt/sovereign')
STOCK = BASE / 'pending-kit'
DEST = BASE / 'h4-inactive'
ACTIVE_MARKER = Path('/run/sovereign-h4/bootstrap.json')


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load_guard(path):
    s = path.lstat()
    require(path.is_absolute() and path.resolve(strict=True) == path
            and stat.S_ISREG(s.st_mode) and s.st_uid == 0 and not s.st_mode & 0o022
            and 0 < s.st_size <= 1 << 20, 'unmeasured root guard')
    raw = path.read_bytes()
    require(sha(raw) == FENCE_SHA, 'boot fence source changed')
    guard = types.ModuleType('measured_h4_boot_fence')
    guard.__file__ = str(path)
    exec(compile(raw, str(path), 'exec'), guard.__dict__)
    return guard


def case_from(g, raw, expected, now):
    require(g.pin(expected) and sha(raw) == expected, 'case pin differs')
    case = g.exact(g.decode(raw), ('schema', 'seat', 'run', 'volume', 'root_volume',
                  'node', 'decision', 'provider_plan', 'stop_readback', 'expires'))
    require(raw == g.canonical(case) + b'\n'
            and case['schema'] == 'community-00001-h4-inactive-seat-stage/1'
            and case['seat'] in g.SEATS and type(case['expires']) is int
            and now < case['expires']
            and all(g.pin(case[k]) for k in ('run', 'decision', 'provider_plan', 'stop_readback')),
            'wrong or stale staging scope')
    require(all(isinstance(case[k], str) and re.fullmatch(
        r'vol-(?:[a-f0-9]{8}|[a-f0-9]{17})', case[k]) for k in ('volume', 'root_volume'))
        and case['volume'] != case['root_volume']
        and isinstance(case['node'], str) and re.fullmatch(r'/dev/nvme[0-9]+n[0-9]+', case['node']),
        'original volume and exact whole device required')
    return case


def bundle_files(g, directory):
    g.safe_dir(directory, 0, 0o700)
    require({p.name for p in directory.iterdir()} == {'payment_guest_bootstrap.py', 'sources'},
            'not a source-only package')
    bootstrap = g.read(directory / 'payment_guest_bootstrap.py', 1 << 20, BOOTSTRAP_SHA)
    sources = g.safe_dir(directory / 'sources', 0, 0o700)
    raw = g.read(sources / 'SHA256SUMS', 32768, SOURCE_SHA)
    expected = {}
    for row in raw.decode('ascii').splitlines():
        digest, name = row.split('  ', 1)
        require(g.pin(digest) and re.fullmatch(r'[a-z_][a-z0-9_]*\.(?:py|mjs)', name)
                and name not in expected, 'bad source inventory row')
        expected[name] = digest
    require(len(expected) == 26 and {p.name for p in sources.iterdir()} == set(expected) | {'SHA256SUMS'},
            'source tree is not closed')
    return bootstrap, {n: g.read(sources / n, 1 << 20, pin) for n, pin in expected.items()} | {'SHA256SUMS': raw}


def install(g, case, bundle, receipt, fence, *, preview=True, destination=DEST, clock=time.time):
    require(g.pin(case['stop_readback']) and sha(receipt) == case['stop_readback'],
            'separate STOP readback pin differs')
    # The Mac controller authenticates the provider readback separately. A
    # rooted receipt or this self-contained installer cannot grant authority.
    def check():
        require(clock() < case['expires'] and not os.path.lexists(ACTIVE_MARKER),
                'stage expired or H4 is already armed')
        fence.check()
        fence.owns(destination.parent, 'boot')
    check()
    bootstrap, sources = bundle
    def reverify(target):
        g.safe_dir(target, 0, 0o500)
        fence.owns(target, 'boot')
        require({p.name for p in target.iterdir()} == {'payment_guest_bootstrap.py','sources'}
                and stat.S_IMODE((target / 'payment_guest_bootstrap.py').lstat().st_mode) == 0o400
                and g.read(target / 'payment_guest_bootstrap.py', 1 << 20, BOOTSTRAP_SHA) == bootstrap,
                'existing root source differs')
        g.checked_existing(target / 'sources', sources, 0o700, 0o400)
        fence.owns(target / 'sources', 'boot')
    if os.path.lexists(destination):
        reverify(destination)
    elif not preview:
        tmp = Path(tempfile.mkdtemp(prefix='.h4-boot-stage-', dir=destination.parent))
        try:
            fence.owns(tmp, 'boot')
            g.regular_noreplace(tmp / 'payment_guest_bootstrap.py', bootstrap, 0o400)
            g.publish_group(tmp / 'sources', sources, 0o700, 0o400, fence, 'boot')
            os.chmod(tmp, 0o500)
            check()
            g.rename_noreplace(tmp, destination)
        finally:
            if tmp.is_dir():
                os.chmod(tmp, 0o700)
                if (tmp / 'sources').is_dir():
                    os.chmod(tmp / 'sources', 0o700)
                shutil.rmtree(tmp)
        reverify(destination)
    check()
    return {'seat': case['seat'], 'mode': 'read-only-preview' if preview else 'root-source-staged-inactive',
            'stock_source_manifest': SOURCE_SHA, 'activation': False, 'original_mutation': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('preview','stage'))
    for label in ('guard','case','bundle','stop-receipt'):
        p.add_argument('--' + label, required=True, type=Path)
    p.add_argument('--case-sha', required=True)
    args = p.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and os.geteuid() == 0, 'need the exact existing privileged channel')
    require(args.case.is_absolute() and args.stop_receipt.is_absolute(), 'absolute rooted input paths required')
    g = load_guard(args.guard)
    case = case_from(g, g.read(args.case, 65536, args.case_sha), args.case_sha, int(time.time()))
    receipt = g.read(args.stop_receipt, 65536, case['stop_readback'])
    bundle = bundle_files(g, args.bundle)
    fence = g.BootFence(case, installed_kit=STOCK)
    fence.check()
    fence.owns(STOCK, 'boot')
    _, inv = g.verify_stock(STOCK)
    require(len(inv) == 1448, 'wrong installed original runtime')
    result = install(g, case, bundle, receipt, fence, preview=args.mode == 'preview')
    print(g.canonical(result).decode('ascii'))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError):
        sys.exit('HOLD: inactive H4 boot source staging refused; verify original device fence and STOP')
