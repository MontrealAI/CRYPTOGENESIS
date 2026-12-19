"""Deterministic private transfer. No signing, installation or serving."""
import os
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo
sys.path.insert(0, str(Path(__file__).resolve().parent))
from preserve_reader import ROOT, digest, restore
import json


def pack(folder, dest):
    restore(folder)
    manifest = json.loads((folder/ROOT).read_bytes())
    names = sorted([ROOT, *manifest['proofs'], *sum(manifest['app'].values(), [])])
    from preserve_reader import cid, require, ro
    with ZipFile(dest, 'x') as z:
        for key in names:
            with (folder/key).open('rb') as f:
                body = f.read(ro.MAX+1)
            require(len(body) <= ro.MAX and cid(body) == key)
            z.writestr(ZipInfo('blocks/'+key), body)
    print(len(names), dest.stat().st_size, digest(dest.read_bytes()))


if __name__ == '__main__':
    if os.geteuid() == 0 or not sys.flags.isolated:
        sys.exit('Run unprivileged with python -IB')
    os.umask(0o077)
    pack(Path(sys.argv[1]), Path(sys.argv[2]))
