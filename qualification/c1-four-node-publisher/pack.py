#!/usr/bin/env python3
"""Build a deterministic private transport TEST envelope, with no service or publisher."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import zipfile

TRANSPORT_COMMIT = 'f80153057e776aede0999198a7fea2d96698aedd'
SOURCE_SHA = 'fab9007a065cac09231828dd49135007aed6fa52a309cd470fd2afe1ee68146c'
B2_SHA = 'c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4'
TRANSPORT_SHA = '1a582dfda9f9c4d21ac2f69a37bddbc35893bf712bec7cfa3452d59685d14191'
INVENTORY_SHA = 'a396cd22983deb7c7de5f4ea9c88aef94a9f2064aad4d539f620f1008c654969'
NOTICE_SHA = '386327eaa6fd871f9ec6fdc56d4c1b61aec9a6fd9bcb7624400129955fe0a0a5'
SOURCE_NAME = 'Four-NODE-TEST-Source.zip'
REF = 'refs/heads/test/four-node-operational-publisher'
REVIEW = re.compile(r'https://github\.com/MontrealAI/CRYPTOGENESIS/(?:issues/(?:184|188)|pull/286)#(?:issuecomment-|pullrequestreview-)\d+')

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def write(output, rows, expected=None):
    """Validate complete bytes before making a new local file visible."""
    with tempfile.TemporaryDirectory(prefix='.c1-pack-', dir=output.parent) as tmp:
        candidate = Path(tmp) / output.name
        with zipfile.ZipFile(candidate, 'x', zipfile.ZIP_STORED) as z:
            for name, data in rows:
                i = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                i.create_system = 3
                i.external_attr = 0o100600 << 16
                z.writestr(i, data)
        with zipfile.ZipFile(candidate) as z:
            need(z.testzip() is None and z.namelist() == [n for n, _ in rows], 'ZIP integrity or inventory differs')
        with candidate.open('rb') as f:
            sha = hashlib.file_digest(f, 'sha256').hexdigest()
        need(expected is None or expected == sha, 'Packed bytes differ from approved digest')
        os.link(candidate, output)
    print(sha, output.name)

def source(args):
    locked = args.lock.read_bytes()
    need(digest(locked) == '32fa92e52328de55c08a0476cdf21a5e58503a377fe139b4e23fc3967667da39',
         'Unexpected transport source lock')
    pins = {n: h for h, n in (line.split('  ', 1) for line in locked.decode('ascii').splitlines())}
    need(len(pins) == 17 and {p.name for p in args.files.iterdir()} == set(pins),
         'Missing or extra transport members')
    rows = []
    for name, h in pins.items():
        path = args.files / name
        need(path.is_file() and not path.is_symlink(), 'Not regular reviewed source')
        data = path.read_bytes()
        need(digest(data) == h, 'Reviewed transport member differs: ' + name)
        rows.append((name, data))
    rows.append(('FILES.sha256', locked))
    write(args.out, rows, SOURCE_SHA)

def full(args):
    need(args.ref == REF, 'Wrong reviewed TEST branch')
    need(args.commit == TRANSPORT_COMMIT, 'Wrong transport source commit')
    source_bytes = args.source.read_bytes()
    need(digest(source_bytes) == SOURCE_SHA, 'Reviewed source differs')
    with args.b2.open('rb') as f:
        need(hashlib.file_digest(f, 'sha256').hexdigest() == B2_SHA, 'B2 runtime input differs')
    runtime = args.transport.read_bytes()
    need(digest(runtime) == TRANSPORT_SHA, 'Qualified role archive differs')
    audited = args.license_inventory.read_bytes()
    need(digest(audited) == INVENTORY_SHA, 'Reviewed B2 inventory differs')
    notice = args.notices.read_bytes()
    need(digest(notice) == NOTICE_SHA, 'Installed transport notices differ')
    decision_bytes = args.decision.read_bytes()
    decision = json.loads(decision_bytes)
    # This engineering record is separate from the required independent review.
    expected = {
        'scope': 'c1-test-runtime-redistribution', 'source_sha256': SOURCE_SHA,
        'runtime_input_sha256': B2_SHA, 'transport_sha256': TRANSPORT_SHA,
        'notice_sha256': digest(notice), 'inventory_sha256': INVENTORY_SHA,
    }
    need(isinstance(decision, dict) and decision.get('approved') is True and
         isinstance(decision.get('review_ref'), str) and REVIEW.fullmatch(decision['review_ref']) and
         decision == dict(expected, approved=True, review_ref=decision['review_ref']),
         'No matching reviewed runtime redistribution decision and notices')
    members = [
        (SOURCE_NAME, source_bytes), ('Four-NODE-TEST.tar.gz', runtime),
        ('REDISTRIBUTION-DECISION.json', decision_bytes), ('REDISTRIBUTION-NOTICES.txt', notice),
        ('B2-LICENSE-INVENTORY.json', audited), ('prepare_four_node_runtime.py', args.installer.read_bytes()),
        ('VERIFY-TEST.md', args.guide.read_bytes())
    ]
    manifest = {
        'scope': 'signer-free private four-NODE transport TEST', 'publisher_ref': REF,
        'transport_commit': TRANSPORT_COMMIT, 'source_archive_sha256': SOURCE_SHA,
        'base_runtime_sha256': B2_SHA, 'transport_sha256': TRANSPORT_SHA,
        'members': {n: digest(b) for n, b in members}
    }
    members.append(('MANIFEST.json', (json.dumps(manifest, sort_keys=True, separators=(',', ':')) + '\n').encode()))
    write(args.out, members)

if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    sub = cli.add_subparsers(dest='mode', required=True)
    s = sub.add_parser('source')
    for n in ('files', 'lock', 'out'):
        s.add_argument('--' + n, type=Path, required=True)
    f = sub.add_parser('full')
    for n in ('source', 'b2', 'transport', 'decision', 'notices', 'license-inventory', 'installer', 'guide', 'out'):
        f.add_argument('--' + n, type=Path, required=True)
    f.add_argument('--commit', required=True)
    f.add_argument('--ref', required=True)
    a = cli.parse_args()
    try:
        (source if a.mode == 'source' else full)(a)
    except (ValueError, OSError) as e:
        sys.exit('HOLD: ' + str(e))
