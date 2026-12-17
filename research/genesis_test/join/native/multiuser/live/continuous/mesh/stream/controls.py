"""Adverse fixture tests against the installed reader. Temporary copies only."""
from hashlib import sha256
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile

app, source = map(Path, sys.argv[1:])
pins = source/'pins.json'
pin = sha256(pins.read_bytes()).hexdigest()


def read(p):
    return json.loads((source/p).read_bytes())


def write(path, payload):
    data = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()
    key = 'b'+base64.b32encode(bytes([1,85,18,32])+sha256(data).digest()).decode().lower().rstrip('=')
    (path/key).write_bytes(data)
    return key


with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    cache = d/'cache'
    cache.mkdir(mode=0o700)
    one, two = (read('target-%d.json'%h) for h in (1,2))
    head = read(two['root'])
    for item in (one, two):
        row = read(item['root'])
        for k in ['profile','seals','checkpoints','receipts']:
            (d/row[k]).write_bytes((source/row[k]).read_bytes())
        assert write(d,row)==item['root']
    (d/one['first']).write_bytes((source/one['first']).read_bytes())

    def attempt(name, target, failure=None, wrong_pin=False):
        p = d/'target'
        p.write_text(json.dumps(target))
        result = subprocess.run(['sh', app/'current/stream.sh', 'once', cache, d, pins, pin, p,
            '0'*64 if wrong_pin else sha256(p.read_bytes()).hexdigest()], capture_output=True, timeout=40)
        if failure:
            assert result.returncode!=0 and failure in result.stderr.decode(), result.stderr[-400:]
            assert json.loads((cache/'verified.json').read_bytes())['target']==one
        else:
            assert result.returncode==0, result.stderr[-400:]
        print(name, 'refused' if failure else 'accepted', flush=True)

    attempt('valid h1',one)
    attempt('unconfirmed target',two,'Independent digest',True)
    attempt('wrong network',dict(two,chain='foreign'),'network mismatch')
    attempt('conflicting h1',dict(one,root=two['root']),'Conflicting retained')
    attempt('broken parent',dict(two,root=write(d,dict(head,previous=one['first']))),'Conflicting retained')
    path = d/two['root']
    path.unlink()
    attempt('missing chunk',two,'Missing or unsafe')
    path.write_bytes(b'{}')
    attempt('corrupt chunk',two,'CID mismatch')
    write(d,head)
    attempt('skipped height',dict(two,height=3),'Malformed chunk')
    attempt('wrong settlement',dict(two,root=write(d,dict(head,receipts=read(one['root'])['receipts']))),
            'settlement differs')
    seal = read(head['seals'])
    cert = seal['native_block']['certificate']
    del cert[sorted(cert)[-1]]
    row = dict(head,seals=write(d,seal))
    attempt('under quorum with valid CIDs',dict(two,root=write(d,row)),'quorum')
    attempt('valid h2',two)
    # Stale target must leave h2, not an older floor, intact.
    p = d/'target'
    p.write_text(json.dumps(one))
    result = subprocess.run(['sh',app/'current/stream.sh','once',cache,d,pins,pin,p,
                            sha256(p.read_bytes()).hexdigest()],capture_output=True,timeout=40)
    assert result.returncode!=0 and b'Stale target' in result.stderr
    assert json.loads((cache/'verified.json').read_bytes())['target']==two
    print('stale complete target refused')
