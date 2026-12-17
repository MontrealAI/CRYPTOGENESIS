"""Local integration ONLY. Ephemeral fixture directory authority exits before serving."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

kit, spool, run = map(Path, sys.argv[1:])
origin = (spool/'origin').read_text().strip()
pins = json.loads((spool/'out/pins').read_bytes())
room = (spool/'room').read_text().strip()
raw = lambda x: json.dumps(x, sort_keys=True, separators=(',', ':')).encode()
sha = lambda x: hashlib.sha256(x).hexdigest()
b64 = lambda x: base64.b64encode(x).decode()
session = dict(pins=pins, source='e555d866a85fbebf918fcf0761ec62bbf0dba388',
    launch='pq-only-valueless-v1', rounds='standard-dual-pq-rounds-v2',
    providers=[origin], relays=[origin], direct=False, ice=[], purpose='continuous-test')
if origin != 'https://localhost:8765' or sha(raw(session)) != room:
    raise ValueError('Wrong TEST room')
key = Ed25519PrivateKey.generate()
trust = raw(dict(schema='join-trust-1', session=session, minimum=1, ice=[],
    bootstrap=['https://localhost:8766',origin], key=b64(key.public_key().public_bytes_raw())))
now = int(time.time()*1000)
body = dict(schema='join-routes-1', room=room, chain=pins['chain'], version=1,
            height=1, root=pins['cid'], gateways=[origin], proofs=[origin], signals=[],
            issued=now, expires=now+3600000)
(run/'trust.json').write_bytes(trust)
(run/'pin').write_text(sha(trust))
(run/'routes.json').write_bytes(raw(dict(body=body, signature=b64(key.sign(raw(body))))))
