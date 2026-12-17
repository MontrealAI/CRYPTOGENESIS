"""Reproduce the independent storage check with the pinned PR 217 public TEST fixture."""
from hashlib import sha256
import json
import lzma
from pathlib import Path
import sys

from archive import check, cid, digest, PARTS, raw
from qualify import qualify

PACKED = 'af22dbbeb7f5eb6313809d8054d4ae56aa14f5a68b898c8b4b52eb2f50673af7'
LAST = 'bafkreidogxtas2t43hziy2nxejcohs6xhqvrpyaas4s6gvu4guhgqk63ka'


def run(path):
    with path.open('rb') as stream:
        packed = stream.read(8 << 20)
        check(not stream.read(1) and sha256(packed).hexdigest() == PACKED, 'Wrong archived fixture')
    decoder = lzma.LZMADecompressor(memlimit=64 << 20)
    values = json.loads(decoder.decompress(packed, max_length=16 << 20))
    check(decoder.eof and len(values) == 53, 'Incomplete archive')
    for key, value in values.items():
        check(cid(value.encode()) == key, 'Different object')
    manifest = json.loads(values[LAST])
    profile = json.loads(values[manifest['profile']])
    doc = dict(profile, **{k: [json.loads(values[key]) for key in manifest[k]] for k in PARTS})
    roots = {h: cid(raw(dict(manifest, **{k: manifest[k][:h] for k in PARTS})))
             for h in range(1, 14)}
    check(roots[13] == LAST and all(root in values for root in roots.values()), 'Wrong prefix')
    first = doc['checkpoints'][0]
    pins = dict(height=1, cid=roots[1], chain=doc['chain'], pin=doc['pin'],
                head=digest(first), tip=first['statement']['block_id'])
    return qualify(dict(doc=doc, pins=pins), roots)


if __name__ == '__main__':
    print(json.dumps(run(Path(sys.argv[1])), indent=2))
