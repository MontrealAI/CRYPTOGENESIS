"""Offline private TEST review. Reads public PEM and the original private HTML only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from cryptography import x509

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_placement import assess, hostname, material
from one_origin import digest, inventory


def certificate(name, chain, start):
    result = assess(name, chain, start)
    leaf = x509.load_pem_x509_certificate(chain[0])
    try:
        names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        dns = names.get_values_for_type(x509.DNSName)
    except x509.ExtensionNotFound:
        dns = []
    suffix = '*.' + name.split('.', 1)[1]
    result.update(
        dns_san=any(item.lower() in (name, suffix) for item in dns),
        valid_from_utc=leaf.not_valid_before_utc.isoformat(),
        expires_utc=leaf.not_valid_after_utc.isoformat(),
        renewal='operator evidence required')
    return result


def read_chain(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Expected public PEM file')
    with path.open('rb') as stream:
        return material(stream.read(256 * 1024 + 1))


def review(pocket, name, start, current, replacement=None):
    app, proofs = inventory(pocket)
    assets = {k: digest(v) for k, v in app.items()}
    manifest = json.loads(app['/'].split(b'const spec=', 1)[1].split(b';', 1)[0])[0]
    worker, = [pin for path, _, pin in manifest if path == '/verify.js']
    if len(proofs) != 9:
        raise ValueError('Wrong proof count')
    certs = [certificate(name, current, start)]
    if replacement is not None:
        certs.append(certificate(name, replacement, start))
        if certs[0]['certificate_sha256'] == certs[1]['certificate_sha256']:
            raise ValueError('Same leaf')
    return dict(activation='HOLD', network_contact=False, certificates=certs,
                app_sha256=assets, worker_sha256=worker, proof_count=len(proofs),
                proof_body_bytes=sum(map(len, proofs.values())),
                application_body_bytes=sum(map(len, app.values())),
                independent_authentication='required', iphone='unverified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('private_html', type=Path)
    parser.add_argument('public_chain', type=Path)
    parser.add_argument('start_utc')
    parser.add_argument('--replacement', type=Path)
    args = parser.parse_args()
    try:
        start = datetime.strptime(args.start_utc, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        if start <= datetime.now(timezone.utc):
            raise ValueError('Future time required')
        name = hostname(input('Existing private HTTPS root / Origine HTTPS privée : ').strip())
        report = review(args.private_html, name, int(start.timestamp()), read_chain(args.public_chain),
                        read_chain(args.replacement) if args.replacement else None)
    except (ValueError, OSError, EOFError, subprocess.SubprocessError):
        sys.exit('HOLD / En attente. Check release, public PEM files, hostname and time.')
    print(json.dumps(report, sort_keys=True, indent=2))
    if not all(c['dns_san'] and c['chain_and_name_at_start'] and c['chain_and_name_at_end']
               for c in report['certificates']):
        sys.exit(1)
