"""Migrate only the known archived 34-block public TEST fixture, never a live data directory."""
from hashlib import sha256
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qualify import qualify
from archive import PARTS, cid, raw, profile_of, check


def read(path, digest):
    data = path.read_bytes()
    check(sha256(data).hexdigest() == digest, 'Different fixture')
    return json.loads(data)


def replay(src):
    doc = read(src/'history.json', '0d927d94926e27fd0682162d8fda98e9c1ad5633b5f9b66f3842acf004d4276b')
    pins = read(src/'objects/pins.json', '8c17f390aae022f1511a9b96254766067b8fc393844c5752b4df0ecd3f5a68a6')
    manifest = dict(schema='join-native-history-1', profile=cid(raw(profile_of(doc))),
                    **{k: [] for k in PARTS})
    roots = {}
    for height in range(1, 35):
        for k in PARTS:
            manifest[k].append(cid(raw(doc[k][height-1])))
        roots[height] = cid(raw(manifest))
    return qualify(dict(doc=doc, pins=pins), roots, reconcile={
        32: '4bbcb154e24ae597cfec7687a3686119d42208c62fb20568d7cb8ae5ba7ca24c'
    })


if __name__ == '__main__':
    print(json.dumps(replay(Path(sys.argv[1])), indent=2))
