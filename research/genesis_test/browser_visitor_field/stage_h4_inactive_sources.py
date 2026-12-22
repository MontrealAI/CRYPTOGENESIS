#!/usr/bin/env python3
"""Rebuild the *inactive*, source-only H4 bundle archived on Dec 22.

No provider, wallet, live disk, credentials, proof or control files are read.
See H3-PAYMENT-ONLY.md for the separate field and authority requirements.
The historical SHA256SUMS is immutable; this recipe reconstructs those bytes.
"""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import stat
import subprocess

FIELD = 'research/genesis_test/browser_visitor_field/'
H4 = 'b424228c95e6acb4f1ebc0cc7552919b7650f4e2'
PENDING = '597d63ea4f9798ba7a491e0c80340f932d0b3c4b'
MANIFEST_PIN = 'a84960f60de7f2156c7837c1129e3b17ef35ce7df6dd81031a6cec0b182c021a'
H4_APPEND_LF = frozenset("""
field_h34_payment_only.py guarded_h2_round.py h3_payment_readback.py
h3_return_binding.py owner_h4_witness.py owner_local_h4.py payment_edge_h3.py
payment_guest_assembly.py payment_provider_stdio.py payment_seat_mount.py
seat_preflight_h3.py seat_resume_h2.py
""".split())
PENDING_EXACT = frozenset("""
pending_kernel_mount.py pending_mount_bridge.py pending_recovery_guest.py
pending_remote.py pinned_stock_bootstrap.py
""".split())
COMPANION = frozenset("""
commission.py entrance.mjs field_driver.py guided_render.py
pending_eice_operator.py pending_two_phase.py reconcile_guest.py wal.py
""".split())
GATEWAY = 'research/genesis_test/browser_visitor_edge/gateway.py'
MAX_SOURCE = 1 << 20


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_git(repo, rev, name):
    return subprocess.run(
        ['git', '-C', str(repo), 'cat-file', 'blob', rev + ':' + name],
        check=True, stdout=subprocess.PIPE,
    ).stdout


def read_companion(root, name):
    path = root / name
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_SOURCE:
        raise ValueError('Not a bounded regular source file: ' + name)
    return path.read_bytes()


def assemble(git, companion):
    manifest = git(H4, FIELD + 'H4-INACTIVE-SOURCES.sha256')
    if digest(manifest) != MANIFEST_PIN:
        raise ValueError('Historical manifest differs')
    expected = {}
    for line in manifest.decode('ascii').splitlines():
        h, name = line.split('  ', 1)
        if (not re.fullmatch(r'[a-f0-9]{64}', h)
                or not re.fullmatch(r'[a-z_][a-z0-9_]*\.(?:py|mjs)', name)
                or name in expected):
            raise ValueError('Invalid manifest row')
        expected[name] = h
    if set(expected) != H4_APPEND_LF | PENDING_EXACT | COMPANION | {'gateway.py'}:
        raise ValueError('Source set differs')
    files = {}
    for name, h in expected.items():
        if name in H4_APPEND_LF:
            # The archived copy ended with one extra LF, confirmed byte-for-byte.
            data = git(H4, FIELD + name) + b'\n'
        elif name in PENDING_EXACT:
            data = git(PENDING, FIELD + name)
        elif name == 'gateway.py':
            data = git(H4, GATEWAY)
        else:
            data = read_companion(companion, name)
        if not 0 < len(data) <= MAX_SOURCE or digest(data) != h:
            raise ValueError('Archived digest differs: ' + name)
        files[name] = data
    return files | {'SHA256SUMS': manifest}


def write_new(destination, files):
    destination.mkdir(mode=0o700)
    try:
        for name, data in files.items():
            with (destination / name).open('xb') as out:
                out.write(data)
    except BaseException:
        shutil.rmtree(destination)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path, help='Git checkout with the two pinned commits')
    parser.add_argument('companion', type=Path, help='authorized source-only input directory')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check-only', action='store_true')
    group.add_argument('--output', type=Path, help='new directory; never overwrite a stage')
    args = parser.parse_args()
    files = assemble(lambda rev, path: read_git(args.repo, rev, path), args.companion)
    if args.output:
        write_new(args.output, files)
    print(f'PASS: {len(files)-1} inactive sources; SHA256SUMS {MANIFEST_PIN}')


if __name__ == '__main__':
    main()
