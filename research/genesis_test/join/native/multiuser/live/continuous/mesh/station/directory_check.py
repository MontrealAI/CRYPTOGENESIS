"""Cross-check #200 offline route envelopes against the installed station reader.
Ephemeral private directory fixture only. No sockets, escrow or validator credentials.
"""
from base64 import b64encode
import json
from pathlib import Path
import subprocess
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from routes.directory import signed, trust, raw
from exercise import sha


def private_routes(anchor, key, routes, version, height, root, replacements, peers, lifetime=3600):
    """Offline issuer extension for the private operator channel only.

    The calling authority owns authorization of each address and epoch. Never
    expose this body on a public directory if any route is private.
    """
    entry = json.loads(signed(anchor, key, routes, version, height, root, lifetime))
    if not (isinstance(replacements, list) and 2 <= len(replacements) <= 6 and
            len(set(replacements)) == len(replacements) and
            all(s.startswith('https://') and s.isascii() for s in replacements) and
            isinstance(peers, list) and len(set(peers)) == len(peers) <= 8 and
            all(p.startswith('/ip4/') and p.isascii() for p in peers)):
        raise ValueError('Private directory extension')
    body = dict(entry['body'], nextBootstrap=replacements,
                node=dict(protocol='/sovereign/test/raw/1.0.0', routes=peers))
    record = raw(dict(body=body, signature=b64encode(key.sign(raw(body))).decode()))
    if len(record) > 16384:
        raise ValueError('Oversize directory')
    return record


if __name__ == '__main__':
    kit = Path(sys.argv[1]).resolve()
    sample = json.loads((kit/'h13.json').read_bytes())
    key = Ed25519PrivateKey.generate()
    source = ['https://a.invalid', 'https://b.invalid']
    replacement = ['https://c.invalid', 'https://d.invalid']
    anchor = trust(sample['pins'], 'https://entry.invalid', source, key.public_key().public_bytes_raw())
    routes = dict(gateways=['https://gateway.invalid'], proofs=['https://mirror.invalid'], signals=[])
    event = private_routes(anchor, key, routes, 4, 13, sample['root'], replacement, [])
    message = dict(anchor=anchor.decode(), pin=sha(anchor), envelope=json.loads(event))
    subprocess.run(['node', '--input-type=module', '-e', """
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {binding,authenticate} from './field/routes.mjs'
import {discovery} from './station/station.mjs'
const {anchor,pin,envelope}=JSON.parse(readFileSync(0))
const t=binding(Buffer.from(anchor),pin)
const body=authenticate(t,envelope)
assert.deepEqual(discovery(t,body).sources,[...t.bootstrap,'https://c.invalid','https://d.invalid'])
body.nextBootstrap.reverse()
assert.throws(()=>authenticate(t,envelope),/Signature/)
console.log('Offline TEST issuer to installed reader, replacement accepted and alteration rejected')
"""], cwd=kit/'research/genesis_test/join/native/multiuser/live/continuous/mesh',
                   check=True, input=raw(message), timeout=30)
