"""Offline TEST route signing. Keys never belong on the website or on a relay."""
import argparse
from base64 import b64encode
import json
from pathlib import Path
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from gateway import descriptor, sha
from exercise import raw


def trust(pins, origin, bootstrap, public, minimum=1, ice=()):
    return raw(dict(schema='join-trust-1',session=json.loads(descriptor(pins,origin)),
                    key=b64encode(public).decode(),bootstrap=bootstrap,minimum=minimum,ice=list(ice)))


def signed(anchor, key, routes, version, height, root, lifetime=3600):
    doc=json.loads(anchor)
    if b64encode(key.public_key().public_bytes_raw()).decode()!=doc['key']:
        raise ValueError('Wrong route authority')
    if set(routes)!={'gateways','proofs','signals'} or not 1<=lifetime<=21600:
        raise ValueError('Routes or expiry')
    now=int(time.time()*1000)
    body=dict(schema='join-routes-1',chain=doc['session']['pins']['chain'],room=sha(raw(doc['session'])),
              version=version,height=height,root=root,issued=now,expires=now+lifetime*1000,**routes)
    return raw(dict(body=body,signature=b64encode(key.sign(raw(body))).decode()))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('trust',type=Path)
    p.add_argument('key',type=Path,help='Offline 32-byte Ed25519 TEST route key')
    p.add_argument('routes',type=Path)
    p.add_argument('version',type=int)
    p.add_argument('height',type=int)
    p.add_argument('root')
    a=p.parse_args()
    print(signed(a.trust.read_bytes(),Ed25519PrivateKey.from_private_bytes(a.key.read_bytes()),
                 json.loads(a.routes.read_bytes()),a.version,a.height,a.root).decode())
