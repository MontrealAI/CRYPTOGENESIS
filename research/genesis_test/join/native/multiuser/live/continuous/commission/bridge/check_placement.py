"""Offline TEST evidence for an existing route. No DNS, sockets, probes or activation."""
import argparse
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

CERT = re.compile(rb'-----BEGIN CERTIFICATE-----\s+[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----')
LEAF = 'leaf.pem'


def material(data):
    if not 0 < len(data) <= 256*1024:
        raise ValueError('certificate size')
    blocks = CERT.findall(data)
    if not blocks or len(blocks)>10 or CERT.sub(b'', data).strip():
        raise ValueError('public PEM chain required')
    return blocks


def hostname(url):
    parts = urlsplit(url)
    name = parts.hostname or ''
    if (len(name)>253 or url != 'https://' + name + '/' or '.' not in name or
            not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', s) for s in name.split('.'))):
        raise ValueError('canonical HTTPS root required')
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return name
    raise ValueError('DNS name required')


def assess(name, blocks, start, anchors=None):
    # The CLI never accepts a caller-selected trust store. Tests inject their own CA.
    der=ssl.PEM_cert_to_DER_cert(blocks[0].decode('ascii'))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/LEAF).write_bytes(blocks[0])
        cmd=['openssl','verify','-purpose','sslserver','-verify_hostname',name]
        if anchors is not None:
            cmd += ['-trusted',str(anchors)]
        if len(blocks)>1:
            (root/'chain.pem').write_bytes(b'\n'.join(blocks[1:]))
            cmd += ['-untrusted','chain.pem']
        def ok(at):
            return subprocess.run(cmd+['-attime',str(at),LEAF],cwd=root,timeout=10,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
        return {'certificate_sha256':hashlib.sha256(der).hexdigest(),
                'chain_and_name_at_start':ok(start),
                'chain_and_name_at_end':ok(start+1800),
                'window_seconds':1800,'network_contact':False,
                'iphone_trust':'unverified','route':'unverified','activation':'HOLD'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('public_chain',type=Path,help='Public PEM only, leaf first. Never provide a key.')
    parser.add_argument('start_utc',help='Proposed start YYYY-MM-DDTHH:MM:SSZ')
    args=parser.parse_args()
    try:
        start=datetime.strptime(args.start_utc,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        if start<=datetime.now(timezone.utc):
            raise ValueError('future time required')
        if not args.public_chain.is_file() or args.public_chain.is_symlink():
            raise ValueError('public file required')
        with args.public_chain.open('rb') as f:
            blocks=material(f.read(256*1024+1))
        name=hostname(input('Existing private HTTPS root URL / URL HTTPS privée existante: ').strip())
        result=assess(name,blocks,int(start.timestamp()))
    except (ValueError,OSError,EOFError,subprocess.SubprocessError):
        sys.exit('HOLD: check public PEM chain, exact HTTPS root, UTC start and OpenSSL.')
    print(json.dumps(result,sort_keys=True))
    if not result['chain_and_name_at_start'] or not result['chain_and_name_at_end']:
        sys.exit(1)


if __name__=='__main__':
    main()
