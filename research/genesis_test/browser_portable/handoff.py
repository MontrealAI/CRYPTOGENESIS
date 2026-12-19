"""Private TEST only. No claims about machine identity or operator custody."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MESSAGES = ('restore', 'payment', 'final', 'verified')
PROOF = ('pins', 'history', 'restored', 'replay')


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def raw(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(folder, key):
    path = folder / (key + '.json')
    check(path.is_file() and not path.is_symlink() and path.stat().st_size < 16000000, key)
    data = path.read_bytes()
    check(raw(json.loads(data)) == data, 'noncanonical ' + key)
    return data


def commitment(messages):
    return sha(raw({k: sha(messages[k]) for k in MESSAGES}))


def unpack(parts):
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), 'duplicate field')
        return obj
    def parse(value):
        return json.loads(value, object_pairs_hook=unique)
    check(set(parts) == {'profile', 'seals', 'receipts', 'checkpoints'}, 'parts')
    profile = parse(parts['profile'])
    check(set(profile) == {'genesis', 'policy', 'chain', 'pin'}, 'profile')
    return dict(profile, **{k: list(map(parse, parts[k])) for k in parts if k != 'profile'})


def compare(messages, proof):
    restore, payment, final, verified = (json.loads(messages[k]) for k in MESSAGES)
    history, pins, restored = (json.loads(proof[k]) for k in ('history','pins','restored'))
    first, second = restored['first'], restored['second']
    prefix = dict(history)
    for key in ('seals', 'receipts', 'checkpoints'):
        prefix[key] = history[key][:3]
    latest = dict(pins, height=3, tip=first['tip'], head=sha(raw(prefix['checkpoints'][2])))
    check(raw(unpack(restore.pop('parts'))) == raw(prefix), 'prefix')
    check(raw(restore) == raw(dict(check=first, latest=latest, pins=pins, txid=first['id'])), 'restore')
    tx, = history['seals'][3]['native_block']['body']['transactions']
    check(raw(payment) == raw(dict(owner=restored['owner'], fresh=tx, nextid=second['id'])), 'payment')
    check(raw(unpack(final.pop('parts'))) == raw(history), 'final history')
    check(raw(final) == raw(dict(tip=second['tip'])), 'tip')
    check(raw(verified) == raw(second), 'verified')
    rows = json.loads(proof['replay'])['rows']
    check([r['certificate'] for r in rows] == [['seat-a','seat-b','seat-c']]*3 +
          [['seat-b','seat-c','seat-d']], 'rotation')


def review(folder, anchor, other):
    messages = {k: read(folder, k) for k in MESSAGES}
    check(commitment(messages) == other, 'device records differ')
    proof = {k: read(folder, k) for k in PROOF}
    check(sha(proof['pins']) == anchor, 'anchor')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/'candidate').symlink_to(ROOT/'candidate')
        shutil.copy(ROOT/'verify.py', path)
        (path/'proof').mkdir()
        for k, data in proof.items():
            (path/'proof'/(k+'.json')).write_bytes(data)
        subprocess.run([sys.executable,'-ISB',path/'verify.py',anchor],check=True)
    compare(messages, proof)
    print('PASS matching messages and native history only')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--review',nargs=2,metavar=('PINS_SHA256','OTHER_COMMITMENT'))
    args = parser.parse_args()
    if args.review:
        review(args.folder,*args.review)
    else:
        print(commitment({k: read(args.folder,k) for k in MESSAGES}))
