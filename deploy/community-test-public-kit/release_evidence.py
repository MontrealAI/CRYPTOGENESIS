#!/usr/bin/env python3
"""Compare reviewed public executable inventories; never deploy or grant authority.

Input inventories MUST be derived solely from public, independently authenticated
build artifacts. No operator configuration, state, paths, credentials or logs.
A matching result is byte equivalence of the listed public files only.
"""
import argparse
import hashlib
import json
import tarfile
import pathlib
import re

SCHEMA = 'community-public-runtime-inventory/1'
HEX40 = re.compile(r'[0-9a-f]{40}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
SAFE_PATH = re.compile(r'[A-Za-z0-9_.@+/-]+\Z')
ROLES = ('validator', 'gateway', 'owner', 'observer', 'relay', 'ipfs')
# These are public executable/code files, never state or operator data.
SUFFIXES = ('.py', '.sh', '.mjs', '.js', '.html', '.css', '.wasm', '.so', '.md', '.txt', '.json', '.toml')
FORBIDDEN = re.compile(r'(^|/)(\.env(?:\.|$)|\.aws|\.ssh|vault|secrets?|keys?|private|credentials?|operator[-_]config|owner[-_]link|state|journal|logs?|\.git|wallet[-_]state)(/|\.|$)', re.I)


def checked_hex(value, regex, label):
    if not isinstance(value, str) or not regex.fullmatch(value):
        raise ValueError('invalid ' + label)
    return value


def checked_path(name):
    if not isinstance(name, str) or not SAFE_PATH.fullmatch(name):
        raise ValueError('invalid public relative path')
    p = pathlib.PurePosixPath(name)
    if p.is_absolute() or str(p) != name or any(x in ('.', '..') or x.startswith('.') for x in p.parts):
        raise ValueError('invalid public relative path')
    if FORBIDDEN.search(name) or not name.endswith(SUFFIXES):
        raise ValueError('non-public inventory path')
    return name


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON member')
        result[key] = value
    return result


def load(path, expected):
    checked_hex(expected, HEX64, 'expected manifest digest')
    p = pathlib.Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError('expected regular inventory file')
    if p.stat().st_size > 8 * 1024 * 1024:
        raise ValueError('inventory exceeds supported size')
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError('inventory digest mismatch')
    data = json.loads(raw, object_pairs_hook=unique_pairs)
    if not isinstance(data, dict) or set(data) != {'schema', 'source_revision', 'artifact_sha256', 'role', 'files'} or data['schema'] != SCHEMA:
        raise ValueError('invalid public inventory schema')
    checked_hex(data['source_revision'], HEX40, 'source revision')
    checked_hex(data['artifact_sha256'], HEX64, 'artifact digest')
    if data['role'] not in ROLES:
        raise ValueError('unknown role')
    if not isinstance(data['files'], dict) or not data['files']:
        raise ValueError('empty public executable inventory')
    for name, record in data['files'].items():
        checked_path(name)
        if not isinstance(record, dict) or set(record) != {'sha256', 'bytes'}:
            raise ValueError('invalid file record')
        checked_hex(record['sha256'], HEX64, 'file digest')
        if type(record['bytes']) is not int or record['bytes'] < 0:
            raise ValueError('invalid file size')
    return data


def compare(left, right):
    # The artifacts themselves may differ because one is a container and one a
    # reviewed source distribution; file equivalence must not depend on filename.
    a, b = left['files'], right['files']
    same_revision = left['source_revision'] == right['source_revision']
    same_role = left['role'] == right['role']
    missing = sorted(a.keys() - b.keys())
    extra = sorted(b.keys() - a.keys())
    changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    match = same_revision and same_role and not (missing or extra or changed)
    # Never copy input paths, operator data, or file contents to the output.
    # Only aggregate counts and immutable public identities are returned.
    return {'schema': 'community-public-runtime-comparison/1',
            'result': 'MATCH' if match else 'HOLD',
            'same_revision': same_revision, 'same_role': same_role,
            'left_artifact_sha256': left['artifact_sha256'],
            'right_artifact_sha256': right['artifact_sha256'],
            'left_count': len(a), 'right_count': len(b),
            'missing_count': len(missing), 'extra_count': len(extra),
            'changed_count': len(changed),
            'authority_granted': False, 'live_deployment_verified': False}


def file_digest(stream):
    h = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        h.update(chunk)
    return h.hexdigest()


def inventory(archive, expected, revision, role, selected, output):
    """Hash explicit public members of an authenticated tar; never extract."""
    checked_hex(expected, HEX64, 'artifact digest')
    checked_hex(revision, HEX40, 'source revision')
    if role not in ROLES or not selected or len(selected) != len(set(selected)):
        raise ValueError('invalid explicit public selection')
    for name in selected:
        checked_path(name)
    p = pathlib.Path(archive)
    if p.is_symlink() or not p.is_file():
        raise ValueError('expected regular public archive')
    # Hash and read through the same file descriptor. Inputs are still required
    # to be immutable, reviewed public artifacts supplied by the operator.
    files = {}
    with p.open('rb') as stream:
        if file_digest(stream) != expected:
            raise ValueError('artifact digest mismatch')
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r:*') as tar:
            seen = set()
            for member in tar:
                if member.name not in selected:
                    continue
                if member.name in seen or not member.isfile():
                    raise ValueError('duplicate or nonregular selected member')
                seen.add(member.name)
                with tar.extractfile(member) as data:
                    files[member.name] = {'sha256': file_digest(data), 'bytes': member.size}
        if seen != set(selected):
            raise ValueError('selected member missing')
        stream.seek(0)
        if file_digest(stream) != expected:
            raise ValueError('artifact changed during verification')
    report = {'schema': SCHEMA, 'source_revision': revision, 'role': role,
              'artifact_sha256': expected, 'files': files}
    raw = json.dumps(report, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with pathlib.Path(output).open('xb') as dest:
        dest.write(raw)
    return {'schema': 'community-public-runtime-inventory-receipt/1',
            'inventory_sha256': hashlib.sha256(raw).hexdigest(), 'count': len(files),
            'authority_granted': False, 'live_deployment_verified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    comp = sub.add_parser('compare')
    comp.add_argument('left'); comp.add_argument('left_sha256')
    comp.add_argument('right'); comp.add_argument('right_sha256')
    inv = sub.add_parser('inventory')
    inv.add_argument('archive'); inv.add_argument('expected_sha256')
    inv.add_argument('source_revision'); inv.add_argument('role', choices=ROLES)
    inv.add_argument('output'); inv.add_argument('--member', action='append', required=True)
    args = parser.parse_args()
    try:
        if args.command == 'inventory':
            result = inventory(args.archive, args.expected_sha256, args.source_revision,
                               args.role, args.member, args.output)
            print(json.dumps(result, sort_keys=True))
            return 0
        result = compare(load(args.left, args.left_sha256), load(args.right, args.right_sha256))
    except (ValueError, OSError, TypeError, KeyError, tarfile.TarError):
        # Never echo input values or paths in a public build log.
        print('HOLD: invalid, unreadable or unauthenticated public input')
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result['result'] == 'MATCH' else 1


if __name__ == '__main__':
    raise SystemExit(main())
