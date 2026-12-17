"""Local test input only. Do not send this archive to a field participant or provider."""
from base64 import b32encode
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ZIP = 'a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'
EARLY = '64c825c6072ff26fe2d86df5593889e8bfa6e59bcc3ed32748da669c613e2d88'


def extract(archive, dest):
    assert __debug__
    os.umask(0o077)
    dest.mkdir(mode=0o700)
    with archive.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == ZIP
        with ZipFile(f) as z:
            assert len(z.namelist()) == 2074
            for name in z.namelist():
                data = z.read(name)
                if name not in ('pins.json', 'target-516.json'):
                    assert re.fullmatch('bafkrei[a-z2-7]{52}', name)
                    raw = bytes([1,85,18,32])+sha256(data).digest()
                    assert name == 'b'+b32encode(raw).decode().rstrip('=').lower()
                with (dest/name).open('xb') as out:
                    out.write(data)
    target = json.loads((dest/'target-516.json').read_bytes())
    key = target['root']
    for h in range(516, 10, -1):
        block = json.loads((dest/key).read_bytes())
        assert block['height'] == h
        if h == 11:
            break
        key = block['previous']
    tip = json.loads((dest/block['checkpoints']).read_bytes())['statement']['block_id']
    early = dict(target, height=11, root=key, tip=tip)
    data = json.dumps(early, sort_keys=True, separators=(',', ':')).encode()
    assert sha256(data).hexdigest() == EARLY
    (dest/'target-11.json').write_bytes(data)


if __name__ == '__main__':
    if not __debug__:
        raise ValueError('Use an unoptimized test interpreter')
    extract(*map(Path, sys.argv[1:]))
