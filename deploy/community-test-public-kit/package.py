#!/usr/bin/env python3
"""Reproducibly bundle published stock and reviewed public source; never activate."""
import argparse
import hashlib
import io
import json
import pathlib
import re
import subprocess
import tarfile

STOCK = 'community-00001-TEST.tar'
STOCK_SHA = '69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef'
ROOTS = ('research/genesis_test/browser_return',
         'research/genesis_test/browser_visitor_controls',
         'research/genesis_test/browser_visitor_edge',
         'research/genesis_test/browser_visitor_field',
         'research/genesis_test/browser_visitor_https',
         'research/genesis_test/browser_visitor_service',
         'research/genesis_test/community_reproduction',
         'docs/COMMUNITY-TEST-00001-REPRODUCTION.md')
MANIFEST = 'MANIFEST.json'
HEX = re.compile(r'[0-9a-f]{40}\Z')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def allowed(name):
    return any(name == root or name.startswith(root + '/') for root in ROOTS)


def regular(name, member):
    path = pathlib.PurePosixPath(name)
    if (not member.isfile() or path.is_absolute() or str(path) != name
            or '..' in path.parts or '\\' in name or not allowed(name)):
        raise ValueError('unexpected source path')


def source_files(repo, revision):
    if not HEX.fullmatch(revision):
        raise ValueError('use an exact reviewed commit SHA')
    actual = subprocess.check_output(['git', '-C', str(repo), 'rev-parse',
                                      revision + '^{commit}'], text=True).strip()
    if actual != revision:
        raise ValueError('source commit mismatch')
    raw = subprocess.check_output(['git', '-C', str(repo), 'archive', '--format=tar',
                                   revision, *ROOTS])
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as tar:
        for member in tar:
            if member.isdir():
                continue
            name = member.name
            regular(name, member)
            if name in files:
                raise ValueError('duplicate source path')
            files[name] = (tar.extractfile(member).read(), 0o755 if member.mode & 0o111 else 0o644)
    if not files or any(not any(n == root or n.startswith(root + '/') for n in files) for root in ROOTS):
        raise ValueError('incomplete source scope')
    return files


def add(tar, name, data, mode):
    info = tarfile.TarInfo(name)
    info.size, info.mode, info.mtime = len(data), mode, 0
    info.uid = info.gid = 0
    info.uname = info.gname = ''
    tar.addfile(info, io.BytesIO(data))


def build(repo, revision, stock, output):
    stock_bytes = pathlib.Path(stock).read_bytes()
    if digest(stock_bytes) != STOCK_SHA:
        raise ValueError('published stock digest mismatch')
    files = source_files(repo, revision)
    files[STOCK] = (stock_bytes, 0o644)
    manifest = {'schema': 'community-public-source-kit/1', 'revision': revision,
                'scope': 'source-and-inactive-stock-only',
                'entries': {name: {'sha256': digest(data), 'bytes': len(data), 'mode': mode}
                            for name, (data, mode) in sorted(files.items())}}
    record = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode() + b'\n'
    with pathlib.Path(output).open('xb') as stream:
        with tarfile.open(fileobj=stream, mode='w', format=tarfile.PAX_FORMAT) as tar:
            add(tar, MANIFEST, record, 0o644)
            for name, (data, mode) in sorted(files.items()):
                add(tar, name, data, mode)
    print(digest(pathlib.Path(output).read_bytes()), pathlib.Path(output))


def verify(archive, expected_sha, revision):
    if not re.fullmatch(r'[0-9a-f]{64}', expected_sha) or not HEX.fullmatch(revision):
        raise ValueError('exact expected kit hash and revision required')
    raw = pathlib.Path(archive).read_bytes()
    if digest(raw) != expected_sha:
        raise ValueError('kit digest mismatch')
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as tar:
        members = tar.getmembers()
        if not members or members[0].name != MANIFEST or not members[0].isfile():
            raise ValueError('missing manifest')
        manifest = json.load(tar.extractfile(members[0]))
        if set(manifest) != {'schema', 'revision', 'scope', 'entries'} or (
            manifest['schema'], manifest['revision'], manifest['scope']) != (
                'community-public-source-kit/1', revision, 'source-and-inactive-stock-only'):
            raise ValueError('manifest mismatch')
        entries = manifest['entries']
        names = [m.name for m in members[1:]]
        if names != sorted(entries) or len(names) != len(set(names)) or STOCK not in entries:
            raise ValueError('unexpected or missing entries')
        if any(not any(n == root or n.startswith(root + '/') for n in names) for root in ROOTS):
            raise ValueError('incomplete source scope')
        for member in members[1:]:
            name = member.name
            if name == STOCK:
                if not member.isfile():
                    raise ValueError('stock not regular')
            else:
                regular(name, member)
            data = tar.extractfile(member).read()
            if member.mode not in (0o644, 0o755) or entries[name] != {
                    'sha256': digest(data), 'bytes': len(data), 'mode': member.mode}:
                raise ValueError('member mismatch')
            if name == STOCK and digest(data) != STOCK_SHA:
                raise ValueError('stock digest mismatch')
    print(f'PASS: {len(names)} source/stock entries; {revision}; inactive kit only')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('repo'); b.add_argument('revision'); b.add_argument('stock'); b.add_argument('output')
    v = sub.add_parser('verify')
    v.add_argument('archive'); v.add_argument('expected_sha'); v.add_argument('revision')
    a = p.parse_args()
    if a.cmd == 'build':
        build(a.repo, a.revision, a.stock, a.output)
    else:
        verify(a.archive, a.expected_sha, a.revision)


if __name__ == '__main__':
    main()
