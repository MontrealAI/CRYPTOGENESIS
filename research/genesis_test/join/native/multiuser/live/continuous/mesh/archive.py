"""Offline TEST replay for a signer-free proof peer. No live or signing decisions."""
import json
import sys
from pathlib import Path
from proof_mirror import PARTS, local, publish, prefix, raw, cid, require
from port import digest, replay
from crosscheck import engine, observe


def check(directory, pins, root, previous=None):
    def get(key):
        data = local(directory, key)
        value = json.loads(data)
        require(raw(value) == data, 'Noncanonical object')
        return value

    manifest = get(root)
    require(set(manifest) == {'profile', 'schema', *PARTS} and
            manifest['schema'] == 'join-native-history-1', 'Unknown version')
    height = len(manifest['seals'])
    require(__debug__ and 1 <= height <= 512 and
            all(isinstance(manifest[k], list) and len(manifest[k]) == height for k in PARTS), 'Height')
    roots = [cid(prefix(manifest, i)) for i in range(1, height + 1)]
    require(roots[0] == pins['cid'] and roots[-1] == root, 'Wrong history')
    if previous:
        require(1 <= previous['height'] <= height and roots[previous['height']-1] == previous['root'],
                'Broken ancestry')
    doc = get(manifest['profile'])
    require(set(doc) == {'chain', 'genesis', 'policy', 'pin'} and
            doc['chain'] == pins['chain'] and doc['pin'] == pins['pin'], 'Profile')
    keys = {manifest['profile'], *roots}
    for part in PARTS:
        keys.update(manifest[part])
        doc[part] = [get(k) for k in manifest[part]]
    engine.keyless()
    chain, _, rows = replay(doc, False, recover=True)
    require(pins['height'] == 1 and pins['tip'] == rows[0]['receipt']['block_hash'] and
            pins['head'] == digest(doc['checkpoints'][0]) and chain.height == height, 'Anchor')
    # Prefix manifests are deterministic. Materialize missing ones only after replay.
    occupied = sum(p.lstat().st_size for p in directory.iterdir() if p.name.startswith('bafkrei'))
    for i, key in enumerate(roots, 1):
        if not (directory/key).exists():
            occupied += len(prefix(manifest, i))
            require(occupied <= 128 << 20, 'Archive full')
            publish(directory/key, prefix(manifest, i))
        require(local(directory, key) == prefix(manifest, i), 'Prefix damage')
    profile_pin, moves, legacy = observe(pins, doc, rows)
    changes = list(moves.values())
    return dict(height=height, root=root, tip=chain.tip, objects=sorted(keys),
                first=pins['cid'], profile_pin=profile_pin, changes=changes, legacy=legacy, last=rows[-1]['ids'],
                accounts=rows[-1]['accounts'], fees=sum(r['fees'] for r in rows))


if __name__ == '__main__':
    args = json.load(sys.stdin)
    print(json.dumps(check(Path(sys.argv[1]), args['pins'], args['root'], args.get('previous'))))
