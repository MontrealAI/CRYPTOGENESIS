"""Offline pre-release inventory verification for the unsigned Linux TEST build."""
import argparse
import contextlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import tarfile
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit import VERSION, canonical, digest, inventory, package_name, read, require, revision

DEB = package_name(VERSION)
ROOT = 'sovereign-node-test-root-1'
MANIFEST = 'sovereign-node-test-inventory-2'


def hexstr(value, size=64):
    return isinstance(value, str) and len(value) == size and re.fullmatch('[0-9a-f]+', value)


def envelope(data, kind, fields):
    doc = json.loads(data)
    require(isinstance(doc, dict) and set(doc) == {'signed', 'signatures'}
            and canonical(doc) == data, 'Expected a canonical envelope')
    body, signatures = doc['signed'], doc['signatures']
    require(isinstance(body, dict) and set(body) == {'type', 'version', 'expires'} | fields
            and body['type'] == kind, 'Wrong metadata scope')
    for k in ('version', 'expires'):
        require(type(body[k]) is int and 0 < body[k] < 2**63, 'Invalid metadata number')
    require(isinstance(signatures, dict) and 2 <= len(signatures) <= 32, 'Expected signature quorum')
    msg = canonical(body)
    for key, sig in signatures.items():
        require(hexstr(key) and hexstr(sig, 128), 'Invalid Ed25519 encoding')
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(sig), msg)
    return body, set(signatures)


def role(policy, signers=None):
    require(isinstance(policy, dict) and set(policy) == {'keys', 'threshold'}, 'Invalid role')
    keys, n = policy['keys'], policy['threshold']
    require(isinstance(keys, list) and all(hexstr(k) for k in keys) and len(set(keys)) == len(keys)
            and type(n) is int and 2 <= n <= len(keys) <= 16, 'Invalid key set or threshold')
    if signers is not None:
        require(len(set(keys) & signers) >= n, 'Signature threshold unmet')
    return set(keys)


def advance(db, name, version, fingerprint):
    # Same-version retries must bind to identical signed content.
    prior = db.execute('SELECT version, fingerprint FROM floors WHERE role=?', (name,)).fetchone()
    require(not prior or version > prior[0] or prior == (version, fingerprint),
            'Rollback or changed metadata for the same version')
    db.execute('INSERT OR REPLACE INTO floors VALUES (?,?,?)', (name, version, fingerprint))


def verify(directory, roots, manifest, pin, state):
    """Caller supplies a trusted private state directory and an out-of-band root pin."""
    info = state.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077,
            'Use a private state directory')
    require(roots and hexstr(pin), 'Independent root digest required')
    require(not (state/'floors.sqlite').is_symlink(), 'Unexpected state file')
    with contextlib.closing(sqlite3.connect(state/'floors.sqlite')) as db:
        db.execute('PRAGMA locking_mode=EXCLUSIVE')
        db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS floors(role TEXT PRIMARY KEY, version INTEGER, fingerprint TEXT)')
        db.execute('BEGIN IMMEDIATE')
        now = int(time.time())
        advance(db, 'pin', 1, pin)
        advance(db, 'clock', now, '')
        prior = db.execute("SELECT version, fingerprint FROM floors WHERE role='root'").fetchone()
        require(not prior or len(roots) >= prior[0], 'Missing trusted root')
        root = None
        for version, path in enumerate(roots, 1):
            data = read(path, 65536)
            require(version != 1 or digest(data) == pin, 'Independent root pin mismatch')
            signed, signers = envelope(data, ROOT, {'root', 'release'})
            require(signed['version'] == version, 'Root sequence gap')
            allowed = role(signed['root'], signers)
            require(not allowed & role(signed['release']), 'Overlapping roles')
            if root:
                allowed |= role(root['root'], signers)
            require(signers <= allowed, 'Unauthorized root signer')
            root = signed
            if not prior or version >= prior[0]:
                advance(db, 'root', version, digest(canonical(root)))
                # Persist each authenticated rotation, even if a later file is bad.
                db.commit()
                db.execute('BEGIN IMMEDIATE')
        require(root['expires'] > now, 'Expired final root')
        release, signers = envelope(read(manifest, 65536), MANIFEST, {'rootVersion', 'sha256sums', 'packageVersion'})
        require(type(release['rootVersion']) is int and release['rootVersion'] == root['version']
                and hexstr(release['sha256sums']), 'Wrong release binding')
        require(signers <= role(root['release'], signers), 'Unauthorized release signer')
        require(now < release['expires'] <= root['expires'], 'Expired or overlong inventory')
        version = release['packageVersion']
        build = revision(version)
        require(build >= revision(VERSION), 'Below minimum TEST package version')
        advance(db, 'release', release['version'], digest(canonical(release)))
        db.commit()
        # A newer envelope cannot authorize an older or substituted .deb.
        # Record the package floor only after the actual Debian bytes pass.
        db.execute('BEGIN IMMEDIATE')
        advance(db, 'package', build, release['sha256sums'])
        inventory(directory, release['sha256sums'], version)
        db.commit()
        return release


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pin', required=True)
    parser.add_argument('--root', type=Path, action='append', required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--state', type=Path, required=True)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.directory, args.root, args.manifest, args.pin, args.state)
    except (InvalidSignature, OSError, ValueError, RecursionError, sqlite3.Error, tarfile.TarError) as exc:
        parser.exit(1, f'Inventory rejected ({type(exc).__name__}).\n')
    print(f"TEST inventory {result['version']} verified against supplied root. Package remains unsigned.")
